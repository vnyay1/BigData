// Exécuter avec mongosh, après l’import data/demo.
const catalogue = db.getSiblingDB("science");
const articles = catalogue.publications;
const annee = 2024, theme = "demo-f1", auteur = "demo-r1";
const valide = {status: "approved"};

// M1. Quels titres contiennent « contours » ? Le score donne la pertinence textuelle.
print("M1"); printjson(articles.find({...valide, $text: {$search: "contours"}}, {title: 1, score: {$meta: "textScore"}}).sort({score: {$meta: "textScore"}}).toArray());
// M2. Quelles publications associent cette année et ce thème ?
print("M2"); printjson(articles.find({...valide, year: annee, field_ids: theme}, {title: 1}).toArray());
// M3. Quels travaux ce chercheur a-t-il signés ?
print("M3"); printjson(articles.find({...valide, "authors.researcher_id": auteur}, {title: 1}).toArray());
// M4. Quels articles ont le plus de citations mondiales renseignées dans OpenAlex ?
print("M4"); printjson(articles.find({...valide, cited_by_count: {$type:"number"}}, {title: 1, cited_by_count: 1}).sort({cited_by_count:-1, publication_id:1}).limit(10).toArray());
// M5. Combien de travaux par année ? Chaque notice compte une fois.
const annees = [{$group:{_id:"$year", total:{$sum:1}}}, {$sort:{_id:1}}];
print("M5"); printjson(articles.aggregate([{$match:valide}, ...annees]).toArray());
// M6. Quels auteurs signent le plus de travaux distincts ?
print("M6"); printjson(articles.aggregate([{$match:valide}, {$unwind:"$authors"},
  {$group:{_id:"$authors.researcher_id", travaux:{$addToSet:"$publication_id"}}},
  {$project:{total:{$size:"$travaux"}}}, {$sort:{total:-1,_id:1}}]).toArray());
// M7. Combien de notices par lieu de publication identifié ?
print("M7"); printjson(articles.aggregate([{$match:valide}, {$lookup:{from:"venues",localField:"venue_id",foreignField:"venue_id",as:"venue"}},
  {$unwind:"$venue"}, {$group:{_id:"$venue.venue_id",nom:{$first:"$venue.name"},total:{$sum:1}}}]).toArray());
// M8. Quel est le volume validé et comment évolue-t-il ?
print("M8"); printjson(articles.aggregate([{$match:valide}, {$facet:{volume:[{$count:"total"}], parAnnee:annees}}]).toArray());
