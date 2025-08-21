"""Repository-related API routes"""

import asyncio
import uuid
from datetime import datetime
from typing import Dict, Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from models import RepoRequest, ChangelogRequest, TaskResponse, TaskStatus
from services import RepoProcessor, ProgressTracker, ChangelogGenerator
from services.progress_tracker import active_tasks

router = APIRouter(prefix="/repos", tags=["repositories"])

# Global processor instances (will be injected by main.py)
processor: RepoProcessor = None
changelog_generator: ChangelogGenerator = None


def set_dependencies(repo_processor: RepoProcessor, changelog_gen: ChangelogGenerator):
    """Set processor dependencies (called from main.py)"""
    global processor, changelog_generator
    processor = repo_processor
    changelog_generator = changelog_gen


@router.post("/analyze", response_model=TaskResponse)
async def analyze_repository(request: RepoRequest):
    """Start async repository analysis"""
    
    task_id = str(uuid.uuid4())
    
    # Initialize task tracking
    active_tasks[task_id] = {
        "task_id": task_id,
        "repo_url": str(request.repo_url),
        "status": "processing",
        "started_at": datetime.now(),
        "current_step": "Starting...",
        "progress": 0,
        "force_update": request.force_update
    }
    
    # Start processing in background
    asyncio.create_task(
        _run_repo_processing(task_id, str(request.repo_url), request.force_update)
    )
    
    return TaskResponse(
        task_id=task_id,
        status="processing",
        message="Repository analysis started",
        progress_url=f"/repos/status/{task_id}"
    )


async def _run_repo_processing(task_id: str, repo_url: str, force_update: bool):
    """Run repo processing task and update status"""
    try:
        result = await processor.process_repo_async(task_id, repo_url, force_update)
        
        # Mark as completed
        active_tasks[task_id].update({
            "status": "completed",
            "progress": 100,
            "current_step": "Completed",
            "result": result,
            "completed_at": datetime.now()
        })
        
    except Exception as e:
        # Mark as failed
        active_tasks[task_id].update({
            "status": "failed",
            "current_step": f"Failed: {str(e)}",
            "error": str(e),
            "completed_at": datetime.now()
        })


@router.get("/status/{task_id}", response_model=TaskStatus)
async def get_task_status(task_id: str):
    """Get current status of a processing task"""
    
    if task_id not in active_tasks:
        raise HTTPException(status_code=404, detail="Task not found")
    
    task_info = active_tasks[task_id]
    
    return TaskStatus(
        task_id=task_id,
        status=task_info["status"],
        progress=task_info.get("progress", 0) / 100.0,  # Convert to 0-1 range
        message=task_info.get("current_step", "Unknown"),
        result=task_info.get("result"),
        error=task_info.get("error")
    )


@router.get("/status/{task_id}/stream")
async def stream_task_progress(task_id: str):
    """Stream real-time progress updates for a task"""
    
    if task_id not in active_tasks:
        raise HTTPException(status_code=404, detail="Task not found")
    
    async def generate_progress_events():
        """Generate Server-Sent Events for progress"""
        
        while task_id in active_tasks:
            task_info = active_tasks[task_id]
            
            # Format as SSE
            event_data = {
                "task_id": task_id,
                "status": task_info["status"],
                "progress": task_info.get("progress", 0),
                "message": task_info.get("current_step", "Unknown"),
                "timestamp": datetime.now().isoformat()
            }
            
            yield f"data: {event_data}\n\n"
            
            # Stop streaming if task is complete or failed
            if task_info["status"] in ["completed", "failed"]:
                break
                
            # Wait before next update
            await asyncio.sleep(1)
    
    return StreamingResponse(
        generate_progress_events(),
        media_type="text/plain",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"}
    )


@router.get("/list")
async def list_processed_repos():
    """List all repositories that have been processed"""
    from utils.vector_store_utils import get_processed_repos
    
    try:
        return await get_processed_repos()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error listing repositories: {str(e)}")


@router.delete("/{repo_id:path}")
async def delete_repository(repo_id: str):
    """Delete all chunks for a repository using batch deletion"""
    from utils.vector_store_utils import delete_repo_chunks
    
    try:
        return await delete_repo_chunks(repo_id)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error deleting repository: {str(e)}")


@router.post("/changelog")
async def generate_changelog(request: ChangelogRequest):
    """Generate an intelligent changelog for a repository using RAG (default) or diff-only analysis"""
    try:
        return await changelog_generator.generate_changelog(request)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error generating changelog: {str(e)}")
