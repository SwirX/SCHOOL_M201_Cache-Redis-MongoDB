"""Génère le graphique et le compte rendu PDF à partir de mesures réelles."""
import json
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
                               Image, PageBreak, KeepTogether)

SOURCES = [
    ("MongoDB - projections PyMongo", "https://www.mongodb.com/docs/languages/python/pymongo-driver/current/crud/query/project/"),
    ("MongoDB - index PyMongo", "https://www.mongodb.com/docs/languages/python/pymongo-driver/current/indexes/"),
    ("Redis - cache-aside", "https://redis.io/docs/latest/develop/use-cases/cache-aside/"),
    ("Redis - INCR", "https://redis.io/docs/latest/commands/incr/"),
]


def graphique(mesures, destination):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    positions = list(range(len(mesures)))
    fig, axe = plt.subplots(figsize=(8, 4))
    axe.bar([x - .18 for x in positions], [m["sans_cache_ms"] for m in mesures],
            width=.36, label="MongoDB sans cache", color="#324e75")
    axe.bar([x + .18 for x in positions], [m["cache_chaud_ms"] for m in mesures],
            width=.36, label="Redis, cache chaud", color="#0c9685")
    axe.set_xticks(positions, ["Commande\npar référence", "CA par\ncatégorie", "Top 5\nvilles"])
    axe.set_yscale("log")
    axe.set_ylabel("Temps moyen (ms), échelle logarithmique")
    axe.set_title("MongoDB et Redis : temps observés")
    axe.legend()
    axe.grid(axis="y", alpha=.2)
    fig.tight_layout()
    fig.savefig(destination, dpi=170)
    plt.close(fig)


