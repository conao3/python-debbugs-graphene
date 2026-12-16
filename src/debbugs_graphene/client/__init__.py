"""Client for reading bug status and logs from a Debbugs SOAP endpoint."""

from .client import DebbugsClient
from .soap import DebbugsError, DebbugsFault

__all__ = ["DebbugsClient", "DebbugsError", "DebbugsFault"]
