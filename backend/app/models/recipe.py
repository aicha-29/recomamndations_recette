# backend/app/models/recipe.py
from pydantic import BaseModel
from typing import Optional, List, Dict

class RecipeBase(BaseModel):
    id: str
    name: str
    category: str
    area: str
    tags: Optional[List[str]] = []
    ingredients: List[str]
    instructions: str
    thumbnail: Optional[str] = None
    youtube: str = "" 

class RecipeRecommendation(BaseModel):
    recipe: RecipeBase
    score: float
    reason: str

class SimilarRecipesRequest(BaseModel):
    recipe_ids: List[str]
    limit: int = 10