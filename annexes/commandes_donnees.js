// Charge 100 000 commandes dans la collection commandes.
// Ce script utilise une boucle : il ne pese que quelques lignes.

const villes = ["Rabat","Casablanca","Sale","Fes","Marrakech","Tanger","Agadir","Meknes","Oujda","Kenitra"];
const cats   = ["Peripherique","Ordinateur","Vetement","Livre","Alimentaire"];
const tagsPool = ["promo","nouveau","solde","populaire","import","local"];

db.commandes.drop();

let lot = [];
for (let i = 1; i <= 100000; i++) {
  const nbTags = 1 + Math.floor(Math.random() * 3);
  const tags = [];
  while (tags.length < nbTags) {
    const t = tagsPool[Math.floor(Math.random() * tagsPool.length)];
    if (!tags.includes(t)) tags.push(t);
  }
  lot.push({
    reference: "CMD-" + String(i).padStart(6, "0"),
    client: {
      nom:   "Client" + (1 + Math.floor(Math.random() * 5000)),
      ville: villes[Math.floor(Math.random() * villes.length)]
    },
    categorie: cats[Math.floor(Math.random() * cats.length)],
    montant:   Math.floor(50 + Math.random() * 9950),
    tags:      tags
  });

  if (lot.length === 5000) {
    db.commandes.insertMany(lot);
    lot = [];
  }
}
if (lot.length > 0) db.commandes.insertMany(lot);

print("Documents charges : " + db.commandes.countDocuments());
