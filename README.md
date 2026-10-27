# Projet B1 : un cache Redis devant MongoDB

Les missions 1 à 7 sont implémentées. Le code reprend vos trois requêtes, corrige
la conversion en millisecondes et ajoute le cache, ses compteurs, l'invalidation,
le graphique et la génération du compte rendu en français.

**Statut des résultats :** les serveurs MongoDB et Redis n'étaient pas disponibles
dans l'environnement de préparation. Aucun temps réel ni capture n'est fourni.
Le PDF inclus est préparatoire. Les tests avec doublures vérifient le comportement,
pas la performance. Votre exécution locale produit les chiffres à rendre.

## 1. Installation

Depuis ce dossier :

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Si MongoDB et Redis tournent déjà sur localhost:27017 et localhost:6379, gardez-les.
Sinon, avec Docker et Compose installés :

```bash
docker compose up -d
```

Attendez que les deux serveurs soient prêts. Le compose fourni utilise MongoDB 8.0
et Redis 7.4, accessibles seulement depuis la machine locale. MongoDB garde ses
données dans un volume. Il s'agit d'un environnement de cours sans authentification.

URI personnalisées, facultatives :

```bash
export MONGO_URI='mongodb://localhost:27017'
export REDIS_URL='redis://localhost:6379/0'
```

## 2. Données

**Vos 100 000 documents sont déjà chargés : sautez cette étape.**

Pour une collection vide uniquement :

```bash
python charger_donnees.py
```

Ce générateur Python reproduit le schéma et les distributions du script JavaScript
fourni, avec une graine fixe pour être reproductible. Les valeurs exactes diffèrent
de votre génération aléatoire initiale. Aucun `drop()` n'est exécuté et le script
refuse une collection non vide. Votre script initial est du JavaScript pour
**mongosh**, même si le bloc du message portait l'étiquette Python.

## 3. Mesures, démonstration et rapport

```bash
python projet.py --noms 'Prénom Nom 1' 'Prénom Nom 2' 'Prénom Nom 3'
```

Sans --noms, trois emplacements restent à compléter. Le programme vérifie le
nombre de documents, crée l'index reference et effectue 100 répétitions par
fonction et par moyenne. Le premier appel avec cache est mesuré séparément.
L'index natif non unique suffit à la consigne ; les références générées sont distinctes.

La mission 6 insère temporairement CMD-100001, montre le cache périmé, supprime
sa commande de test et la réinsère avec invalidation. Elle vérifie +5000 pour
Livre, puis supprime son document de test pour rendre l'expérience répétable.
Si CMD-100001 existe au départ, le script refuse de l'effacer. Vérifiez son origine
avant toute suppression manuelle. `--sans-demo` désactive cette étape.

Fichiers produits dans `resultats/` :

- `mesures.json` : résultats, compteurs, totaux de démonstration et versions.
- `mesures.csv` : tableau exploitable dans un tableur.
- `comparaison.png` : graphique à échelle logarithmique.
- `compte_rendu.pdf` : rapport avec les résultats et les réponses de réflexion.
- `execution.txt` : journal de la sortie standard (les erreurs restent au terminal).

Pour raccourcir une répétition de la démonstration :

```bash
python projet.py --repetitions 10
```

Rendre les mesures à 100 répétitions si possible. Les connexions et lectures
MongoDB sont préchauffées ; « sans cache » signifie sans Redis, pas sans le cache
interne de MongoDB ou du système. Le benchmark inclut les INCR Redis. Le gain
peut être inférieur à 1 pour la recherche indexée : conserver ce résultat.

## 4. Captures d'écran obligatoires

Prenez des captures réelles de votre exécution : connexions/count/index, résultats
des fonctions, tableau de temps, HIT/MISS et TTL, mission 6, graphique. Déposez
les PNG dans `resultats/captures/`, puis régénérez le PDF sans refaire les mesures :

```bash
python rapport.py resultats/mesures.json
```

Exemples de commandes si redis-cli et mongosh sont installés :

```bash
mongosh boutique --eval 'db.commandes.countDocuments({})'
mongosh boutique --eval 'db.commandes.getIndexes()'
redis-cli GET 'commande:CMD-073412:document'
redis-cli TTL 'commande:CMD-073412:document'
redis-cli MGET 'cache:b1:hits' 'cache:b1:misses'
```

Les clés expirent après 60 s : exécutez GET/TTL rapidement, ou appelez à nouveau
la fonction cache dans une session Python. Les compteurs observés après la
mission 6 incluent aussi la démo ; le rapport conserve ceux du benchmark seul.

## 5. Réutilisation des fonctions

```python
from pymongo import MongoClient
from redis import Redis
from projet import Boutique

mongo = MongoClient('mongodb://localhost:27017')
redis = Redis(host='localhost', port=6379, decode_responses=True,
              socket_connect_timeout=2, socket_timeout=2)
b = Boutique(mongo.boutique.commandes, redis)
print(b.commande_par_reference_cache('CMD-073412'))
print(b.chiffre_affaires_par_categorie_cache())
print(b.top_villes_cache(5))
```

En usage normal, une panne Redis déclenche une lecture MongoDB. Pendant les
mesures, strict=True force un échec visible. En cas de panne lors de
l'invalidation, l'insertion est déjà effectuée : ne pas la répéter. Après reprise
de Redis, appeler `b.vider_cache()` avant de reprendre les lectures avec cache.
L'invalidation est adaptée à la démonstration séquentielle ; elle ne fournit pas
de transaction distribuée ni de garantie de cohérence en concurrence.

## 6. Rendu et oral

Rendez les fichiers Python, le PDF **généré localement avec noms et captures**, et
préparez l'oral à trois à l'aide de `ORAL.md`. Le PDF préparatoire inclus ne doit
pas être rendu tel quel. Aucune interface web n'est nécessaire : elle est facultative.

Les clés effacées sont uniquement celles du plan de nommage du projet. Réservez
ce nommage à l'exercice et n'utilisez pas ces clés pour une autre application.

## Tests de comportement (facultatif)

```bash
python -m pip install mongomock fakeredis
python -m unittest discover -s tests -v
```

Ces tests utilisent des doublures en mémoire ; ils ne remplacent pas une
validation sur vos vrais serveurs ni le benchmark des 100 000 commandes.
