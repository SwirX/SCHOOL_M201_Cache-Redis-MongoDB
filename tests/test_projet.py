import contextlib
import io
import unittest
from unittest.mock import patch

import fakeredis
import mongomock
from redis.exceptions import ConnectionError

from projet import (Boutique, CLE_CA, CLE_HITS, CLE_MISSES, benchmark,
                    demonstration_invalidation, mesurer)


class TestProjet(unittest.TestCase):
    def setUp(self):
        self.col = mongomock.MongoClient().boutique.commandes
        self.col.insert_many([
            {"reference": "CMD-073412", "client": {"nom": "A", "ville": "Rabat"},
             "categorie": "Livre", "montant": 100, "tags": ["promo"]},
            {"reference": "CMD-000002", "client": {"nom": "B", "ville": "Kenitra"},
             "categorie": "Ordinateur", "montant": 200, "tags": []},
            {"reference": "CMD-000003", "client": {"nom": "C", "ville": "Rabat"},
             "categorie": "Livre", "montant": 50, "tags": []},
        ])
        self.redis = fakeredis.FakeRedis(decode_responses=True)
        self.b = Boutique(self.col, self.redis, strict=True)

    def test_conversion_millisecondes(self):
        with patch("projet.time.perf_counter", side_effect=[10, 10.2]):
            self.assertAlmostEqual(mesurer(lambda: None, 100), 2)
        with self.assertRaises(ValueError):
            mesurer(lambda: None, 0)

    def test_json_hit_miss_et_ttl(self):
        direct = self.b.commande_par_reference("CMD-073412")
        self.assertNotIn("_id", direct)
        self.assertEqual(self.b.commande_par_reference_cache("CMD-073412"), direct)
        with patch.object(self.b, "commande_par_reference", side_effect=AssertionError("MongoDB relu")):
            self.assertEqual(self.b.commande_par_reference_cache("CMD-073412"), direct)
        self.assertEqual(self.b.statistiques_cache()["hits"], 1)
        self.assertEqual(self.b.statistiques_cache()["misses"], 1)
        self.assertTrue(0 < self.redis.ttl("commande:CMD-073412:document") <= 60)

    def test_expiration_recalcule(self):
        self.b.chiffre_affaires_par_categorie_cache()
        self.redis.pexpire(CLE_CA, 0)  # Expiration immédiate, sans attendre 60 s.
        self.col.update_one({"reference": "CMD-073412"}, {"$set": {"montant": 900}})
        self.assertEqual(self.b.chiffre_affaires_par_categorie_cache(),
                         self.b.chiffre_affaires_par_categorie())
        self.assertEqual(self.b.statistiques_cache()["misses"], 2)

    def test_top_n_et_aggregations(self):
        self.assertEqual(self.b.chiffre_affaires_par_categorie()[0]["montant_total"], 200)
        self.assertEqual(len(self.b.top_villes_cache(1)), 1)
        self.assertEqual(len(self.b.top_villes_cache(5)), 2)
        self.assertEqual(self.b.top_villes_cache(5)[0], {"_id": "Rabat", "nb_commandes": 2})
        for invalide in [0, -1, True, 1.5]:
            with self.assertRaises(ValueError):
                self.b.top_villes_cache(invalide)

    def test_absence_commande_mise_en_cache(self):
        self.assertIsNone(self.b.commande_par_reference_cache("INCONNUE"))
        self.assertIsNone(self.b.commande_par_reference_cache("INCONNUE"))
        self.assertEqual(self.b.statistiques_cache()["hits"], 1)

    def test_invalidation_tous_top_n_et_reference_absente(self):
        self.b.chiffre_affaires_par_categorie_cache()
        self.b.top_villes_cache(1)
        self.b.top_villes_cache(10)
        self.b.commande_par_reference_cache("NOUVELLE")
        self.b.ajouter_commande({"reference": "NOUVELLE", "client": {"ville": "Rabat"},
                                 "categorie": "Livre", "montant": 5000, "tags": []})
        for cle in [CLE_CA, "statistiques:1:top_villes", "statistiques:10:top_villes",
                    "commande:NOUVELLE:document"]:
            self.assertIsNone(self.redis.get(cle))
        self.assertIsNotNone(self.b.commande_par_reference_cache("NOUVELLE"))

    def test_demo_obsolete_actualise_et_nettoyage(self):
        with contextlib.redirect_stdout(io.StringIO()):
            resultat = demonstration_invalidation(self.b)
        self.assertEqual(resultat, {"avant": 150, "apres_insertion_directe": 150,
                                    "apres_invalidation": 5150, "difference": 5000})
        self.assertEqual(self.col.count_documents({}), 3)
        self.assertIsNone(self.redis.get(CLE_CA))

    def test_demo_ne_supprime_pas_commande_existante(self):
        self.col.insert_one({"reference": "CMD-100001", "montant": 123})
        with self.assertRaises(RuntimeError):
            demonstration_invalidation(self.b)
        self.assertEqual(self.col.find_one({"reference": "CMD-100001"})["montant"], 123)

    def test_benchmark_compteurs_et_nettoyage_cible(self):
        self.redis.set("autre:application:donnees", "conserver")
        with contextlib.redirect_stdout(io.StringIO()):
            mesures, statistiques = benchmark(self.b, repetitions=3)
        self.assertEqual(len(mesures), 3)
        self.assertEqual(statistiques, {"hits": 9, "misses": 3, "taux_succes_pct": 75})
        self.assertEqual(self.redis.get("autre:application:donnees"), "conserver")

    def test_panne_redis_repli_et_benchmark_strict(self):
        with patch.object(self.redis, "get", side_effect=ConnectionError("arrêt")):
            with self.assertRaises(ConnectionError):
                self.b.chiffre_affaires_par_categorie_cache()
            self.b.strict = False
            with self.assertWarns(UserWarning):
                self.assertEqual(self.b.chiffre_affaires_par_categorie_cache(),
                                 self.b.chiffre_affaires_par_categorie())

    def test_panne_ecriture_cache_et_invalidation(self):
        self.b.strict = False
        with patch.object(self.redis, "set", side_effect=ConnectionError("arrêt")):
            with self.assertWarns(UserWarning):
                self.assertEqual(self.b.top_villes_cache(), self.b.top_villes())
        with patch.object(self.redis, "delete", side_effect=ConnectionError("arrêt")):
            with self.assertWarns(UserWarning):
                self.b.ajouter_commande({"reference": "INSEREE"})
        self.assertEqual(self.col.count_documents({"reference": "INSEREE"}), 1)


if __name__ == "__main__":
    unittest.main()
