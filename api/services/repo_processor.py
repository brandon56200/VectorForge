"""Main repository processing logic"""

import asyncio
import os
import shutil
from pathlib import Path
from typing import Dict, Any

from .repo_fetcher import PublicRepoFetcher
from .progress_tracker import ProgressTracker


class RepoProcessor:
    """Main repo processing logic"""
    
    def __init__(self, chunker, embedder, vector_store):
        self.fetcher = PublicRepoFetcher()
        self.chunker = chunker
        self.embedder = embedder
        self.vector_store = vector_store
        self.code_extensions = {
            '.py', '.js', '.ts', '.tsx', '.jsx', '.java', '.go', '.rs', 
            '.cpp', '.c', '.h', '.hpp', '.rb', '.php', '.cs', '.swift', '.kt'
        }
    
    def should_process_file(self, file_path: str) -> bool:
        """Check if file should be processed"""
        path = Path(file_path)
        
        # Skip directories
        if path.is_dir():
            return False
        
        # Skip hidden files and common non-code directories
        skip_patterns = [
            '.git', 'node_modules', '__pycache__', '.pytest_cache',
            'dist', 'build', '.next', 'target', 'vendor', '.venv', 'venv'
        ]
        
        for pattern in skip_patterns:
            if pattern in str(path):
                return False
        
        # Check file extension
        return path.suffix.lower() in self.code_extensions
    
    def detect_language(self, file_path: str) -> str:
        """Detect programming language from file extension"""
        extension_map = {
            '.py': 'python',
            '.js': 'javascript', 
            '.jsx': 'javascript',
            '.ts': 'typescript',
            '.tsx': 'typescript',
            '.java': 'java',
            '.go': 'go',
            '.rs': 'rust',
            '.cpp': 'cpp',
            '.c': 'c',
            '.h': 'c',
            '.hpp': 'cpp',
            '.rb': 'ruby',
            '.php': 'php',
            '.cs': 'csharp',
            '.swift': 'swift',
            '.kt': 'kotlin'
        }
        
        ext = Path(file_path).suffix.lower()
        return extension_map.get(ext, 'python')  # Default fallback
    
    async def check_repo_exists(self, repo_id: str) -> Dict[str, Any]:
        """Check if repo already exists in vector store"""
        try:
            # Try to get some chunks for this repo
            sample_chunks = self.vector_store.collection.get(
                where={"repo_id": repo_id},
                limit=1
            )
            
            if sample_chunks["ids"]:
                # Get total count
                all_chunks = self.vector_store.collection.get(
                    where={"repo_id": repo_id}
                )
                
                return {
                    "exists": True,
                    "chunk_count": len(all_chunks["ids"]),
                    "last_updated": "unknown"  # Would need to store this separately
                }
            
            return {"exists": False}
            
        except Exception as e:
            print(f"Error checking repo existence: {e}")
            return {"exists": False}
    
    async def process_repo_async(self, task_id: str, repo_url: str, force_update: bool = False):
        """Main async repo processing function"""
        tracker = ProgressTracker(task_id)
        temp_path = None
        
        try:
            # Parse repo URL
            tracker.update("Parsing repository URL...", 5)
            owner, repo_name = self.fetcher.parse_repo_url(repo_url)
            repo_id = f"{owner}/{repo_name}"
            
            # Check if repo already exists
            tracker.update("Checking existing data...", 10)
            existing_info = await self.check_repo_exists(repo_id)
            
            if existing_info["exists"] and not force_update:
                return {
                    "repo_id": repo_id,
                    "status": "already_exists",
                    "message": f"Repository already processed with {existing_info['chunk_count']} chunks",
                    "chunk_count": existing_info["chunk_count"]
                }
            
            # Get repo metadata
            tracker.update("Fetching repository information...", 15)
            repo_info = await self.fetcher.get_repo_info(owner, repo_name)
            
            # Check if repo is too large for MVP
            if repo_info["size_kb"] > 100_000:  # 100MB limit for MVP
                raise ValueError(f"Repository too large ({repo_info['size_kb']}KB). MVP supports repos under 100MB.")
            
            # Download repository
            tracker.update("Downloading repository archive...", 20)
            temp_path = await self.fetcher.download_repo_archive(owner, repo_name)
            
            # Scan for code files
            tracker.update("Scanning code files...", 30)
            code_files = []
            for root, dirs, files in os.walk(temp_path):
                # Skip unwanted directories
                dirs[:] = [d for d in dirs if not any(skip in d for skip in ['.git', 'node_modules', '__pycache__'])]
                
                for file in files:
                    file_path = os.path.join(root, file)
                    if self.should_process_file(file_path):
                        code_files.append(file_path)
            
            if not code_files:
                raise ValueError("No code files found in repository")
            
            tracker.update(f"Found {len(code_files)} code files", 35, files_found=len(code_files))
            
            # Clear existing chunks if force update
            if existing_info["exists"] and force_update:
                tracker.update("Clearing existing chunks...", 40)
                # Delete all chunks for this repo
                existing_chunks = self.vector_store.collection.get(where={"repo_id": repo_id})
                if existing_chunks["ids"]:
                    self.vector_store.collection.delete(ids=existing_chunks["ids"])
            
            # Process files in batches
            tracker.update("Processing code files...", 45)
            total_chunks = 0
            processed_files = 0
            
            # Process files concurrently but with limits
            semaphore = asyncio.Semaphore(10)  # Max 10 concurrent files
            
            async def process_single_file(file_path: str) -> int:
                async with semaphore:
                    try:
                        # Detect language
                        language = self.detect_language(file_path)
                        
                        # Chunk file
                        chunks = self.chunker.chunk_file(file_path, language, repo_id)
                        
                        if chunks and self.embedder:
                            # Generate embeddings
                            embedded_chunks = self.embedder.embed_chunks(chunks)
                            
                            # Store in vector database
                            self.vector_store.insert_chunks(embedded_chunks)
                            
                            return len(embedded_chunks)
                        elif chunks:
                            # No embedder available, store without embeddings
                            for chunk in chunks:
                                chunk.metadata["embedding"] = [0.0] * 1536  # Dummy embedding
                            self.vector_store.insert_chunks(chunks)
                            return len(chunks)
                        
                        return 0
                        
                    except Exception as e:
                        print(f"Error processing {file_path}: {e}")
                        return 0
            
            # Process all files
            batch_size = 20
            for i in range(0, len(code_files), batch_size):
                batch = code_files[i:i + batch_size]
                
                # Process batch
                results = await asyncio.gather(
                    *[process_single_file(fp) for fp in batch],
                    return_exceptions=True
                )
                
                # Update progress
                processed_files += len(batch)
                batch_chunks = sum(r for r in results if isinstance(r, int))
                total_chunks += batch_chunks
                
                progress = 45 + int((processed_files / len(code_files)) * 50)
                tracker.update(
                    f"Processed {processed_files}/{len(code_files)} files", 
                    progress,
                    processed_files=processed_files,
                    total_chunks=total_chunks
                )
            
            # Final result
            tracker.update("Processing complete!", 100)
            
            return {
                "repo_id": repo_id,
                "status": "completed",
                "repo_info": repo_info,
                "stats": {
                    "total_files": len(code_files),
                    "processed_files": processed_files,
                    "total_chunks": total_chunks,
                    "processing_time": tracker.get_elapsed_time()
                }
            }
            
        except Exception as e:
            tracker.update(f"Error: {str(e)}", tracker.progress)
            raise e
            
        finally:
            # Cleanup temp directory
            if temp_path and os.path.exists(temp_path):
                shutil.rmtree(os.path.dirname(temp_path))
