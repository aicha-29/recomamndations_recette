# backend/app/routes/users.py
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from datetime import datetime, timedelta
from typing import List, Optional
import jwt
from bson import ObjectId
import bcrypt
from pydantic import BaseModel, Field, EmailStr
import threading

from ..db import db
from ..models.user import UserCreate, UserLogin, UserInDB, Token, UserPreferences
from ..models.recipe import RecipeBase, RecipeRecommendation
from ..services.recommendations import recommendation_service

router = APIRouter(prefix="/users", tags=["users"])

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="users/login")

# Configuration JWT
SECRET_KEY = "233456789QWERTYUIOPASDFGHJKLZXCVBNM"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 1000000000

# ============= MODÈLES PYDANTIC =============
class RecordViewRequest(BaseModel):
    time_spent: int = Field(..., gt=0, le=3600, description="Temps passé en secondes (1-3600)")

class LikeRecipeRequest(BaseModel):
    action: Optional[str] = Field("toggle", description="Action: 'like', 'unlike', ou 'toggle'")

class UpdateProfileRequest(BaseModel):
    username: Optional[str] = Field(None, min_length=3, max_length=50)
    email: Optional[EmailStr] = None

# ============= FONCTIONS UTILITAIRES =============
def update_user_profile_background(user_id: str):
    """Met à jour le profil utilisateur en arrière-plan"""
    def update_task():
        try:
            from ..services.recommendations import recommendation_service
            
            user_doc = db.users.find_one({"_id": ObjectId(user_id)})
            if user_doc:
                user = UserInDB(
                    id=str(user_doc["_id"]),
                    email=user_doc["email"],
                    username=user_doc["username"],
                    hashed_password=user_doc["hashed_password"],
                    first_login=user_doc.get("first_login", True),
                    preferences=UserPreferences(**user_doc.get("preferences", {}))
                )
                
                # Mettre à jour le profil
                recommendation_service.update_user_profile(user)
                print(f"✅ Profil mis à jour en background pour l'utilisateur {user_id}")
        except Exception as e:
            print(f"❌ Erreur lors de la mise à jour du profil en background: {e}")
    
    # Démarrer dans un thread séparé
    thread = threading.Thread(target=update_task, daemon=True)
    thread.start()

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def get_current_user(token: str = Depends(oauth2_scheme)):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("sub")
        if user_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token invalide"
            )
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token expiré"
        )
    except jwt.JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token invalide"
        )
    
    user = db.users.find_one({"_id": ObjectId(user_id)})
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Utilisateur non trouvé"
        )
    
    # Assurer que les champs profile_vector existent
    preferences = user.get("preferences", {})
    if "profile_vector" not in preferences:
        preferences["profile_vector"] = None
    if "vector_last_updated" not in preferences:
        preferences["vector_last_updated"] = None
    
    # Assurer que les autres champs existent
    for field in ["categories", "areas", "tags", "ingredients", "restrictions", "liked_recipes", "time_spent"]:
        if field not in preferences:
            preferences[field] = [] if field in ["categories", "areas", "tags", "ingredients", "restrictions", "liked_recipes"] else {}
    
    return UserInDB(
        id=str(user["_id"]),
        email=user["email"],
        username=user["username"],
        hashed_password=user["hashed_password"],
        first_login=user.get("first_login", True),
        preferences=UserPreferences(**preferences),
        created_at=user.get("created_at", datetime.utcnow())
    )

# ============= ENDPOINTS =============

@router.post("/debug/force-update-profile")
async def force_update_profile(current_user: UserInDB = Depends(get_current_user)):
    """Endpoint de débogage pour forcer la mise à jour du profil"""
    print(f"🔧 Forçage de la mise à jour du profil pour {current_user.id}")
    
    from ..services.recommendations import recommendation_service
    
    try:
        # Forcer la mise à jour
        user_profile = recommendation_service.update_user_profile(current_user)
        
        # Récupérer l'utilisateur mis à jour
        updated_user = db.users.find_one({"_id": ObjectId(current_user.id)})
        
        return {
            "message": "Profil forcément mis à jour",
            "profile_vector_exists": updated_user.get("preferences", {}).get("profile_vector") is not None,
            "profile_vector_size": len(updated_user.get("preferences", {}).get("profile_vector", [])),
            "vector_last_updated": updated_user.get("preferences", {}).get("vector_last_updated"),
            "liked_recipes_count": len(updated_user.get("preferences", {}).get("liked_recipes", [])),
            "time_spent_recipes": len(updated_user.get("preferences", {}).get("time_spent", {}))
        }
    except Exception as e:
        print(f"❌ Erreur lors du forçage de la mise à jour: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/signup", response_model=Token)
