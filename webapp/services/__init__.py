# Services module for Jarvis Web Application
from .face_auth import FaceAuthService
from .wake_word_service import WebWakeWordService

__all__ = ['FaceAuthService', 'WebWakeWordService']
