import re
import httpx
from typing import Optional
from app.connectors.base import PlatformConnector, ContentDTO, ConnectorError
from app.core.config import settings, logger

class RedditConnector(PlatformConnector):
    def __init__(self):
        self.timeout = 15.0 # Timeout spécifique à Reddit
        self.token: Optional[str] = None
        self.user_agent = "DataFetcher/1.0 (Contact: votre_email@domaine.com)"

    @property
    def platform_name(self) -> str:
        return "reddit"

    def matches(self, url: str) -> bool:
        # Correspondance pour reddit.com/r/subreddit/comments/id/...
        return bool(re.search(r"reddit\.com/r/[^/]+/comments/([^/]+)", url))

    async def _get_access_token(self) -> str:
        """Récupère un token d'accès via le flux Client Credentials."""
        if not settings.REDDIT_CLIENT_ID or not settings.REDDIT_CLIENT_SECRET:
            raise ConnectorError("Clés API Reddit manquantes dans la configuration.")
            
        auth_url = "https://www.reddit.com/api/v1/access_token"
        data = {"grant_type": "client_credentials"}
        headers = {"User-Agent": self.user_agent}

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                auth_url,
                auth=(settings.REDDIT_CLIENT_ID, settings.REDDIT_CLIENT_SECRET),
                data=data,
                headers=headers
            )
            
            if response.status_code == 429:
                raise ConnectorError("Reddit API: Too Many Requests (429).", 429)
            response.raise_for_status()
            
            self.token = response.json().get("access_token")
            return self.token

    def _extract_comments(self, comments_data: list, limit: int = 50) -> list:
        """Aplatit récursivement l'arbre de commentaires (simplifié)."""
        comments = []
        for item in comments_data:
            if len(comments) >= limit:
                break
            if item.get("kind") == "t1": # t1 = Commentaire
                data = item.get("data", {})
                if "body" in data:
                    comments.append(data["body"])
                # Extraction des réponses (replies) si nécessaire
                replies = data.get("replies")
                if isinstance(replies, dict) and "data" in replies:
                    children = replies["data"].get("children", [])
                    comments.extend(self._extract_comments(children, limit - len(comments)))
        return comments

    async def fetch(self, url: str, **kwargs) -> ContentDTO:
        limit = kwargs.get("limit", 20)
        
        # Extraction de l'ID du post depuis l'URL
        match = re.search(r"reddit\.com/r/([^/]+)/comments/([^/]+)", url)
        if not match:
            raise ConnectorError("URL Reddit invalide.")
        
        subreddit, post_id = match.groups()
        api_url = f"https://oauth.reddit.com/r/{subreddit}/comments/{post_id}"

        token = self.token or await self._get_access_token()
        headers = {
            "Authorization": f"bearer {token}",
            "User-Agent": self.user_agent
        }

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.get(f"{api_url}?limit={limit}", headers=headers)
            
            # Gestion basique du token expiré ou quota
            if response.status_code == 401:
                token = await self._get_access_token()
                headers["Authorization"] = f"bearer {token}"
                response = await client.get(f"{api_url}?limit={limit}", headers=headers)
            elif response.status_code == 429:
                raise ConnectorError("Reddit API: Too Many Requests (429).", 429)
                
            response.raise_for_status()
            data = response.json()

            if not isinstance(data, list) or len(data) < 2:
                raise ConnectorError("Format de réponse Reddit inattendu.")

            # Extraction
            post_data = data[0]["data"]["children"][0]["data"]
            content = post_data.get("selftext", "") or post_data.get("title", "")
            
            comments_data = data[1]["data"]["children"]
            comments = self._extract_comments(comments_data, limit)

            return ContentDTO(
                platform=self.platform_name,
                url=url,
                content=content,
                comments=comments
            )