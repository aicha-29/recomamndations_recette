# scripts/load_recipes_to_mongo.py
import pandas as pd
# scripts/load_recipes_to_mongo.py
import pandas as pd
from pymongo import MongoClient

# Charger le CSV
df = pd.read_csv("../data/recipes.csv")  # adapte le chemin si nécessaire

# Connexion MongoDB Atlas
client = MongoClient("mongodb+srv://aichasaaydi156_db_user:PYUiGCYZRmHLw9gq@recipycluster.xfanipy.mongodb.net/?retryWrites=true&w=majority")
db = client.REcettesDB
collection = db.recipes

for _, row in df.iterrows():
    # Construire la recette
    recipe = {
        "id": str(row['idMeal']),
        "name": row['strMeal'],
        "category": row['strCategory'],
        "area": row['strArea'],
        "instructions": row['strInstructions'],
        "thumb": row['strMealThumb'],
        "tags": row['strTags'].split(',') if pd.notna(row['strTags']) else [],
        "youtube": row['strYoutube'],
        "ingredients": [],
        "measures": [],
        "source": row.get('strSource', None),
        "dateModified": row.get('dateModified', None)
    }

    # Ajouter les ingrédients et mesures
    for i in range(1, 21):
        ingredient = row.get(f'strIngredient{i}', '')
        measure = row.get(f'strMeasure{i}', '')
        if pd.notna(ingredient) and ingredient.strip() != '':
            recipe['ingredients'].append(ingredient.strip())
            recipe['measures'].append(measure.strip() if pd.notna(measure) else '')

    # Insérer ou mettre à jour dans MongoDB
    collection.update_one(
        {"id": recipe["id"]}, 
        {"$set": recipe}, 
        upsert=True
    )

print("Toutes les recettes ont été chargées dans MongoDB Atlas !")
