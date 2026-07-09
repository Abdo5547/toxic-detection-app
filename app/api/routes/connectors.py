from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, HttpUrl
from typing import Optional, Any
from celery.result import AsyncResult

from app.connectors.base import ContentDTO
from app.connectors.router import CONNECTORS
from app.worker.tasks import fetch_content_task
from app.core.celery_app import celery_app

router = APIRouter()

# --- MODÈLES ---

class FetchRequest(BaseModel):
    url: HttpUrl  # Validation basique du format (évite les SSRF basiques via de fausses URIs)
    limit: Optional[int] = 20
    include_replies: Optional[bool] = True
    auth_token: Optional[str] = None # <-- Nouveau champ

class TaskResponse(BaseModel):
    task_id: str
    status: str
    message: str

# --- ENDPOINTS ASYNCHRONES (PRODUCTION) ---

@router.post("/fetch-content", response_model=TaskResponse)
async def fetch_generic_content_async(request: FetchRequest):
    """
    Endpoint générique (Asynchrone via Celery).
    Envoie la demande de scraping à la file d'attente et retourne un Task ID immédiat.
    """
    # .delay() envoie la tâche à Redis/Celery au lieu de bloquer l'API
    task = fetch_content_task.delay(
        url=str(request.url),
        limit=request.limit,
        include_replies=request.include_replies,
        auth_token=request.auth_token
    )
    
    return TaskResponse(
        task_id=task.id,
        status="PROCESSING",
        message="La tâche est en cours de traitement en arrière-plan."
    )

@router.get("/tasks/{task_id}")
async def get_task_status(task_id: str):
    """
    Permet à l'utilisateur de vérifier l'état de la tâche Celery et de récupérer le DTO.
    """
    task_result = AsyncResult(task_id, app=celery_app)
    
    response = {
        "task_id": task_id,
        "status": task_result.status, # PENDING, STARTED, SUCCESS, FAILURE
        "result": None
    }
    
    if task_result.status == "SUCCESS":
        response["result"] = task_result.result
    elif task_result.status == "FAILURE":
        response["error"] = str(task_result.info)
        
    return response

# --- ENDPOINTS SYNCHRONES (DEBUG) ---

@router.get("/{platform}", response_model=ContentDTO)
async def fetch_platform_content(platform: str, url: str, limit: int = 20):
    """
    Endpoint de test individuel (Bloquant).
    Attention: Ne passe pas par Celery. Utile uniquement pour le debug rapide d'un connecteur.
    """
    # Chercher le connecteur manuellement
    connector = next((c for c in CONNECTORS if c.platform_name == platform.lower()), None)
    if not connector:
        raise HTTPException(status_code=404, detail=f"Plateforme '{platform}' non trouvée ou non supportée.")

    # Validation simplifiée (ne vérifie pas si l'URL est bien de la plateforme, on force l'appel)
    try:
        return await connector.fetch(url=url, limit=limit)
    except Exception as e:
        return ContentDTO(
            platform=platform,
            url=url,
            error=str(e)
        )