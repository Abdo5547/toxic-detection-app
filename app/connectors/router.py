from typing import List
from app.core.config import logger
from app.connectors.base import ContentDTO, PlatformConnector, ConnectorError
from app.connectors.reddit import RedditConnector
from app.connectors.youtube import YouTubeConnector
from app.connectors.mastodon import MastodonConnector
from app.connectors.twitch import TwitchConnector
from app.connectors.telegram import TelegramConnector
from app.connectors.discord import DiscordConnector
from app.connectors.github import GitHubConnector
from app.connectors.instagram import InstagramConnector
from app.connectors.tiktok import TikTokConnector
from app.connectors.twitter import TwitterConnector

# Enregistrement manuel des connecteurs
CONNECTORS: List[PlatformConnector] = [
    RedditConnector(),
    YouTubeConnector(),
    MastodonConnector(),
    TwitchConnector(),
    TelegramConnector(),
    GitHubConnector(),    
    DiscordConnector() ,
    InstagramConnector(), 
    TikTokConnector()  ,
    TwitterConnector()    ,
    ]

async def fetch_content_from_url(url: str, **kwargs) -> ContentDTO:
    """
    Itère sur la liste des connecteurs. Si l'URL correspond, appelle fetch().
    """
    for connector in CONNECTORS:
        if connector.matches(url):
            logger.info(f"Routage de l'URL vers le connecteur : {connector.platform_name}")
            try:
                return await connector.fetch(url, **kwargs)
            except ConnectorError as e:
                logger.error(f"Erreur du connecteur {connector.platform_name} : {e.message}")
                return ContentDTO(
                    platform=connector.platform_name,
                    url=url,
                    error=e.message
                )
            except Exception as e:
                logger.exception(f"Erreur inattendue pour {url}")
                return ContentDTO(
                    platform=connector.platform_name,
                    url=url,
                    error=f"Erreur interne : {str(e)}"
                )
    
    # Si aucun connecteur ne correspond
    logger.warning(f"Plateforme non supportée pour l'URL : {url}")
    return ContentDTO(
        platform="unknown",
        url=url,
        error="Plateforme non supportée ou format d'URL invalide."
    )