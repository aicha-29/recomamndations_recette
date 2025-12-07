# backend/app/routes/recipes.py - ADAPTÉ À VOTRE STRUCTURE
from fastapi import APIRouter, HTTPException, Depends
from typing import List, Dict, Any, Optional
import json
import os
from bson import ObjectId

from ..db import db
from ..models.recipe import RecipeBase, SimilarRecipesRequest
from .users import get_current_user  # Import depuis routes/users.py
from ..models.user import UserInDB  # Gardez seulement le modèle

router = APIRouter(prefix="/recipes", tags=["recipes"])

# Charger le lookup JSON
current_dir = os.path.dirname(__file__)
lookup_path = os.path.join(current_dir, '../../../data/lookup_recettes.json')

try:
    with open(lookup_path, 'r', encoding='utf-8') as f:
        lookup = json.load(f)
    print(f"✅ Lookup JSON chargé avec {len(lookup)} recettes")
except FileNotFoundError:
    print("⚠️ Fichier lookup_recettes.json non trouvé")
    lookup = {}
except json.JSONDecodeError as e:
    print(f"❌ Erreur de lecture du lookup JSON: {e}")
    lookup = {}

def extract_ingredients_from_recipe(recipe_doc: Dict) -> List[str]:
    """Extrait les ingrédients d'un document MongoDB (VOTRE FORMAT)"""
    ingredients = []
    
    # VOTRE FORMAT: "ingredients" est une liste, "measures" est une liste séparée
    ingredients_list = recipe_doc.get("ingredients", [])
    measures_list = recipe_doc.get("measures", [])
    
    for i in range(min(len(ingredients_list), len(measures_list))):
        ingredient = ingredients_list[i]
        measure = measures_list[i] if i < len(measures_list) else ""
        
        # Vérifier si l'ingrédient n'est pas "nan" ou vide
        if ingredient and str(ingredient).strip().lower() != "nan":
            ingredient_str = str(ingredient).strip()
            measure_str = str(measure).strip() if measure else ""
            
            # Ne pas ajouter si c'est "nan" ou vide
            if ingredient_str and measure_str.lower() != "nan":
                ingredients.append(f"{measure_str} {ingredient_str}".strip())
    
    return ingredients


# def extract_ingredients_from_recipe(recipe_doc: Dict) -> List[str]:
#     """Extrait les ingrédients d'un document MongoDB (VOTRE FORMAT)"""
#     ingredients = []
    
#     # VOTRE FORMAT: "ingredients" est une liste, "measures" est une liste séparée
#     ingredients_list = recipe_doc.get("ingredients", [])
#     measures_list = recipe_doc.get("measures", [])
    
#     for i in range(min(len(ingredients_list), len(measures_list))):
#         ingredient = ingredients_list[i]
#         measure = measures_list[i] if i < len(measures_list) else ""
        
#         if ingredient and str(ingredient).strip() and str(ingredient).lower() != "nan":
#             ingredients.append(f"{measure} {ingredient}".strip())
    
#     return ingredients

# def format_recipe_for_response(recipe_doc: Dict) -> Dict[str, Any]:
#     """Formate un document MongoDB pour la réponse API (VOTRE FORMAT)"""
#     # Déterminer l'ID de la recette
#     recipe_id = str(recipe_doc.get("id") or recipe_doc.get("_id") or "")
    
#     # Extraire les tags (VOTRE FORMAT: tags est une liste)
#     tags_list = recipe_doc.get("tags", [])
#     tags = []
#     if tags_list and isinstance(tags_list, list):
#         tags = [str(tag).strip() for tag in tags_list if tag and str(tag).strip()]
    
#     # Instructions (nettoyer les \r\n)
#     instructions = recipe_doc.get("instructions", "")
#     if instructions:
#         instructions = instructions.replace("\r\n", "\n").strip()
    
#     return {
#         "id": recipe_id,
#         "name": recipe_doc.get("name", "Recette sans nom"),
#         "category": recipe_doc.get("category", ""),
#         "area": recipe_doc.get("area", ""),
#         "tags": tags,
#         "ingredients": extract_ingredients_from_recipe(recipe_doc),
#         "instructions": instructions,
#         "thumbnail": recipe_doc.get("thumb", ""),
#         "youtube":recipe_doc.get("youtube","")
#     }


