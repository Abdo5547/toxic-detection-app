from app.api.routes import ai
from fastapi import FastAPI
from app.api.routes.connectors import router as connectors_router
from app.api.routes import connectors, ai  # <-- Ajoutez 'ai' ici

app = FastAPI(
    title="Data Connectors API",
    description="API permettant d'extraire le texte brut de diverses plateformes sociales.",
    version="1.0.0"
)

# Inclusion des routes
app.include_router(connectors_router, prefix="/connectors", tags=["Connectors"])
app.include_router(ai.router, prefix="/ai", tags=["Intelligence Artificielle"])

@app.get("/health")
def health_check():
    """Vérification de l'état de santé du service."""
    return {"status": "ok"}