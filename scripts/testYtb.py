# clean_youtube_nan.py
from pymongo import MongoClient

client = MongoClient("mongodb+srv://aichasaaydi156_db_user:PYUiGCYZRmHLw9gq@recipycluster.xfanipy.mongodb.net/?retryWrites=true&w=majority")
db = client.REcettesDB

# Trouver toutes les recettes avec youtube = "nan"
nan_recipes = db.recipes.find({
    "$or": [
        {"youtube": "nan"},
        {"youtube": "NaN"},
        {"youtube": {"$type": "double"}},  # Les NaN en MongoDB sont des doubles
        {"strYoutube": "nan"},
        {"strYoutube": "NaN"},
        {"strYoutube": {"$type": "double"}}
    ]
})

count = 0
for recipe in nan_recipes:
    # Mettre à jour le champ youtube à une chaîne vide
    update_data = {}
    
    if recipe.get("youtube") in ["nan", "NaN"] or (isinstance(recipe.get("youtube"), float) and recipe["youtube"] != recipe["youtube"]):  # NaN check for float
        update_data["youtube"] = ""
    
    if recipe.get("strYoutube") in ["nan", "NaN"] or (isinstance(recipe.get("strYoutube"), float) and recipe["strYoutube"] != recipe["strYoutube"]):
        update_data["strYoutube"] = ""
    
    if update_data:
        db.recipes.update_one(
            {"_id": recipe["_id"]},
            {"$set": update_data}
        )
        count += 1
        print(f"✅ Recette {recipe.get('id', recipe.get('_id'))} nettoyée")

print(f"\n🎉 {count} recettes avec 'nan' ont été nettoyées")

# Vérifier aussi les autres champs string qui pourraient contenir "nan"
other_fields = ["category", "area", "name", "instructions"]
for field in other_fields:
    nan_in_field = db.recipes.count_documents({
        field: {"$in": ["nan", "NaN"]}
    })
    if nan_in_field > 0:
        print(f"⚠️  {nan_in_field} recettes avec {field} = 'nan'")
        # Optionnel: nettoyer ces champs aussi
        db.recipes.update_many(
            {field: {"$in": ["nan", "NaN"]}},
            {"$set": {field: ""}}
        )