"""Utility functions for vector store operations"""

from typing import Dict, Any, List
from fastapi import HTTPException


# Global vector store reference (will be injected by main.py)
vector_store = None


def set_vector_store(vector_store_instance):
    """Set vector store dependency (called from main.py)"""
    global vector_store
    vector_store = vector_store_instance


async def get_processed_repos() -> List[Dict[str, Any]]:
    """List all repositories that have been processed"""
    try:
        # Get all chunks and group by repo_id
        all_chunks = vector_store.collection.get(limit=None)  # Get all chunks
        
        # Group chunks by repo_id
        repo_stats = {}
        for i, chunk_id in enumerate(all_chunks["ids"]):
            metadata = all_chunks["metadatas"][i]
            repo_id = metadata.get("repo_id", "unknown")
            
            if repo_id not in repo_stats:
                repo_stats[repo_id] = {
                    "repo_id": repo_id,
                    "chunk_count": 0,
                    "files": set()
                }
            
            repo_stats[repo_id]["chunk_count"] += 1
            file_path = metadata.get("file_path", "")
            if file_path:
                repo_stats[repo_id]["files"].add(file_path)
        
        # Convert to list and add file counts
        repos = []
        for repo_id, stats in repo_stats.items():
            repos.append({
                "repo_id": repo_id,
                "chunk_count": stats["chunk_count"],
                "file_count": len(stats["files"]),
                "status": "processed"
            })
        
        return {"repositories": repos, "total": len(repos)}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error listing repositories: {str(e)}")


async def delete_repo_chunks(repo_id: str) -> Dict[str, Any]:
    """Delete all chunks for a repository using batch deletion"""
    try:
        total_deleted = 0
        
        # Keep deleting batches until no more chunks exist for this repo
        while True:
            # Get up to 100 chunks for this repo (ChromaDB Cloud limit)
            chunks = vector_store.collection.get(
                where={"repo_id": repo_id},
                limit=100
            )
            
            # If no chunks found, we're done
            if not chunks["ids"]:
                break
            
            # Delete this batch
            vector_store.collection.delete(ids=chunks["ids"])
            batch_size = len(chunks["ids"])
            total_deleted += batch_size
            
            print(f"🗑️ Deleted batch of {batch_size} chunks for {repo_id} (total: {total_deleted})")
            
            # Continue looping to get the next batch
            # Even if we got 100 chunks, there might be more
        
        if total_deleted == 0:
            raise HTTPException(status_code=404, detail="Repository not found")
        
        return {
            "message": f"Successfully deleted all chunks for repository {repo_id}",
            "deleted_chunks": total_deleted
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error deleting repository: {str(e)}")
