# Présentation orale : 10 minutes + 5 minutes de questions

Remplacez les emplacements de noms et utilisez uniquement les chiffres produits
par votre exécution. Chaque membre intervient. Ouvrez avant l'oral le rapport,
le graphique, le terminal et une session Python prête à exécuter les fonctions.

## Membre 1 : contexte, MongoDB et protocole (0:00 à 3:00)

- **0:00 à 0:45.** « Nous avons une boutique de 100 000 commandes. Nous voulons
  accélérer trois lectures fréquentes du tableau de bord et mesurer les limites du cache. »
- **0:45 à 1:30.** Montrer les trois résultats et l'index reference. Expliquer que
  retrouver une commande indexée demande moins de travail qu'agréger 100 000 commandes.
- **1:30 à 3:00.** Présenter perf_counter, les millisecondes, les 100 répétitions,
  le premier MISS et les HIT suivants. Montrer le tableau et le gain calculé.
  Dire que le temps « sans cache » conserve les caches internes de MongoDB.

## Membre 2 : cache et démonstration des lectures (3:00 à 6:00)

- **3:00 à 4:00.** Présenter trois clés, JSON, SET EX 60 et INCR.
  Expliquer pourquoi n fait partie de la clé top_villes et pourquoi _id est exclu de find_one.
- **4:00 à 5:30.** Démonstration, dans `python` lancé depuis le dossier :

```python
from pymongo import MongoClient
from redis import Redis
from projet import Boutique, mesurer, CLE_CA

m = MongoClient('mongodb://localhost:27017')
r = Redis(host='localhost', decode_responses=True,
          socket_connect_timeout=2, socket_timeout=2)
b = Boutique(m.boutique.commandes, r, strict=True)
b.vider_cache()
print('MongoDB :', mesurer(b.chiffre_affaires_par_categorie), 'ms')
print('Premier appel :', mesurer(b.chiffre_affaires_par_categorie_cache, 1), 'ms')
print('Cache chaud :', mesurer(b.chiffre_affaires_par_categorie_cache), 'ms')
print(b.statistiques_cache())
print('TTL :', r.ttl(CLE_CA))
```

- **5:30 à 6:00.** Lire le graphique et le taux. Une recherche indexée peut même
  être ralentie par Redis : expliquer le résultat observé plutôt que promettre un gain.

## Membre 3 : invalidation, limites et choix (6:00 à 10:00)

- **6:00 à 8:00.** Afficher le total Livre avant ajout, le total ancien après
  insertion directe et le total actualisé après invalidation :

```python
from projet import demonstration_invalidation
print(demonstration_invalidation(b))
```

  Ouvrir la fonction et pointer les étapes : insertion directe, lecture ancienne,
  suppression du document de test, ajout avec invalidation, vérification +5000.
  La fonction nettoie sa commande à la fin pour permettre une nouvelle démo.
- **8:00 à 9:00.** Justifier 60 s pour le tableau de bord. Pour un stock, durée
  plus courte et invalidation à chaque mouvement ; achat validé dans la source de vérité.
- **9:00 à 10:00.** Expliquer la lecture directe de MongoDB si Redis est arrêté,
  l'augmentation possible de charge, et les limites de cohérence en concurrence.
  Conclure à partir des vrais chiffres : quelle requête bénéficie le plus du cache ?

## Questions possibles et réponses courtes

| Question | Réponse |
|---|---|
| Redis évite-t-il toutes les lectures MongoDB ? | Non : MISS, expiration et invalidation nécessitent MongoDB. |
| Pourquoi le premier appel est-il plus lent ? | Il vérifie Redis, calcule dans MongoDB et enregistre le JSON. |
| Pourquoi pas une seule clé pour top_villes ? | Le résultat dépend de n : top 5 et top 10 sont différents. |
| Pourquoi invalider les villes après ajout ? | Une commande supplémentaire modifie les compteurs des villes. |
| Le taux de 99,01 % est-il universel ? | Non, c'est 100 HIT après un MISS par requête dans ce protocole. |
| Le TTL suffit-il à garantir un stock exact ? | Non. Il limite l'ancienneté ; l'achat exige une mise à jour atomique. |
| Faut-il supprimer _id dans une agrégation ? | Ici non : après $group, _id est une chaîne, pas un ObjectId. |
| Un gain inférieur à 1 est-il une erreur ? | Non : le coût du cache peut dépasser celui d'une lecture indexée. |
| L'invalidation est-elle atomique avec MongoDB ? | Non. Le projet montre un scénario séquentiel ; la concurrence demande davantage. |
| Redis contient-il uniquement du texte ? | Il possède plusieurs structures ; ici nous utilisons des chaînes JSON et compteurs. |

## Vérification juste avant de rendre

- Trois noms sur la première page ; PDF local avec mesures et captures réelles.
- Aucun « à mesurer » dans la version finale ; mission 6 exécutée avec succès.
- Les serveurs sont prêts et la commande CMD-100001 n'existe pas avant la démo.
- Chaque membre sait expliquer sa partie et la formule du gain.
- Garder le rapport et execution.txt comme preuves si la démonstration échoue.
