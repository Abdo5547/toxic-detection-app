import re
import httpx
from app.connectors.base import PlatformConnector, ContentDTO, ConnectorError
from app.core.config import settings, logger

class GitHubConnector(PlatformConnector):
    def __init__(self):
        self.timeout = 10.0
        self.api_base = "https://api.github.com"

    @property
    def platform_name(self) -> str:
        return "github"

    def matches(self, url: str) -> bool:
        # Correspond à : https://github.com/owner/repo/issues/123 ou /pull/123
        return bool(re.search(r"github\.com/([^/]+)/([^/]+)/(issues|pull)/(\d+)", url))

    async def fetch(self, url: str, **kwargs) -> ContentDTO:
        limit = kwargs.get("limit", 20)
        
        match = re.search(r"github\.com/([^/]+)/([^/]+)/(issues|pull)/(\d+)", url)
        if not match:
            raise ConnectorError("URL GitHub invalide.")

        owner, repo, _, issue_id = match.groups()
        
        headers = {"Accept": "application/vnd.github.v3+json"}
        if settings.GITHUB_TOKEN:
            headers["Authorization"] = f"Bearer {settings.GITHUB_TOKEN}"

        async with httpx.AsyncClient(timeout=self.timeout, headers=headers) as client:
            # 1. Récupération de l'Issue/PR principale
            issue_url = f"{self.api_base}/repos/{owner}/{repo}/issues/{issue_id}"
            resp = await client.get(issue_url)
            
            if resp.status_code == 404:
                raise ConnectorError("Issue ou PR introuvable (ou dépôt privé).", 404)
            if resp.status_code == 403:
                raise ConnectorError("GitHub API: Limite de requêtes atteinte. Ajoutez un GITHUB_TOKEN.", 403)
            resp.raise_for_status()

            issue_data = resp.json()
            content = issue_data.get("body", "") or "[Aucune description]"

            # 2. Récupération des commentaires
            comments = []
            if limit > 0:
                comments_url = f"{self.api_base}/repos/{owner}/{repo}/issues/{issue_id}/comments"
                # GitHub permet la pagination, on utilise per_page
                comments_resp = await client.get(comments_url, params={"per_page": limit})
                if comments_resp.status_code == 200:
                    comments_data = comments_resp.json()
                    for comment in comments_data:
                        if comment.get("body"):
                            comments.append(comment["body"])

        return ContentDTO(
            platform=self.platform_name,
            url=url,
            content=content,
            comments=comments
        )