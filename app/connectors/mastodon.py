import re
import httpx
from bs4 import BeautifulSoup
from app.connectors.base import PlatformConnector, ContentDTO, ConnectorError
from app.core.config import logger

class MastodonConnector(PlatformConnector):
    def __init__(self):
        self.timeout = 10.0

    @property
    def platform_name(self) -> str:
        return "mastodon"

    def matches(self, url: str) -> bool:
        # Accepte les URLs type: https://mastodon.social/@utilisateur/123456789
        return bool(re.search(r"https?://([^/]+)/@([^/]+)/(\d+)", url))

    def _clean_html(self, html_content: str) -> str:
        """Supprime les balises HTML et convertit les <br> en sauts de ligne."""
        if not html_content:
            return ""
        soup = BeautifulSoup(html_content, "html.parser")
        return soup.get_text(separator="\n").strip()

    async def fetch(self, url: str, **kwargs) -> ContentDTO:
        limit = kwargs.get("limit", 20)
        
        # Extraction du domaine et de l'ID du post
        match = re.search(r"https?://([^/]+)/@([^/]+)/(\d+)", url)
        if not match:
            raise ConnectorError("URL Mastodon invalide.")

        domain, _, post_id = match.groups()
        api_base = f"https://{domain}/api/v1/statuses/{post_id}"

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            # 1. Récupération du contenu principal
            resp = await client.get(api_base)
            if resp.status_code == 404:
                raise ConnectorError(f"Post Mastodon introuvable sur l'instance {domain} (ou compte privé).", 404)
            resp.raise_for_status()

            data = resp.json()
            content = self._clean_html(data.get("content", ""))

            # 2. Récupération des commentaires (appelé "context" sur Mastodon)
            comments = []
            if limit > 0:
                context_resp = await client.get(f"{api_base}/context")
                if context_resp.status_code == 200:
                    context_data = context_resp.json()
                    # Les réponses directes au post s'appellent "descendants"
                    descendants = context_data.get("descendants", [])
                    for item in descendants[:limit]:
                        comments.append(self._clean_html(item.get("content", "")))

        return ContentDTO(
            platform=self.platform_name,
            url=url,
            content=content,
            comments=comments
        )