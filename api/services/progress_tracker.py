"""Progress tracking for async tasks"""

from datetime import datetime
from typing import Dict, Any


# In-memory task tracking (MVP approach)
active_tasks: Dict[str, Dict[str, Any]] = {}


class ProgressTracker:
    """Track progress for async tasks"""
    
    def __init__(self, task_id: str):
        self.task_id = task_id
        self.started_at = datetime.now()
        self.current_step = "Starting..."
        self.progress = 0
        self.details = {}
    
    def update(self, step: str, progress: int, **details):
        """Update progress and store in active_tasks"""
        self.current_step = step
        self.progress = min(progress, 100)
        self.details.update(details)
        
        # Update global task tracking
        if self.task_id in active_tasks:
            active_tasks[self.task_id].update({
                "current_step": step,
                "progress": progress,
                "details": details,
                "updated_at": datetime.now()
            })
    
    def get_elapsed_time(self) -> int:
        return int((datetime.now() - self.started_at).total_seconds())