def format_recipe_for_response(recipe_doc: Dict) -> Dict[str, Any]:
    """Formate un document MongoDB pour la réponse API (VOTRE FORMAT)"""
    # Déterminer l'ID de la recette
    recipe_id = str(recipe_doc.get("id") or recipe_doc.get("_id") or "")
    
    # Extraire les tags (VOTRE FORMAT: tags est une liste)
    tags_list = recipe_doc.get("tags", [])
    tags = []
    if tags_list and isinstance(tags_list, list):
        tags = [str(tag).strip() for tag in tags_list if tag and str(tag).strip()]
    
    # Instructions (nettoyer les \r\n)
    instructions = recipe_doc.get("instructions", "")
    if instructions:
        instructions = instructions.replace("\r\n", "\n").strip()
    
    # Extraire le lien YouTube - CORRECTION PRINCIPALE POUR GERER "nan"
    youtube_link = ""
    
    # 1. Vérifier si le champ 'youtube' existe directement
    youtube_field = recipe_doc.get("youtube")
    if youtube_field:
        # Convertir en string et vérifier si c'est "nan" ou vide
        youtube_str = str(youtube_field).strip()
        if youtube_str.lower() != "nan" and youtube_str:
            youtube_link = youtube_str
    
    # 2. Si vide, vérifier 'strYoutube'
    if not youtube_link:
        str_youtube = recipe_doc.get("strYoutube")
        if str_youtube:
            str_youtube_str = str(str_youtube).strip()
            if str_youtube_str.lower() != "nan" and str_youtube_str:
                youtube_link = str_youtube_str
    
    # 3. Si vide, vérifier 'source' (format alternatif)
    if not youtube_link:
        source_field = recipe_doc.get("source", "")
        source_str = str(source_field).strip()
        if source_str.lower() != "nan" and source_str and "youtube.com" in source_str:
            youtube_link = source_str
    
    # 4. Chercher dans les instructions
    if not youtube_link and instructions:
        import re
        youtube_regex = r'(https?:\/\/(?:www\.)?(?:youtube\.com\/watch\?v=|youtu\.be\/)[\w-]+)'
        match = re.search(youtube_regex, instructions)
        if match:
            youtube_link = match.group(0)
    
    # Assurer que youtube_link est une chaîne vide si null/None
    if not youtube_link or str(youtube_link).lower() == "nan":
        youtube_link = ""
    
    return {
        "id": recipe_id,
        "name": recipe_doc.get("name", "Recette sans nom"),
        "category": recipe_doc.get("category", ""),
        "area": recipe_doc.get("area", ""),
        "tags": tags,
        "ingredients": extract_ingredients_from_recipe(recipe_doc),
        "instructions": instructions,
        "thumbnail": recipe_doc.get("thumb", ""),
        "youtube": youtube_link  # Toujours une chaîne, jamais "nan"
    }
@router.get("/", response_model=List[RecipeBase])
async def get_recipes(
    limit: int = 20, 
    skip: int = 0,
    category: Optional[str] = None,
    area: Optional[str] = None
):
    """Récupère une liste de recettes depuis MongoDB"""
    try:
        query = {}
        
        # Ajouter des filtres optionnels (VOTRE FORMAT)
        if category and category.lower() != "all":
            query["category"] = {"$regex": f"^{category}$", "$options": "i"}
        
        if area and area.lower() != "all":
            query["area"] = {"$regex": f"^{area}$", "$options": "i"}
        
        # Récupérer les recettes depuis MongoDB
        cursor = db.recipes.find(query).skip(skip).limit(limit)
        recipes_docs = list(cursor)
        
        # Formater les recettes pour la réponse
        recipes = []
        for doc in recipes_docs:
            try:
                recipe = format_recipe_for_response(doc)
                recipes.append(recipe)
            except Exception as e:
                print(f"⚠️ Erreur lors du formatage de la recette {doc.get('_id')}: {e}")
                continue
        
        return recipes
        
    except Exception as e:
        print(f"❌ Erreur lors de la récupération des recettes: {e}")
        raise HTTPException(status_code=500, detail="Erreur serveur")

@router.get("/{recipe_id}", response_model=RecipeBase)
async def get_recipe(recipe_id: str):
    """Récupère une recette spécifique depuis MongoDB"""
    try:
        # Chercher par id (VOTRE FORMAT)
        recipe_doc = db.recipes.find_one({"id": recipe_id})
        
        if not recipe_doc:
            # Essayer avec _id si c'est un ObjectId MongoDB
            try:
                recipe_doc = db.recipes.find_one({"_id": ObjectId(recipe_id)})
            except:
                recipe_doc = None
        
        if not recipe_doc:
            raise HTTPException(status_code=404, detail="Recette non trouvée")
        
        return format_recipe_for_response(recipe_doc)
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Erreur lors de la récupération de la recette {recipe_id}: {e}")
        raise HTTPException(status_code=500, detail="Erreur serveur")

@router.post("/similar", response_model=List[RecipeBase])
async def get_similar_recipes(request: SimilarRecipesRequest):
    """Récupère les recettes similaires via lookup JSON"""
    try:
        similar_recipe_ids = set()
        
        # Récupérer les IDs similaires depuis le lookup
        for recipe_id in request.recipe_ids:
            if recipe_id in lookup:
                similar_recipe_ids.update(lookup[recipe_id][:request.limit])
        
        # Convertir en liste et limiter
        similar_ids = list(similar_recipe_ids)[:request.limit]
        
        # Récupérer les détails des recettes similaires depuis MongoDB
        similar_recipes = []
        for similar_id in similar_ids:
            try:
                recipe = await get_recipe(similar_id)
                similar_recipes.append(recipe)
            except HTTPException:
                continue  # Ignorer les recettes non trouvées
        
        return similar_recipes
        
    except Exception as e:
        print(f"❌ Erreur lors de la récupération des recettes similaires: {e}")
        raise HTTPException(status_code=500, detail="Erreur serveur")

