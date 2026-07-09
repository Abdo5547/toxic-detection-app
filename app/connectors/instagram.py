import re
import httpx
from app.connectors.base import PlatformConnector, ContentDTO, ConnectorError
from app.core.config import settings, logger

class InstagramConnector(PlatformConnector):
    def __init__(self):
        # Timeout très long car Apify lance un navigateur virtuel
        self.timeout = 60.0 
        # On utilise l'endpoint synchrone d'Apify pour l'Actor "apify/instagram-scraper"
        self.apify_actor = "apify~instagram-scraper"

    @property
    def platform_name(self) -> str:
        return "instagram"

    def matches(self, url: str) -> bool:
        # Correspond aux posts et reels Instagram
        return bool(re.search(r"instagram\.com/(?:p|reel)/([^/?]+)", url))

    async def fetch(self, url: str, **kwargs) -> ContentDTO:
        limit = kwargs.get("limit", 20)
        
        if not settings.APIFY_TOKEN:
            raise ConnectorError("Un APIFY_TOKEN est requis pour scraper Instagram.")

        # Construction de l'URL Apify pour lancer l'Actor et attendre les résultats (dataset)
        run_url = f"https://api.apify.com/v2/acts/{self.apify_actor}/run-sync-get-dataset-items"

        # Le payload dépend de la documentation de l'Actor Apify choisi
        payload = {
            "directUrls": [url],
            "resultsType": "details",
            "commentsLimit": limit
        }

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(
                run_url, 
                params={"token": settings.APIFY_TOKEN},
                json=payload
            )
            
            if resp.status_code != 201 and resp.status_code != 200:
                logger.error(f"Erreur Apify: {resp.text}")
                raise ConnectorError(f"Erreur lors de l'appel à Apify (Code {resp.status_code}).")

            # Apify renvoie une liste d'éléments (le dataset)
            dataset = resp.json()
            
            if not dataset or not isinstance(dataset, list):
                raise ConnectorError("Aucune donnée retournée par Apify (le post est peut-être privé ou supprimé).")

            # Extraction des données renvoyées par apify/instagram-scraper
            post_data = dataset[0]
            content = post_data.get("caption", "")
            
            comments = []
            if "latestComments" in post_data:
                for comment in post_data["latestComments"]:
                    comments.append(comment.get("text", ""))

        return ContentDTO(
            platform=self.platform_name,
            url=url,
            content=content,
            comments=comments
        )