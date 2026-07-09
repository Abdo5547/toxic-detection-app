import re
import httpx
from bs4 import BeautifulSoup
from app.connectors.base import PlatformConnector, ContentDTO, ConnectorError
from app.core.config import logger

class TelegramConnector(PlatformConnector):
    def __init__(self):
        self.timeout = 10.0
        # On simule un navigateur classique pour éviter d'être bloqué
        self.user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36"

    @property
    def platform_name(self) -> str:
        return "telegram"

    def matches(self, url: str) -> bool:
        # Accepte les URLs type: https://t.me/nom_du_canal/123
        return bool(re.search(r"t\.me/([^/]+)/(\d+)", url))

    async def fetch(self, url: str, **kwargs) -> ContentDTO:
        # Extraction du canal et de l'ID du message
        match = re.search(r"t\.me/([^/]+)/(\d+)", url)
        if not match:
            raise ConnectorError("URL Telegram invalide.")

        channel, post_id = match.groups()
        
        # On force l'URL en mode "embed" pour scrapper facilement le HTML
        embed_url = f"https://t.me/{channel}/{post_id}?embed=1"

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            headers = {"User-Agent": self.user_agent}
            resp = await client.get(embed_url, headers=headers)
            resp.raise_for_status()

            # Analyse du HTML avec BeautifulSoup
            soup = BeautifulSoup(resp.text, "html.parser")
            
            # Vérifier si la page indique une erreur (ex: post supprimé ou canal privé)
            error_elem = soup.find("div", class_="tgme_widget_message_error")
            if error_elem:
                raise ConnectorError(f"Erreur Telegram: {error_elem.text.strip()}")

            # Extraction du texte du message
            text_elem = soup.find("div", class_="tgme_widget_message_text")
            content = text_elem.get_text(separator="\n").strip() if text_elem else ""

            # S'il n'y a pas de texte (juste une image/vidéo)
            if not content:
                content = "[Média sans texte]"

        # Note : La version publique web de Telegram ne permet pas d'afficher 
        # facilement les commentaires sans l'API MTProto. On renvoie donc une liste vide.
        return ContentDTO(
            platform=self.platform_name,
            url=url,
            content=content,
            comments=[]
        )