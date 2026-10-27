from pymongo import MongoClient
import time

mongo = MongoClient('mongodb://localhost', 27017)

db = mongo['boutique']

col = db['commandes']

def pretty_print(doc, title="Document"):
    print(f"{title}:")
    if isinstance(doc, list):
        for d in doc:
            print("  -", end="")
            for key, value in d.items():
                print(f"    {key}: {value}")
    else:
        for key, value in doc.items():
            print(f"  {key}: {value}")
    print("\n")

def commande_par_reference(reference):
    return col.find_one({'reference': reference})

pretty_print(commande_par_reference("CMD-073412"), "Commande")

def chiffre_affaires_par_categorie():
    return list(col.aggregate([
        {
            "$group": {
                "_id": "$categorie",
                "montant_total": { "$sum": "$montant"}
            }
        },
        {
            "$sort": {"montant_total": -1}
        }
    ]))
    
pretty_print(chiffre_affaires_par_categorie(), "Chiffre d'affaires par catégorie")

def top_villes(n=5):
    return list(col.aggregate([
        {
            "$group": {
                "_id": "$client.ville",
                "nb_commandes": { "$sum": 1}
            }
        },
        {
            "$sort": {"nb_commandes": -1}
        },
        {
            "$limit": n
        }
    ]))
    
pretty_print(top_villes(5), "Top villes")

def mesurer(fonction, repetitions=100):
    start = time.perf_counter()
    for _ in range(repetitions):
        fonction()
    end = time.perf_counter()
    return (end - start) / repetitions * 1000

mesures = [mesurer(f) for f in (chiffre_affaires_par_categorie, lambda: commande_par_reference('CMD-073412'), top_villes)]

print(mesures)

# print(f"temps chiffre d'affaires par categorie: {mesurer(chiffre_affaires_par_categorie)} ms")
# print(f"temps commande par reference: {mesurer(lambda: commande_par_reference('CMD-073412'))} ms")
# print(f"temps top villes: {mesurer(top_villes)} ms")
