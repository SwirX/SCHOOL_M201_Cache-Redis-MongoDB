"""Projet B1 : lectures MongoDB, cache Redis et mesures reproductibles."""
import argparse
import csv
import json
import os
from pathlib import Path
import platform
import time
import warnings

from pymongo import MongoClient
from redis import Redis
from redis.exceptions import RedisError

TTL = 60
CLE_CA = "statistiques:categories:chiffre_affaires"
CLE_HITS = "cache:b1:hits"
CLE_MISSES = "cache:b1:misses"
MOTIFS = ("commande:*:document", CLE_CA, "statistiques:*:top_villes")


def mesurer(fonction, repetitions=100):
    """Temps moyen en ms, en incluant la récupération complète des résultats."""
    if repetitions < 1:
        raise ValueError("repetitions doit être supérieur à zéro")
    debut = time.perf_counter()
    for _ in range(repetitions):
        fonction()
    return (time.perf_counter() - debut) * 1000 / repetitions


class Boutique:
    def __init__(self, collection, redis_client, strict=False):
        self.col = collection
        self.redis = redis_client
        # Strict pendant les mesures : une panne Redis ne doit pas passer pour un HIT.
        self.strict = strict

    def commande_par_reference(self, reference):
        # ObjectId n'est pas sérialisable par json.dumps ; les autres champs le sont ici.
        return self.col.find_one({"reference": reference}, {"_id": 0})

    def chiffre_affaires_par_categorie(self):
        return list(self.col.aggregate([
            {"$group": {"_id": "$categorie", "montant_total": {"$sum": "$montant"}}},
            {"$sort": {"montant_total": -1, "_id": 1}},
        ]))

    def top_villes(self, n=5):
        if isinstance(n, bool) or not isinstance(n, int) or n < 1:
            raise ValueError("n doit être un entier strictement positif")
        return list(self.col.aggregate([
            {"$group": {"_id": "$client.ville", "nb_commandes": {"$sum": 1}}},
            {"$sort": {"nb_commandes": -1, "_id": 1}},
            {"$limit": n},
        ]))

    def _panne_redis(self, erreur):
        if self.strict:
            raise erreur
        warnings.warn(f"Redis indisponible : accès direct à MongoDB ({erreur})")

    def _avec_cache(self, cle, charger):
        try:
            texte = self.redis.get(cle)
            if texte is not None:  # Même le JSON null constitue une réponse mémorisée.
                self.redis.incr(CLE_HITS)
                return json.loads(texte)
            self.redis.incr(CLE_MISSES)
        except RedisError as erreur:
            self._panne_redis(erreur)
            return charger()
        resultat = charger()
        try:
            self.redis.set(cle, json.dumps(resultat, ensure_ascii=False), ex=TTL)
        except RedisError as erreur:
            self._panne_redis(erreur)
        return resultat

    def commande_par_reference_cache(self, reference):
        return self._avec_cache(f"commande:{reference}:document",
                                lambda: self.commande_par_reference(reference))

    def chiffre_affaires_par_categorie_cache(self):
        return self._avec_cache(CLE_CA, self.chiffre_affaires_par_categorie)

    def top_villes_cache(self, n=5):
        if isinstance(n, bool) or not isinstance(n, int) or n < 1:
            raise ValueError("n doit être un entier strictement positif")
        return self._avec_cache(f"statistiques:{n}:top_villes", lambda: self.top_villes(n))

    def vider_cache(self, compteurs=True):
        # SCAN limité aux clés de ce projet ; aucun FLUSHDB sur une base partagée.
        for motif in MOTIFS:
            for cle in self.redis.scan_iter(match=motif):
                self.redis.delete(cle)
        if compteurs:
            self.redis.delete(CLE_HITS, CLE_MISSES)

    def statistiques_cache(self):
        hits, misses = self.redis.mget(CLE_HITS, CLE_MISSES)
        hits, misses = int(hits or 0), int(misses or 0)
        total = hits + misses
        return {"hits": hits, "misses": misses,
                "taux_succes_pct": 100 * hits / total if total else 0}

    def invalider(self, reference):
        self.redis.delete(f"commande:{reference}:document", CLE_CA)
        # Toute nouvelle commande modifie potentiellement tous les top N.
        for cle in self.redis.scan_iter(match="statistiques:*:top_villes"):
            self.redis.delete(cle)

    def ajouter_commande(self, document):
        # Copie : insert_one ajoute _id au dictionnaire reçu.
        resultat = self.col.insert_one(dict(document))
        try:
            self.invalider(document["reference"])
        except RedisError as erreur:
            # L'insertion est déjà validée. Ne pas la répéter en cas d'avertissement.
            warnings.warn("Commande insérée, invalidation impossible ; "
                          f"les anciennes clés peuvent subsister jusqu'au TTL : {erreur}")
        return resultat.inserted_id


