import re
import httpx
import asyncio
from app.connectors.base import PlatformConnector, ContentDTO, ConnectorError
from app.core.config import settings

class TikTokConnector(PlatformConnector):
    def __init__(self):
        self.timeout = 60.0

    @property
    def platform_name(self) -> str:
        return "tiktok"

    def matches(self, url: str) -> bool:
        return bool(re.search(r"tiktok\.com/.*/video/(\d+)|vm\.tiktok\.com/([^/?]+)", url))

    async def _fetch_video_content(self, client: httpx.AsyncClient, url: str) -> str:
        """Tâche 1 : Récupère uniquement la description de la vidéo"""
        run_url = "https://api.apify.com/v2/acts/clockworks~tiktok-scraper/run-sync-get-dataset-items"
        payload = {"postURLs": [url], "resultsPerPage": 1}
        
        resp = await client.post(run_url, params={"token": settings.APIFY_TOKEN}, json=payload)
        if resp.status_code not in (200, 201):
            return "[Erreur de récupération de la vidéo]"
            
        dataset = resp.json()
        return dataset[0].get("text", "") if dataset else ""

    async def _fetch_comments(self, client: httpx.AsyncClient, url: str, limit: int) -> list:
        """Tâche 2 : Récupère uniquement les commentaires"""
        run_url = "https://api.apify.com/v2/acts/apify~tiktok-comments-scraper/run-sync-get-dataset-items"
        payload = {"postURLs": [url], "commentsPerPost": limit}
        
        resp = await client.post(run_url, params={"token": settings.APIFY_TOKEN}, json=payload)
        if resp.status_code not in (200, 201):
            return []
            
        dataset = resp.json()
        comments = []
        for item in dataset:
            if "text" in item:
                comments.append(item["text"])
        return comments

    async def fetch(self, url: str, **kwargs) -> ContentDTO:
        limit = kwargs.get("limit", 20)
        
        if not settings.APIFY_TOKEN:
            raise ConnectorError("Un APIFY_TOKEN est requis pour scraper TikTok.")

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            # 🪄 LA MAGIE DE L'ASYNC : On lance les deux requêtes en parallèle !
            try:
                # On prépare les deux tâches
                task_video = self._fetch_video_content(client, url)
                task_comments = self._fetch_comments(client, url, limit)
                
                # asyncio.gather attend que les DEUX tâches soient terminées
                content, comments = await asyncio.gather(task_video, task_comments)
                
            except Exception as e:
                raise ConnectorError(f"Erreur lors de l'appel Apify TikTok : {str(e)}")

        return ContentDTO(
            platform=self.platform_name,
            url=url,
            content=content,
            comments=comments
        )