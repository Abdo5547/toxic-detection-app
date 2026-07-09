from asgiref.sync import async_to_sync
from app.core.celery_app import celery_app
from app.connectors.router import fetch_content_from_url
from app.services.classifier import SMDTClassifier
from app.core.config import logger


@celery_app.task(name="fetch_content_task", bind=True)
def fetch_content_task(self, url: str, limit: int = 20, include_replies: bool = True, auth_token: str = None):
    """
    Tâche asynchrone qui fait 2 choses :
    1. Scraping des données via les connecteurs (Apify etc.)
    2. Analyse IA de chaque texte récupéré via le modèle SMDT
    """
    logger.info(f"Début de la tâche Celery pour l'URL : {url}")
    
    try:
        # ---------------------------------------------------------
        # ÉTAPE 1 : EXTRACTION DES DONNÉES BRUTES
        # ---------------------------------------------------------
        logger.info("Étape 1 : Extraction des données en cours...")
        result_dto = async_to_sync(fetch_content_from_url)(
            url=url, 
            limit=limit, 
            include_replies=include_replies, 
            auth_token=auth_token
        )
        
        # Si le scraping a échoué (ex: vidéo introuvable), on s'arrête ici
        if result_dto.error:
            return result_dto.model_dump()

        # ---------------------------------------------------------
        # ÉTAPE 2 : ANALYSE INTELLIGENTE (MODELE SMDT)
        # ---------------------------------------------------------
        logger.info("Étape 2 : Initialisation du modèle IA...")
        # L'instance se charge une seule fois grâce au Singleton
        classifier = SMDTClassifier() 
        
        # A. Analyse de la description de la vidéo / du post principal
        logger.info("Analyse du post principal...")
        post_analysis = classifier.analyze_text(result_dto.content)
        
        # B. Analyse de chaque commentaire
        logger.info(f"Analyse de {len(result_dto.comments)} commentaires...")
        analyzed_comments = []
        for comment in result_dto.comments:
            # On ignore les commentaires vides
            if comment and comment.strip(): 
                comment_analysis = classifier.analyze_text(comment)
                analyzed_comments.append({
                    "text": comment,
                    "analysis": comment_analysis
                })

        # ---------------------------------------------------------
        # ÉTAPE 3 : CONSTRUCTION DU JSON FINAL
        # ---------------------------------------------------------
        final_result = {
            "platform": result_dto.platform,
            "url": result_dto.url,
            "post": {
                "text": result_dto.content,
                "analysis": post_analysis
            },
            "comments": analyzed_comments,
            "error": None
        }

        logger.info("Tâche terminée avec succès ! ✅")
        return final_result
        
    except Exception as e:
        logger.exception("Erreur fatale dans le worker Celery.")
        return {
            "platform": "unknown",
            "url": url,
            "post": None,
            "comments": [],
            "error": f"Erreur du worker : {str(e)}"
        }