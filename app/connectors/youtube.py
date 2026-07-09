import re
import httpx
from app.connectors.base import PlatformConnector, ContentDTO, ConnectorError
from app.core.config import settings, logger

class YouTubeConnector(PlatformConnector):
    def __init__(self):
        self.timeout = 10.0 # Timeout spécifique à YouTube
        self.api_url_videos = "https://www.googleapis.com/youtube/v3/videos"
        self.api_url_comments = "https://www.googleapis.com/youtube/v3/commentThreads"

    @property
    def platform_name(self) -> str:
        return "youtube"

    def matches(self, url: str) -> bool:
        return bool(re.search(r"(?:youtube\.com/watch\?v=|youtu\.be/)([\w-]+)", url))

    async def fetch(self, url: str, **kwargs) -> ContentDTO:
        limit = kwargs.get("limit", 20)
        if not settings.YOUTUBE_API_KEY:
            raise ConnectorError("Clé API YouTube manquante dans la configuration.")

        # Extraction de l'ID vidéo
        match = re.search(r"(?:youtube\.com/watch\?v=|youtu\.be/)([\w-]+)", url)
        if not match:
            raise ConnectorError("URL YouTube invalide.")
        video_id = match.group(1)

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            # 1. Récupération de la description
            video_params = {
                "part": "snippet",
                "id": video_id,
                "key": settings.YOUTUBE_API_KEY
            }
            video_resp = await client.get(self.api_url_videos, params=video_params)
            
            if video_resp.status_code == 429:
                raise ConnectorError("YouTube API: Quota dépassé (429).", 429)
            video_resp.raise_for_status()
            
            video_data = video_resp.json()
            if not video_data.get("items"):
                raise ConnectorError("Vidéo introuvable.")
                
            content = video_data["items"][0]["snippet"].get("description", "")

            # 2. Récupération des commentaires (si demandés)
            comments = []
            if limit > 0:
                comments_params = {
                    "part": "snippet",
                    "videoId": video_id,
                    "key": settings.YOUTUBE_API_KEY,
                    "maxResults": min(limit, 100), # L'API YouTube limite à 100 max par appel
                    "textFormat": "plainText"
                }
                comments_resp = await client.get(self.api_url_comments, params=comments_params)
                
                # S'il y a une erreur 403 (commentaires désactivés par ex), on ne crash pas le post
                if comments_resp.status_code == 200:
                    comments_data = comments_resp.json()
                    for item in comments_data.get("items", []):
                        top_comment = item["snippet"]["topLevelComment"]["snippet"]["textDisplay"]
                        comments.append(top_comment)
                else:
                    logger.warning(f"Impossible de récupérer les commentaires YouTube ({comments_resp.status_code}).")

        return ContentDTO(
            platform=self.platform_name,
            url=url,
            content=content,
            comments=comments
        )