def benchmark(boutique, repetitions=100):
    appels = [
        ("Commande par référence", lambda: boutique.commande_par_reference("CMD-073412"),
         lambda: boutique.commande_par_reference_cache("CMD-073412")),
        ("CA par catégorie", boutique.chiffre_affaires_par_categorie,
         boutique.chiffre_affaires_par_categorie_cache),
        ("Top 5 villes", boutique.top_villes, boutique.top_villes_cache),
    ]
    boutique.vider_cache()
    mesures = []
    for nom, sans_cache, avec_cache in appels:
        sans_cache()  # Connexion et pages MongoDB préchauffées, hors mesure.
        direct = mesurer(sans_cache, repetitions)
        premier = mesurer(avec_cache, 1)
        stats_avant = boutique.statistiques_cache()
        chaud = mesurer(avec_cache, repetitions)
        stats_apres = boutique.statistiques_cache()
        if stats_apres["hits"] - stats_avant["hits"] != repetitions:
            raise RuntimeError("Le lot chaud contient un MISS (expiration/éviction). "
                               "Réduire --repetitions et relancer.")
        if sans_cache() != avec_cache():
            raise AssertionError(f"Résultats différents pour {nom}")
        # La vérification précédente ajoute un HIT, on l'enlève des statistiques du lot.
        boutique.redis.decr(CLE_HITS)
        mesures.append({"fonction": nom, "sans_cache_ms": direct,
                        "premier_appel_ms": premier, "cache_chaud_ms": chaud,
                        "gain": direct / chaud if chaud else None})
        print(f"{nom:25} | {direct:10.4f} | {premier:10.4f} | {chaud:10.4f} ms "
              f"| gain x{direct / chaud:.2f}")
    return mesures, boutique.statistiques_cache()