@router.get("/search/")
async def search_recipes(
    q: str = "",
    category: str = "",
    area: str = "",
    tag: str = "",
    limit: int = 20,
    skip: int = 0
):
    """Recherche avancée de recettes dans MongoDB (VOTRE FORMAT)"""
    try:
        # Construire la requête MongoDB
        query = {}
        
        # Recherche par texte (dans le nom et instructions)
        if q:
            query["$or"] = [
                {"name": {"$regex": q, "$options": "i"}},
                {"instructions": {"$regex": q, "$options": "i"}}
            ]
        
        # Filtre par catégorie (VOTRE FORMAT)
        if category:
            query["category"] = {"$regex": f"^{category}$", "$options": "i"}
        
        # Filtre par cuisine (VOTRE FORMAT)
        if area:
            query["area"] = {"$regex": f"^{area}$", "$options": "i"}
        
        # Filtre par tag (VOTRE FORMAT: tags est une liste)
        if tag:
            query["tags"] = {"$elemMatch": {"$regex": tag, "$options": "i"}}
        
        # Exécuter la requête
        cursor = db.recipes.find(query).skip(skip).limit(limit)
        recipes_docs = list(cursor)
        
        # Formater les résultats
        results = []
        for doc in recipes_docs:
            try:
                recipe = format_recipe_for_response(doc)
                results.append(recipe)
            except Exception as e:
                print(f"⚠️ Erreur lors du formatage: {e}")
                continue
        
        # Compter le total (sans la limite)
        total = db.recipes.count_documents(query)
        
        return {
            "results": results,
            "total": total,
            "skip": skip,
            "limit": limit,
            "hasMore": (skip + limit) < total
        }
        
    except Exception as e:
        print(f"❌ Erreur lors de la recherche: {e}")
        raise HTTPException(status_code=500, detail="Erreur serveur")

@router.get("/user/favorites")
async def get_user_favorite_recipes(
    current_user: UserInDB = Depends(get_current_user)
):
    """Récupère les recettes favorites de l'utilisateur connecté"""
    try:
        liked_recipe_ids = current_user.preferences.liked_recipes
        
        if not liked_recipe_ids:
            return []
        
        # Récupérer les recettes depuis MongoDB
        favorite_recipes = []
        for recipe_id in liked_recipe_ids:
            try:
                recipe = await get_recipe(recipe_id)
                favorite_recipes.append(recipe)
            except HTTPException:
                # Recette non trouvée, continuer avec les autres
                continue
        
        return favorite_recipes
        
    except Exception as e:
        print(f"❌ Erreur lors de la récupération des favoris: {e}")
        raise HTTPException(status_code=500, detail="Erreur serveur")

@router.get("/categories/")
async def get_categories():
    """Récupère toutes les catégories disponibles (VOTRE FORMAT)"""
    try:
        categories = db.recipes.distinct("category")
        return [cat for cat in categories if cat and str(cat).strip() and str(cat).lower() != "nan"]
    except Exception as e:
        print(f"❌ Erreur lors de la récupération des catégories: {e}")
        return []

@router.get("/areas/")
async def get_areas():
    """Récupère toutes les cuisines (areas) disponibles (VOTRE FORMAT)"""
    try:
        areas = db.recipes.distinct("area")
        return [area for area in areas if area and str(area).strip() and str(area).lower() != "nan"]
    except Exception as e:
        print(f"❌ Erreur lors de la récupération des cuisines: {e}")
        return []

@router.get("/tags/")
async def get_tags():
    """Récupère tous les tags disponibles (VOTRE FORMAT: tags est une liste)"""
    try:
        # Récupérer tous les tags et les aplatir
        tags_docs = db.recipes.find({}, {"tags": 1})
        all_tags = set()
        
        for doc in tags_docs:
            tags_list = doc.get("tags", [])
            if tags_list and isinstance(tags_list, list):
                for tag in tags_list:
                    if tag and str(tag).strip():
                        all_tags.add(str(tag).strip())
        
        return list(all_tags)
    except Exception as e:
        print(f"❌ Erreur lors de la récupération des tags: {e}")
        return []

@router.get("/ingredients/")
async def get_ingredients():
    """Récupère tous les ingrédients disponibles (VOTRE FORMAT)"""
    try:
        # Récupérer tous les ingrédients et les aplatir
        ingredients_docs = db.recipes.find({}, {"ingredients": 1})
        all_ingredients = set()
        
        for doc in ingredients_docs:
            ingredients_list = doc.get("ingredients", [])
            if ingredients_list and isinstance(ingredients_list, list):
                for ingredient in ingredients_list:
                    if ingredient and str(ingredient).strip():
                        all_ingredients.add(str(ingredient).strip())
        
        return sorted(list(all_ingredients))
    except Exception as e:
        print(f"❌ Erreur lors de la récupération des ingrédients: {e}")
        return []