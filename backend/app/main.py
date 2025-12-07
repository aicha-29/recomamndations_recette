# backend/app/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
from .routes import users, recipes
from .db import db_instance

origins = [
    "http://localhost:3000",  # ton frontend
    # tu peux ajouter d'autres domaines si nécessaire
]

app = FastAPI(
    title="Recipe Recommendation API",
    description="API de recommandation de recettes personnalisées",
    version="1.0.0"
)



app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,        # autoriser ces domaines
    allow_credentials=True,
    allow_methods=["*"],          # GET, POST, PUT, DELETE ...
    allow_headers=["*"],          # headers comme Authorization
)

# Inclure les routes
app.include_router(users.router)
app.include_router(recipes.router)

@app.on_event("startup")
async def startup_event():
    print("🚀 Application Recipe Recommendation démarrée")

@app.on_event("shutdown")
async def shutdown_event():
    db_instance.disconnect()
    print("👋 Application arrêtée")

@app.get("/")
async def root():
    return {
        "message": "Recipe Recommendation API",
        "version": "1.0.0",
        "endpoints": {
            "users": "/users/",
            "recipes": "/recipes/",
            "docs": "/docs",
            "redoc": "/redoc"
        }
    }

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)