def generer(donnees, sortie):
    sortie = Path(sortie)
    sortie.mkdir(parents=True, exist_ok=True)
    reel = donnees is not None
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="TexteB1", fontName="Helvetica", fontSize=10,
                             leading=14, spaceAfter=9, textColor=colors.HexColor("#263647")))
    styles.add(ParagraphStyle(name="PetitB1", parent=styles["TexteB1"], fontSize=8, leading=11))
    histoire = []
    def p(texte, style="TexteB1"):
        histoire.append(Paragraph(texte, styles[style]))
    def titre(texte):
        p(texte, "Heading1")
    def tableau(lignes, largeurs):
        contenu = [[Paragraph(escape(str(cellule)), styles["PetitB1"]) for cellule in ligne] for ligne in lignes]
        t = Table(contenu, colWidths=largeurs, repeatRows=1, hAlign="LEFT")
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dce9f3")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("GRID", (0, 0), (-1, -1), .35, colors.HexColor("#bdcbd6")),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ]))
        histoire.append(t)
        histoire.append(Spacer(1, .35 * cm))

    p("PROJET B1 / PYTHON + MONGODB + REDIS", "Heading3")
    p("Un cache Redis<br/>devant MongoDB", "Title")
    p("Compte rendu technique - travail en trinôme", "Heading2")
    noms = donnees["noms"] if reel else ["Nom 1 à compléter", "Nom 2 à compléter", "Nom 3 à compléter"]
    p("<b>Membres :</b> " + " / ".join(escape(n) for n in noms))
    p("<b>Statut :</b> " + ("mesures issues de l'exécution locale ; joindre les captures réelles avant dépôt."
        if reel else "DOCUMENT PRÉPARATOIRE. Aucune mesure réelle n'a été réalisée ici. "
        "Exécuter projet.py pour générer la version mesurée. Ne pas rendre ce document en l'état."))
    titre("1. Objectif et environnement")
    p("La base boutique contient 100 000 commandes. Le tableau de bord recherche une commande, "
      "calcule le chiffre d'affaires par catégorie et classe les villes selon leur activité. "
      "Redis mémorise les résultats pendant 60 secondes pour éviter des calculs répétés.")
    p("Les connexions sont contrôlées avec ping. Un index ascendant est créé sur reference. "
      "Les agrégations restent calculées par MongoDB lors d'un défaut de cache. "
      "Les tris ajoutent le nom de catégorie ou de ville comme second critère afin de stabiliser les égalités.")
    if reel:
        for cle, valeur in donnees["environnement"].items():
            p(f"<b>{escape(cle)} :</b> {escape(str(valeur))}", "PetitB1")
    else:
        p("Versions, machine et résultats : renseignés automatiquement au lancement.")
    titre("2. Plan de nommage des clés")
    tableau([
        ["Clé (objet:identifiant:champ)", "Contenu", "Expiration"],
        ["commande:CMD-073412:document", "Une commande, JSON", "60 s"],
        ["statistiques:categories:chiffre_affaires", "Liste des totaux par catégorie, JSON", "60 s"],
        ["statistiques:5:top_villes", "Top 5 villes, JSON (une clé par n)", "60 s"],
        ["cache:b1:hits", "Compteur de réponses trouvées", "Remise à zéro explicite"],
        ["cache:b1:misses", "Compteur de réponses absentes", "Remise à zéro explicite"],
    ], [9 * cm, 5 * cm, 3 * cm])
    p("Lecture : GET, puis INCR du compteur adapté. En cas de MISS, lecture MongoDB, "
      "json.dumps puis SET avec EX 60. En cas de HIT, json.loads restitue l'objet Python. "
      "Redis possède plusieurs types de données ; ce projet utilise des chaînes JSON et des compteurs.")

    histoire.append(PageBreak())
    titre("3. Protocole et résultats des mesures")
    repetitions = donnees["repetitions"] if reel else 100
    p(f"Chaque moyenne porte sur {repetitions} appels. Le temps est calculé avec "
      "time.perf_counter : (fin - début) × 1000 / répétitions. Les listes d'agrégation sont "
      "entièrement matérialisées dans les fonctions mesurées.")
    p("Les connexions et une lecture MongoDB sont préchauffées hors mesure. Les clés du projet et "
      "les compteurs sont vidés. On mesure MongoDB sans Redis, puis un premier appel Redis avec MISS, "
      "puis les appels suivants avec HIT. Les opérations GET, INCR et JSON font partie du temps du cache. "
      "Le programme refuse de valider un lot chaud contenant un MISS. Exécuter seul, sans autre client "
      "modifiant les clés pendant le benchmark.")
    lignes = [["Fonction", "Sans cache (ms)", "Premier (ms)", "Chaud (ms)", "Gain"]]
    if reel:
        for m in donnees["mesures"]:
            lignes.append([m["fonction"], f'{m["sans_cache_ms"]:.4f}', f'{m["premier_appel_ms"]:.4f}',
                           f'{m["cache_chaud_ms"]:.4f}', f'x{m["gain"]:.2f}'])
    else:
        for nom in ["Commande par référence", "CA par catégorie", "Top 5 villes"]:
            lignes.append([nom, "À mesurer", "À mesurer", "À mesurer", "À calculer"])
    tableau(lignes, [5 * cm, 3.1 * cm, 3.1 * cm, 3.1 * cm, 2.7 * cm])
    p("<b>Gain = temps moyen sans cache / temps moyen du cache chaud.</b> "
      "Un gain supérieur à 1 indique une accélération ; inférieur à 1, un ralentissement. "
      "Le premier appel inclut Redis puis MongoDB et l'enregistrement du résultat ; il peut être plus lent.")
    if reel:
        graphique(donnees["mesures"], sortie / "comparaison.png")
        histoire.append(Image(str(sortie / "comparaison.png"), width=16.5 * cm, height=8.25 * cm))
        plus_faible = min(donnees["mesures"], key=lambda m: m["gain"])
        p(f"Le plus faible gain observé concerne <b>{escape(plus_faible['fonction'])}</b> "
          f"(×{plus_faible['gain']:.2f}). Le graphique utilise une échelle logarithmique : "
          "chaque intervalle vertical correspond à un rapport multiplicatif.")
    else:
        p("<b>Graphique :</b> comparaison.png sera produit avec les vrais temps. "
          "Aucun graphique chiffré n'est inséré dans cette version préparatoire.")

    histoire.append(PageBreak())
    titre("4. Taux de succès")
    if reel:
        s = donnees["statistiques"]
        p(f"HIT = {s['hits']} ; MISS = {s['misses']} ; "
          f"taux observé = <b>{s['taux_succes_pct']:.2f} %</b>.")
    p(f"Taux = HIT / (HIT + MISS) × 100. Pour trois requêtes, avec un MISS initial puis "
      f"{repetitions} HIT par requête, le résultat théorique est "
      f"{3 * repetitions} / {3 * (repetitions + 1)} × 100 = "
      f"{100 * repetitions / (repetitions + 1):.2f} %. "
      "Les compteurs présentés sont figés avant la démonstration d'invalidation. "
      "Les lectures de contrôle d'égalité sont exclues de ces compteurs.")
    p("Ce taux élevé découle des répétitions des mêmes requêtes. Il ne représente pas "
      "nécessairement le trafic réel, où les références peuvent varier et les clés expirer.")
    titre("5. Démonstration de l'invalidation")
    p("1. Mettre le CA en cache et relever le total Livre.<br/>"
      "2. Insérer directement CMD-100001 : Client0001, Rabat, Livre, montant 5000, tags [promo].<br/>"
      "3. Relire avec cache : le total reste ancien tant que la clé n'a pas expiré.<br/>"
      "4. Supprimer uniquement la commande de test insérée, puis la réinsérer par ajouter_commande.<br/>"
      "5. La fonction écrit dans MongoDB puis supprime la clé de cette référence, celle du CA et "
      "toutes les clés top_villes. La lecture suivante recalcule les résultats.")
    demo = donnees.get("invalidation") if reel else None
    if demo:
        tableau([["Étape", "Montant Livre"], ["Avant ajout", demo["avant"]],
                 ["Après insertion directe, cache ancien", demo["apres_insertion_directe"]],
                 ["Après ajout avec invalidation", demo["apres_invalidation"]],
                 ["Différence vérifiée", demo["difference"]]], [12 * cm, 5 * cm])
    else:
        p("Montants de la démonstration : à relever lors de l'exécution "
          "(ou démonstration désactivée avec --sans-demo).")
    p("Le script vérifie une hausse exacte de 5000, puis retire sa commande de test et invalide "
      "à nouveau le cache : la base retrouve ses 100 000 documents. Si CMD-100001 existe avant "
      "la démonstration, il s'arrête sans la supprimer.")
    p("<b>Limite :</b> cette démonstration est séquentielle. L'écriture MongoDB et l'invalidation Redis "
      "ne forment pas une transaction commune ; une concurrence lecture/écriture peut réintroduire "
      "une valeur ancienne. Le TTL en borne la durée. En production, prévoir une stratégie de "
      "synchronisation, de versions ou de diffusion fiable des invalidations.")

    histoire.append(PageBreak())
    titre("6. Réponses aux questions de réflexion")
    p("<b>1. Où attend-on le plus faible gain ?</b><br/>"
      "La recherche par référence est généralement la moins accélérée : l'index demandé en mission 1 "
      "permet déjà une recherche ciblée dans MongoDB. Redis ajoute un aller-retour, un compteur et "
      "la désérialisation JSON. Le gain peut être faible ou négatif. Les agrégations parcourent et "
      "regroupent les commandes ; éviter de les recalculer est souvent plus rentable. "
      "Il faut confirmer cette attente avec le tableau réel.")
    p("<b>2. Quelles durées d'expiration ?</b><br/>"
      "Pour un tableau de bord de CA, 60 secondes constituent un compromis si une minute de retard "
      "est acceptable ; une vue moins critique pourrait tolérer plusieurs minutes. Pour le stock, "
      "un TTL beaucoup plus court, par exemple 1 à 5 secondes, et une invalidation à chaque "
      "mouvement limitent les écarts. La validation d'un achat doit s'appuyer sur une opération "
      "atomique dans la source de vérité : le TTL seul ne prévient pas la survente.")
    p("<b>3. Que faire si Redis s'arrête ?</b><br/>"
      "Sans gestion d'erreur, une exception peut interrompre la requête. L'application peut "
      "intercepter RedisError, utiliser un délai réseau court et lire directement MongoDB. "
      "Boutique le fait en mode normal. Le benchmark active strict=True pour échouer clairement "
      "plutôt que de publier des temps sans véritable cache. Une panne pendant l'invalidation "
      "est signalée après l'insertion déjà effectuée ; éviter de répéter cette insertion. "
      "Après reprise, vider les clés du projet avant de refaire confiance au cache.")
    p("<b>4. Pourquoi exclure _id ?</b><br/>"
      "Le champ _id natif d'une commande est un ObjectId, non pris en charge par json.dumps. "
      "La projection {'_id': 0} l'exclut de find_one. On pourrait aussi utiliser une conversion "
      "explicite ou Extended JSON. Dans les agrégations, _id représente ici une catégorie ou "
      "une ville, donc une chaîne JSON valide : il peut être conservé.")
    titre("7. Sources consultées")
    p("Énoncé fourni : Redis_Projet_B1_Cache_MongoDB.pdf, missions 1 à 7 et questions. "
      "Documentation officielle consultée le 27 octobre 2026.", "PetitB1")
    for nom, url in SOURCES:
        p(f'{escape(nom)}<br/><link href="{url}" color="#176b98">{escape(url)}</link>', "PetitB1")

    histoire.append(PageBreak())
    titre("8. Captures d'écran et preuves")
    captures = sorted((sortie / "captures").glob("*.png")) if (sortie / "captures").exists() else []
    if not captures:
        p("<b>Captures réelles à joindre avant le rendu.</b> Ce document ne contient aucune "
          "capture d'écran inventée. Le fichier execution.txt contient le journal de l'exécution.")
        p("Capturer les éléments suivants dans votre terminal :<br/>"
          "1. Connexions OK, 100 000 documents et index reference.<br/>"
          "2. Résultats des trois fonctions et tableau des temps.<br/>"
          "3. Compteurs HIT/MISS, une valeur JSON dans Redis et son TTL.<br/>"
          "4. Mission 6 : total ancien puis total augmenté de 5000.<br/>"
          "5. Graphique matplotlib.")
        p("Enregistrer les images PNG dans resultats/captures/, puis relancer seulement :<br/>"
          "python rapport.py resultats/mesures.json<br/>"
          "Les mesures enregistrées sont conservées ; les captures sont ajoutées au PDF.")
    else:
        from PIL import Image as PILImage
        for index, fichier in enumerate(captures):
            if index:
                histoire.append(PageBreak())
            p(escape(fichier.name), "Heading2")
            with PILImage.open(fichier) as image:
                largeur, hauteur = image.size
            facteur = min(17 * cm / largeur, 20 * cm / hauteur)
            histoire.append(Image(str(fichier), width=largeur * facteur, height=hauteur * facteur))
    def pied(canvas, doc):
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#526477"))
        canvas.drawString(2 * cm, 1.2 * cm, "Projet B1 - Cache Redis devant MongoDB")
        canvas.drawRightString(19 * cm, 1.2 * cm, str(doc.page))
    SimpleDocTemplate(str(sortie / "compte_rendu.pdf"), pagesize=(21 * cm, 29.7 * cm),
                      rightMargin=2 * cm, leftMargin=2 * cm, topMargin=1.6 * cm,
                      bottomMargin=1.8 * cm, title="Projet B1 - Cache Redis devant MongoDB").build(
                          histoire, onFirstPage=pied, onLaterPages=pied)


if __name__ == "__main__":
    import sys
    if len(sys.argv) == 2:
        fichier = Path(sys.argv[1])
        generer(json.loads(fichier.read_text(encoding="utf-8")), fichier.parent)
    else:
        generer(None, Path("rapport_preparatoire"))
