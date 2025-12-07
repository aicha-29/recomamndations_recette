from pymongo import MongoClient

uri = "mongodb+srv://aichasaaydi156_db_user:<PYUiGCYZRmHLw9gq>@recipycluster.xfanipy.mongodb.net/?appName=REcipyCluster"

try:
    client = MongoClient(uri)
    db = client["test_db"]
    collection = db["test_collection"]

    result = collection.insert_one({"message": "MongoDB Atlas works!"})
    print("Document inserted with ID:", result.inserted_id)

    doc = collection.find_one({"_id": result.inserted_id})
    print("Document retrieved:", doc)

except Exception as e:
    print("Error:", e)
