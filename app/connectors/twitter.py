import re
import httpx
from app.connectors.base import PlatformConnector, ContentDTO, ConnectorError
from app.core.config import settings

class TwitterConnector(PlatformConnector):
    def __init__(self):
        self.timeout = 160.0
        # On utilise la version "Lite / Unlimited" qui autorise les URLs directes et les threads
        self.apify_actor = "apidojo~twitter-scraper-lite" 

    @property
    def platform_name(self) -> str:
        return "x_twitter"

    def matches(self, url: str) -> bool:
        return bool(re.search(r"(?:twitter\.com|x\.com)/[^/]+/status/(\d+)", url))

    async def fetch(self, url: str, **kwargs) -> ContentDTO:
        limit = kwargs.get("limit", 20)
        
        if not settings.APIFY_TOKEN:
            raise ConnectorError("Un APIFY_TOKEN est requis pour scraper X.")

        run_url = f"https://api.apify.com/v2/acts/{self.apify_actor}/run-sync-get-dataset-items"
        clean_url = url.split("?")[0]

        payload = {
            "startUrls": [{"url": clean_url}],
            "maxItems": limit + 1
        }

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(
                run_url, 
                params={"token": settings.APIFY_TOKEN},
                json=payload
            )
            
            if resp.status_code not in (200, 201):
                raise ConnectorError(f"Erreur Apify X/Twitter (Code {resp.status_code}).")

            dataset = resp.json()
            
            if not dataset or not isinstance(dataset, list):
                raise ConnectorError("Tweet introuvable, privé ou supprimé.")

            # --- NOUVELLE EXTRACTION AGRESSIVE ---
            texts = []
            for item in dataset:
                text = None
                
                # 1. Vérification classique
                text = item.get("full_text") or item.get("text")
                
                # 2. Vérification si le texte est niché dans un objet "tweet"
                if not text and "tweet" in item and isinstance(item["tweet"], dict):
                    text = item["tweet"].get("full_text") or item["tweet"].get("text")
                    
                # 3. Vérification pour les longs tweets (nouvelle fonctionnalité X)
                if not text and "note_tweet" in item and isinstance(item["note_tweet"], dict):
                    text = item["note_tweet"].get("note_tweet_results", {}).get("result", {}).get("text")
                
                # 4. Si on a trouvé quelque chose, on l'ajoute
                if text and isinstance(text, str):
                    texts.append(text.strip())

            if not texts:
                # Si vraiment on ne trouve rien, on affiche le premier item dans les logs 
                # pour comprendre la structure du JSON renvoyé par Apify
                from app.core.config import logger
                logger.error(f"Structure JSON inattendue d'Apify : {dataset[0]}")
                raise ConnectorError("Le tweet a été scrapé, mais le texte est introuvable dans le JSON. Vérifiez vos logs.")

            content = texts[0]
            comments = texts[1:]

        return ContentDTO(
            platform=self.platform_name,
            url=url,
            content=content,
            comments=comments
        )
    