def demonstration_invalidation(boutique):
    document = {"reference": "CMD-100001", "client": {"nom": "Client0001", "ville": "Rabat"},
                "categorie": "Livre", "montant": 5000, "tags": ["promo"]}
    if boutique.col.find_one({"reference": document["reference"]}):
        raise RuntimeError("CMD-100001 existe déjà. La démonstration refuse de l'effacer. "
                           "Vérifiez cette commande avant de relancer.")
    def total_livre():
        return next((d["montant_total"] for d in
                     boutique.chiffre_affaires_par_categorie_cache() if d["_id"] == "Livre"), 0)
    identifiant = None
    try:
        boutique.redis.delete(CLE_CA)
        avant = total_livre()
        identifiant = boutique.col.insert_one(dict(document)).inserted_id
        obsolete = total_livre()
        if obsolete != avant:
            raise RuntimeError("Le cache a expiré pendant la démonstration ; relancer.")
        boutique.col.delete_one({"_id": identifiant})
        identifiant = None
        identifiant = boutique.ajouter_commande(document)
        apres = total_livre()
        assert apres == avant + 5000, "L'invalidation n'a pas actualisé le total"
        resultats = {"avant": avant, "apres_insertion_directe": obsolete,
                     "apres_invalidation": apres, "difference": apres - avant}
        print("Mission 6 :", json.dumps(resultats, ensure_ascii=False))
        return resultats
    finally:
        # Supprime uniquement le document que CETTE exécution a inséré.
        if identifiant is not None:
            boutique.col.delete_one({"_id": identifiant})
        boutique.invalider(document["reference"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repetitions", type=int, default=100)
    parser.add_argument("--sortie", default="resultats")
    parser.add_argument("--noms", nargs=3, default=["Nom 1 à compléter", "Nom 2 à compléter", "Nom 3 à compléter"])
    parser.add_argument("--sans-demo", action="store_true", help="Ne pas insérer la commande de démonstration")
    args = parser.parse_args()
    if args.repetitions < 1:
        parser.error("--repetitions doit être >= 1")
    mongo = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017"), serverSelectionTimeoutMS=3000)
    redis_client = Redis.from_url(os.getenv("REDIS_URL", "redis://localhost:6379/0"),
                                  decode_responses=True, socket_connect_timeout=2, socket_timeout=2)
    sortie = Path(args.sortie)
    sortie.mkdir(parents=True, exist_ok=True)
    journal = []
    # Le journal conserve exactement la sortie de cette exécution.
    import contextlib
    import io
    class Tee(io.TextIOBase):
        def write(self, texte):
            import sys
            sys.__stdout__.write(texte)
            journal.append(texte)
            return len(texte)
        def flush(self):
            pass
    try:
        with contextlib.redirect_stdout(Tee()):
            mongo.admin.command("ping")
            redis_client.ping()
            col = mongo["boutique"]["commandes"]
            nombre = col.count_documents({})
            print(f"Connexions MongoDB/Redis : OK. Documents : {nombre}")
            if nombre != 100000:
                raise RuntimeError("Le sujet attend exactement 100000 commandes. "
                                   "Utiliser charger_donnees.py sur une collection vide, "
                                   "ou vérifier les données existantes.")
            col.create_index("reference")
            if not col.find_one({"reference": "CMD-073412"}):
                raise RuntimeError("La référence CMD-073412 est absente")
            print("Index reference :", col.index_information())
            boutique = Boutique(col, redis_client, strict=True)
            print("Commande :", json.dumps(boutique.commande_par_reference("CMD-073412"), ensure_ascii=False))
            print("CA par catégorie :", json.dumps(boutique.chiffre_affaires_par_categorie(), ensure_ascii=False))
            print("Top villes :", json.dumps(boutique.top_villes(), ensure_ascii=False))
            print("Fonction                  | Sans cache | Premier    | Cache chaud | Gain")
            mesures, stats = benchmark(boutique, args.repetitions)
            print("Compteurs du benchmark :", json.dumps(stats))
            demo = None if args.sans_demo else demonstration_invalidation(boutique)
            donnees = {"mesures": mesures, "statistiques": stats, "invalidation": demo,
                       "repetitions": args.repetitions, "documents": nombre, "noms": args.noms,
                       "environnement": {"python": platform.python_version(),
                          "plateforme": platform.platform(), "mongodb": mongo.server_info()["version"],
                          "redis": redis_client.info("server")["redis_version"]}}
            (sortie / "mesures.json").write_text(json.dumps(donnees, indent=2, ensure_ascii=False), encoding="utf-8")
            with (sortie / "mesures.csv").open("w", newline="", encoding="utf-8-sig") as fichier:
                writer = csv.DictWriter(fichier, fieldnames=list(mesures[0]))
                writer.writeheader()
                writer.writerows(mesures)
            from rapport import generer
            generer(donnees, sortie)
            print("Rapport, graphique et mesures créés dans", sortie.resolve())
    finally:
        (sortie / "execution.txt").write_text("".join(journal), encoding="utf-8")
        mongo.close()
        redis_client.close()


if __name__ == "__main__":
    main()
