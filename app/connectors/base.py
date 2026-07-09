from abc import ABC, abstractmethod
from typing import List, Optional
from pydantic import BaseModel

class ContentDTO(BaseModel):
    platform: str
    url: str
    content: str = ""
    comments: List[str] = []
    error: Optional[str] = None

class ConnectorError(Exception):
    """Exception levée en cas d'erreur spécifique à un connecteur."""
    def __init__(self, message: str, status_code: Optional[int] = None):
        self.message = message
        self.status_code = status_code
        super().__init__(self.message)

class PlatformConnector(ABC):
    @property
    @abstractmethod
    def platform_name(self) -> str:
        """Nom de la plateforme (ex: 'reddit', 'youtube')."""
        pass

    @abstractmethod
    def matches(self, url: str) -> bool:
        """Détermine si l'URL appartient à cette plateforme via regex."""
        pass

    @abstractmethod
    async def fetch(self, url: str, **kwargs) -> ContentDTO:
        """Récupère le contenu et les commentaires."""
        pass