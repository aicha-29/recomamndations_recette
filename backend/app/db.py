#connexion avec mongodb atlas
from pymongo import MongoClient
from pymongo.server_api import ServerApi
import os
from dotenv import load_dotenv


load_dotenv()
class Database:
    def __init__(self):
        self.client = None
        self.db = None
        

    def connect(self):
        try:
            self.client = MongoClient(
                "mongodb+srv://aichasaaydi156_db_user:PYUiGCYZRmHLw9gq@recipycluster.xfanipy.mongodb.net/?retryWrites=true&w=majority",
                server_api=ServerApi('1')
            )
            self.db = self.client["REcettesDB"]
            print("✅ Connecté à MongoDB Atlas")
            return self.db
        except Exception as e:
            print(f"❌ Erreur de connexion MongoDB: {e}")
            raise

    def disconnect(self):
        if self.client:
            self.client.close()

db_instance = Database()
db = db_instance.connect()