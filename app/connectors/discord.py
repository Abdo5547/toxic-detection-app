import re
import httpx
from app.connectors.base import PlatformConnector, ContentDTO, ConnectorError
from app.core.config import settings, logger

class DiscordConnector(PlatformConnector):
    def __init__(self):
        self.timeout = 10.0
        self.api_base = "https://discord.com/api/v10"

    @property
    def platform_name(self) -> str:
        return "discord"

    def matches(self, url: str) -> bool:
        # Correspond à : https://discord.com/channels/guild_id/channel_id/message_id
        return bool(re.search(r"discord\.com/channels/(\d+|@me)/(\d+)/(\d+)", url))

    async def fetch(self, url: str, **kwargs) -> ContentDTO:
        limit = kwargs.get("limit", 20)
        user_token = kwargs.get("auth_token")
        
        # 1. Déterminer quel token utiliser (celui de l'utilisateur en priorité)
        token = user_token or settings.DISCORD_BOT_TOKEN
        
        if not token:
            raise ConnectorError("Un token d'authentification (auth_token) est requis pour lire les messages Discord.")

        match = re.search(r"discord\.com/channels/(\d+|@me)/(\d+)/(\d+)", url)
        if not match:
            raise ConnectorError("URL Discord invalide.")

        guild_id, channel_id, message_id = match.groups()
        
        # 2. Formater le token
        if not token.startswith("Bot "):
            token = f"Bot {token}"
            
        headers = {"Authorization": token}

        async with httpx.AsyncClient(timeout=self.timeout, headers=headers) as client:
            # 1. Récupération du message cible (Content)
            msg_url = f"{self.api_base}/channels/{channel_id}/messages/{message_id}"
            resp = await client.get(msg_url)
            
            if resp.status_code in (401, 403):
                raise ConnectorError("Discord: Accès refusé. Le bot n'a pas accès à ce salon ou le token est invalide.", resp.status_code)
            if resp.status_code == 404:
                raise ConnectorError("Discord: Message ou salon introuvable.", 404)
            resp.raise_for_status()

            msg_data = resp.json()
            content = msg_data.get("content", "")

            # 2. Récupération des messages suivants (Considérés comme "commentaires" / contexte)
            comments = []
            if limit > 0:
                # On récupère les messages postés APRES notre message cible
                history_url = f"{self.api_base}/channels/{channel_id}/messages"
                history_resp = await client.get(history_url, params={"after": message_id, "limit": limit})
                
                if history_resp.status_code == 200:
                    history_data = history_resp.json()
                    # L'API Discord renvoie les messages du plus récent au plus ancien par défaut, 
                    # mais avec "after" ils sont dans l'ordre chronologique.
                    for c_msg in history_data:
                        if c_msg.get("content"):
                            comments.append(c_msg["content"])

        return ContentDTO(
            platform=self.platform_name,
            url=url,
            content=content,
            comments=comments
        )