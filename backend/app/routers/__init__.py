# Expose all routers for easy importing
from . import (analysis, auth, chat, confluence, documents, export, jira,
               knowledge, knowledge_integrations, metrics, moderation, 
               settings, user_management)

__all__ = [
    "knowledge_integrations",
    "knowledge", 
    "analysis",
    "documents",
    "chat",
    "auth",
    "export",
    "metrics",
    "confluence",
    "jira",
    "settings",
    "moderation",
    "user_management"
]