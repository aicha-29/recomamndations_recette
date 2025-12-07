# reset_profiles.py
from pymongo import MongoClient
from bson import ObjectId

client = MongoClient("mongodb+srv://aichasaaydi156_db_user:PYUiGCYZRmHLw9gq@recipycluster.xfanipy.mongodb.net/?retryWrites=true&w=majority")
db = client.REcettesDB

# Réinitialiser tous les profils vectoriels
result = db.users.update_many(
    {},
    {
        "$set": {
            "preferences.profile_vector": None,
            "preferences.vector_last_updated": None
        }
    }
)

print(f"✅ {result.modified_count} profils utilisateur réinitialisés")

# Vérifier l'utilisateur spécifique
user = db.users.find_one({"email": "douae@gmail.com"})
if user:
    print(f"\n📊 Utilisateur douae@gmail.com:")
    print(f"   ID: {user['_id']}")
    print(f"   liked_recipes: {user.get('preferences', {}).get('liked_recipes', [])}")
    print(f"   profile_vector: {user.get('preferences', {}).get('profile_vector')}")