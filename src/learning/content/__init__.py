"""Self-contained curriculum & learning content system."""

from .loader import ContentLoader
from .model import ContentIndex, ContentItem, Curriculum, ExternalMaterial, LearningTask, Module
from .stats import ContentStats
from .validator import ContentValidationError, ContentValidator

__all__ = [
    "ContentLoader",
    "ContentIndex",
    "ContentItem",
    "Curriculum",
    "ExternalMaterial",
    "LearningTask",
    "Module",
    "ContentValidationError",
    "ContentValidator",
    "ContentStats",
]
