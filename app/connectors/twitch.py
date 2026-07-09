import re
from app.connectors.base import PlatformConnector, ContentDTO

class TwitchConnector(PlatformConnector):
    @property
    def platform_name(self) -> str:
        return "twitch"

    def matches(self, url: str) -> bool:
        # Détecte les clips ou VODs
        return bool(re.search(r"twitch\.tv/(?:videos/(\d+)|[^/]+/clip/([^/]+))", url))

    async def fetch(self, url: str, **kwargs) -> ContentDTO:
        """
        TODO: Implémentation Twitch
        1. Obtenir un App Access Token (Client Credentials flux via https://id.twitch.tv/oauth2/token).
        2. Déterminer si l'URL est un clip ou une VOD.
        3. Appeler l'API Twitch (ex: GET https://api.twitch.tv/helix/clips?id={clip_id}).
        4. Twitch n'a pas d'API simple pour rejouer le chat (commentaires) d'une VOD publiquement sans
           librairies spécifiques non-officielles. Les 'comments' seront potentiellement vides.
        """
        return ContentDTO(
            platform=self.platform_name,
            url=url,
            content="[Twitch] Implémentation en attente.",
            comments=[]
        )