async def signup(user: UserCreate):
    existing_user = db.users.find_one({"email": user.email})
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email déjà utilisé"
        )
    
    hashed_password = bcrypt.hashpw(user.password.encode('utf-8'), bcrypt.gensalt())
    
    user_data = {
        "email": user.email,
        "username": user.username,
        "hashed_password": hashed_password.decode('utf-8'),
        "first_login": True,
        "preferences": {
            "categories": [],
            "areas": [],
            "tags": [],
            "ingredients": [],
            "restrictions": [],
            "liked_recipes": [],
            "time_spent": {},
            "profile_vector": None,
            "vector_last_updated": None
        },
        "created_at": datetime.utcnow()
    }
    
    result = db.users.insert_one(user_data)
    
    access_token = create_access_token(data={"sub": str(result.inserted_id)})
    
    return Token(
        access_token=access_token,
        token_type="bearer",
        user_id=str(result.inserted_id),
        first_login=True
    )

@router.post("/login", response_model=Token)
async def login(form_data: UserLogin):
    user = db.users.find_one({"email": form_data.email})
    
    if not user or not bcrypt.checkpw(
        form_data.password.encode('utf-8'),
        user["hashed_password"].encode('utf-8')
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email ou mot de passe incorrect"
        )
    
    access_token = create_access_token(data={"sub": str(user["_id"])})
    
    return Token(
        access_token=access_token,
        token_type="bearer",
        user_id=str(user["_id"]),
        first_login=user.get("first_login", True)
    )

@router.put("/profile")
async def update_profile(
    profile_data: UpdateProfileRequest,
    current_user: UserInDB = Depends(get_current_user)
):
    """Met à jour les informations de base du profil"""
    update_data = {}
    
    # Validation et construction des données de mise à jour
    if profile_data.username is not None:
        if len(profile_data.username) < 3:
            raise HTTPException(
                status_code=400,
                detail="Le nom d'utilisateur doit contenir au moins 3 caractères"
            )
        update_data["username"] = profile_data.username
    
    if profile_data.email is not None:
        # Vérifier que l'email n'est pas déjà utilisé par un autre utilisateur
        existing_user = db.users.find_one({
            "email": profile_data.email,
            "_id": {"$ne": ObjectId(current_user.id)}
        })
        if existing_user:
            raise HTTPException(
                status_code=400,
                detail="Cet email est déjà utilisé par un autre compte"
            )
        update_data["email"] = profile_data.email
    
    # Si aucune donnée à mettre à jour
    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="Aucune donnée à mettre à jour"
        )
    
    # Mettre à jour dans la base de données
    result = db.users.update_one(
        {"_id": ObjectId(current_user.id)},
        {"$set": update_data}
    )
    
    if result.modified_count == 0:
        raise HTTPException(
            status_code=500,
            detail="Échec de la mise à jour du profil"
        )
    
    return {
        "message": "Profil mis à jour avec succès",
        "updated_fields": list(update_data.keys())
    }

@router.post("/update-preferences")
async def update_preferences(
    preferences: UserPreferences,
    current_user: UserInDB = Depends(get_current_user)
):
    """Met à jour les préférences de l'utilisateur"""
    # Assurer que les nouveaux champs sont inclus
    preferences_dict = preferences.dict()
    if "profile_vector" not in preferences_dict:
        preferences_dict["profile_vector"] = current_user.preferences.profile_vector
    if "vector_last_updated" not in preferences_dict:
        preferences_dict["vector_last_updated"] = current_user.preferences.vector_last_updated
    
    result = db.users.update_one(
        {"_id": ObjectId(current_user.id)},
        {
            "$set": {
                "preferences": preferences_dict,
                "first_login": False
            }
        }
    )
    
    if result.modified_count == 0:
        raise HTTPException(
            status_code=500,
            detail="Échec de la mise à jour des préférences"
        )
    
    # Mettre à jour le profil vectoriel
    update_user_profile_background(current_user.id)
    
    return {
        "message": "Préférences mises à jour",
        "first_login": False,
        "updated_preferences": list(preferences_dict.keys())
    }

@router.post("/like-recipe/{recipe_id}")
async def like_recipe(
    recipe_id: str,
    request: LikeRecipeRequest = None,
    current_user: UserInDB = Depends(get_current_user)
):
    if request is None:
        request = LikeRecipeRequest()
    
    liked_recipes = current_user.preferences.liked_recipes
    
    if request.action == "unlike" or (request.action == "toggle" and recipe_id in liked_recipes):
        result = db.users.update_one(
            {"_id": ObjectId(current_user.id)},
            {"$pull": {"preferences.liked_recipes": recipe_id}}
        )
        liked = False
        message = "Recette retirée des favoris"
    else:
        if recipe_id not in liked_recipes:
            result = db.users.update_one(
                {"_id": ObjectId(current_user.id)},
                {"$push": {"preferences.liked_recipes": recipe_id}}
            )
        liked = True
        message = "Recette ajoutée aux favoris"
    
    # Mettre à jour le profil vectoriel en arrière-plan
    update_user_profile_background(current_user.id)
    
    return {
        "message": message,
        "recipe_id": recipe_id,
        "liked": liked
    }

