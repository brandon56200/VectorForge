"""Response models for API endpoints"""

from typing import Dict, Any, Optional
from pydantic import BaseModel


class TaskResponse(BaseModel):
    task_id: str
    status: str
    message: str
    progress_url: str


class TaskStatus(BaseModel):
    task_id: str
    status: str  # "pending", "processing", "completed", "failed"
    progress: float  # 0.0 to 1.0
    message: str
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
