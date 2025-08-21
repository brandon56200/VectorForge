"""Health check API routes"""

from datetime import datetime
from fastapi import APIRouter

from services.progress_tracker import active_tasks

router = APIRouter(tags=["health"])

# Global embedder reference (will be injected by main.py)
embedder = None


def set_embedder(embedder_instance):
    """Set embedder dependency (called from main.py)"""
    global embedder
    embedder = embedder_instance


@router.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "embedder_available": embedder is not None,
        "active_tasks": len(active_tasks)
    }