@router.post("/record-view/{recipe_id}")
async def record_view(
    recipe_id: str,
    request: RecordViewRequest,
    current_user: UserInDB = Depends(get_current_user)
):
    current_time = current_user.preferences.time_spent.get(recipe_id, 0)
    new_time = current_time + request.time_spent
    
    result = db.users.update_one(
        {"_id": ObjectId(current_user.id)},
        {"$set": {f"preferences.time_spent.{recipe_id}": new_time}}
    )
    
    if result.modified_count == 0:
        raise HTTPException(
            status_code=500,
            detail="Échec de l'enregistrement du temps de visualisation"
        )
    
    # Mettre à jour le profil vectoriel si temps significatif
    if request.time_spent > 30:  # 30 secondes minimum
        update_user_profile_background(current_user.id)
    
    return {
        "message": "Temps enregistré",
        "recipe_id": recipe_id,
        "time_spent": new_time,
        "added": request.time_spent
    }

@router.get("/recommendations", response_model=List[RecipeRecommendation])
async def get_recommendations(
    current_user: UserInDB = Depends(get_current_user)
):
    if current_user.first_login:
        print("🎯 Première connexion - recommandations initiales")
        recommendations = recommendation_service.get_initial_recommendations(
            current_user.preferences.dict()
        )
    else:
        print("🎯 Recommandations personnalisées")
        recommendations = recommendation_service.get_personalized_recommendations(current_user)
    
    return recommendations

@router.get("/profile")
async def get_profile(current_user: UserInDB = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "email": current_user.email,
        "username": current_user.username,
        "first_login": current_user.first_login,
        "preferences": current_user.preferences.dict(),
        "created_at": current_user.created_at
    }

@router.get("/stats")
async def get_stats(current_user: UserInDB = Depends(get_current_user)):
    """Récupère les statistiques détaillées de l'utilisateur"""
    time_spent = current_user.preferences.time_spent
    
    # Calculer diverses statistiques
    total_time_spent = sum(time_spent.values())
    unique_recipes_viewed = len(time_spent)
    average_time_per_recipe = total_time_spent / unique_recipes_viewed if unique_recipes_viewed > 0 else 0
    
    return {
        "total_time_spent_seconds": total_time_spent,
        "total_time_spent_minutes": total_time_spent // 60,
        "total_time_spent_hours": round(total_time_spent / 3600, 2),
        "unique_recipes_viewed": unique_recipes_viewed,
        "average_time_per_recipe": round(average_time_per_recipe, 1),
        "liked_recipes_count": len(current_user.preferences.liked_recipes),
        "profile_vector_exists": current_user.preferences.profile_vector is not None,
        "profile_vector_size": len(current_user.preferences.profile_vector) if current_user.preferences.profile_vector else 0,
        "vector_last_updated": current_user.preferences.vector_last_updated
    }

@router.get("/favorites", response_model=List[RecipeBase])
async def get_favorites(current_user: UserInDB = Depends(get_current_user)):
    liked_recipe_ids = current_user.preferences.liked_recipes
    
    if not liked_recipe_ids:
        return []
    
    favorites = []
    for recipe_id in liked_recipe_ids:
        # Chercher la recette
        recipe = db.recipes.find_one({"id": recipe_id})
        if not recipe:
            # Essayer avec _id
            try:
                recipe = db.recipes.find_one({"_id": ObjectId(recipe_id)})
            except:
                continue
        
        if recipe:
            # Déterminer les champs
            recipe_id_val = str(recipe.get("id") or recipe.get("_id") or "")
            name = recipe.get("name") or "Recette sans nom"
            category = recipe.get("category") or ""
            area = recipe.get("area") or ""
            thumbnail = recipe.get("thumb") or ""
            
            # Extraire les tags
            tags = []
            tags_field = recipe.get("tags")
            if tags_field:
                if isinstance(tags_field, list):
                    tags = [str(tag).strip() for tag in tags_field if tag and str(tag).strip()]
                else:
                    tags = [tag.strip() for tag in str(tags_field).split(",") if tag.strip()]
            
            # Extraire les instructions
            instructions = recipe.get("instructions") or ""
            
            # Extraire les ingrédients
            ingredients = []
            if "ingredients" in recipe and isinstance(recipe["ingredients"], list):
                ingredients_list = recipe.get("ingredients", [])
                measures_list = recipe.get("measures", [])
                
                for i in range(min(len(ingredients_list), len(measures_list))):
                    ingredient = ingredients_list[i]
                    measure = measures_list[i] if i < len(measures_list) else ""
                    if ingredient and str(ingredient).strip():
                        ingredients.append(f"{measure} {ingredient}".strip())
            
            favorites.append(RecipeBase(
                id=recipe_id_val,
                name=name,
                category=category,
                area=area,
                tags=tags,
                ingredients=ingredients,
                instructions=instructions,
                thumbnail=thumbnail
            ))
    
    return favorites

@router.delete("/account")
async def delete_account(
    current_user: UserInDB = Depends(get_current_user)
):
    """Supprime le compte utilisateur"""
    # Supprimer les données utilisateur
    result = db.users.delete_one({"_id": ObjectId(current_user.id)})
    
    if result.deleted_count == 0:
        raise HTTPException(
            status_code=500,
            detail="Échec de la suppression du compte"
        )
    
    return {"message": "Compte supprimé avec succès"}