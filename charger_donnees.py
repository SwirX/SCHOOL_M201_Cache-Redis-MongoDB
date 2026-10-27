"""Équivalent Python du générateur mongosh fourni ; refuse toute collection non vide."""
import os
import random
from pymongo import MongoClient


def charger(col):
    if col.count_documents({}):
        raise RuntimeError("Collection non vide : aucun document n'a été supprimé ni ajouté.")
    generateur = random.Random(42)
    villes = ["Rabat", "Casablanca", "Sale", "Fes", "Marrakech", "Tanger", "Agadir", "Meknes", "Oujda", "Kenitra"]
    categories = ["Peripherique", "Ordinateur", "Vetement", "Livre", "Alimentaire"]
    tags = ["promo", "nouveau", "solde", "populaire", "import", "local"]
    for debut in range(1, 100001, 5000):
        lot = []
        for i in range(debut, debut + 5000):
            lot.append({"reference": f"CMD-{i:06d}",
                        "client": {"nom": f"Client{generateur.randint(1, 5000)}", "ville": generateur.choice(villes)},
                        "categorie": generateur.choice(categories), "montant": generateur.randint(50, 9999),
                        "tags": generateur.sample(tags, generateur.randint(1, 3))})
        col.insert_many(lot)
    print("Documents chargés :", col.count_documents({}))
    col.create_index("reference")


if __name__ == "__main__":
    with MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017"), serverSelectionTimeoutMS=3000) as mongo:
        charger(mongo.boutique.commandes)
