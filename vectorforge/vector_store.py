from __future__ import annotations

import os
from typing import List, Optional

import chromadb
from dotenv import load_dotenv

from .chunking import Chunk
from .embedding import Embedder

# Load environment variables from .env file
load_dotenv()


class VectorStoreClient:
    """Thin wrapper around ChromaDB for storing and querying chunk embeddings."""

    def __init__(
        self,
        persist_directory: str = ".vectorforge_index",
        collection_name: str = "code_chunks",
        use_cloud: bool = False,
    ) -> None:
        # Use ChromaDB Cloud if credentials are available and use_cloud is True
        if use_cloud and all([
            os.getenv("CHROMA_API_KEY"),
            os.getenv("CHROMA_TENANT"),
            os.getenv("CHROMA_DATABASE")
        ]):
            self.client = chromadb.CloudClient(
                api_key=os.getenv("CHROMA_API_KEY"),
                tenant=os.getenv("CHROMA_TENANT"),
                database=os.getenv("CHROMA_DATABASE")
            )
            print("✅ Using ChromaDB Cloud")
        else:
            # Fallback to local persistent client
            self.client = chromadb.PersistentClient(path=persist_directory)
            print("✅ Using ChromaDB Local Storage")
            
        self.collection = self.client.get_or_create_collection(name=collection_name)

    def insert_chunks(self, chunks: List[Chunk], repo_id: str = None) -> None:
        """Insert chunks into vector store. Optionally set repo_id if not already set."""
        if not chunks:
            return

        # Optionally set repo_id if provided and not already set
        if repo_id:
            for chunk in chunks:
                if "repo_id" not in chunk.metadata:
                    chunk.metadata["repo_id"] = repo_id

        ids = [c.id for c in chunks]
        documents = [c.text for c in chunks]
        embeddings = [c.metadata.get("embedding") for c in chunks]
        if any(e is None for e in embeddings):
            raise ValueError("All chunks must contain an 'embedding' in metadata before insertion.")

        metadatas = [
            {
                "file_path": c.file_path,
                "start_line": c.start_line,
                "end_line": c.end_line,
                **{k: v for k, v in c.metadata.items() if k != "embedding"},
            }
            for c in chunks
        ]

        self.collection.upsert(
            ids=ids,
            documents=documents,
            metadatas=metadatas,
            embeddings=embeddings,
        )

    def query_by_text(self, embedder: Embedder, text: str, n_results: int = 5):
        response = embedder.client.embeddings.create(model=embedder.model, input=[text])
        query_vector = response.data[0].embedding
        return self.query_by_embedding(query_vector, n_results=n_results)

    def query_by_embedding(self, embedding: List[float], n_results: int = 5, repo_id: str = None):
        """Query by embedding vector, optionally filtered by repo_id."""
        query_params = {
            "query_embeddings": [embedding],
            "n_results": n_results,
            "include": ["metadatas", "documents", "distances", "ids"]
        }
        
        # Add repo filter if specified
        if repo_id:
            query_params["where"] = {"repo_id": repo_id}
        
        return self.collection.query(**query_params)
    
    def query_by_text_repo(self, embedder: Embedder, text: str, repo_id: str, n_results: int = 5):
        """Query by text within a specific repository."""
        response = embedder.client.embeddings.create(model=embedder.model, input=[text])
        query_vector = response.data[0].embedding
        return self.query_by_embedding(query_vector, n_results=n_results, repo_id=repo_id)
    
    def get_chunks_by_file(self, repo_id: str, file_path: str) -> dict:
        """Get all chunks for a specific file."""
        try:
            results = self.collection.get(
                where={
                    "repo_id": repo_id,
                    "file_path": file_path
                },
                include=["metadatas", "documents", "ids"]
            )
            return results
        except Exception:
            # Handle case where no chunks exist for this file
            return {"ids": [], "metadatas": [], "documents": []}
    
    def delete_chunks_by_file(self, repo_id: str, file_path: str) -> int:
        """Delete all chunks for a specific file. Returns count of deleted chunks."""
        # Get chunk IDs for this file
        chunks = self.get_chunks_by_file(repo_id, file_path)
        if not chunks.get('ids'):
            return 0
        
        chunk_ids = chunks['ids']
        
        # Delete the chunks
        self.collection.delete(ids=chunk_ids)
        
        return len(chunk_ids)
    
    def update_file_chunks(self, repo_id: str, file_path: str, new_chunks: List[Chunk]) -> dict:
        """Replace all chunks for a file with new ones."""
        
        # 1. Delete existing chunks for this file
        deleted_count = self.delete_chunks_by_file(repo_id, file_path)
        
        # 2. Insert new chunks (repo_id already set by chunker)
        if new_chunks:
            self.insert_chunks(new_chunks)
        
        return {"deleted": deleted_count, "added": len(new_chunks)}
    
    def embed_repo(self, repo_id: str, repo_path: str, chunker, embedder) -> dict:
        """Initial embedding of an entire repository."""
        import os
        from pathlib import Path
        
        total_chunks = 0
        processed_files = []
        
        # Find all code files in repo
        code_extensions = {'.py', '.js', '.ts', '.tsx', '.jsx', '.java', '.go', '.rs', '.cpp', '.c', '.h', '.hpp', '.rb', '.php'}
        
        for root, dirs, files in os.walk(repo_path):
            # Skip common non-code directories
            dirs[:] = [d for d in dirs if d not in {'.git', 'node_modules', '__pycache__', '.venv', 'venv', 'dist', 'build'}]
            
            for file in files:
                file_path = os.path.join(root, file)
                if Path(file_path).suffix.lower() in code_extensions:
                    try:
                        # Determine language
                        language = self._detect_language(file_path)
                        
                        # Chunk the file
                        chunks = chunker.chunk_file(file_path, language, repo_id)
                        
                        if chunks:
                            # Generate embeddings
                            embedded_chunks = embedder.embed_chunks(chunks)
                            
                            # Insert chunks (repo_id already set by chunker)
                            self.insert_chunks(embedded_chunks)
                            
                            total_chunks += len(embedded_chunks)
                            processed_files.append({
                                "file_path": file_path,
                                "chunks": len(embedded_chunks),
                                "language": language
                            })
                            
                    except Exception as e:
                        print(f"Error processing {file_path}: {e}")
        
        return {
            "repo_id": repo_id,
            "total_chunks": total_chunks,
            "processed_files": len(processed_files),
            "files": processed_files
        }
    
    def _detect_language(self, file_path: str) -> str:
        """Detect programming language from file extension."""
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
            '.php': 'php'
        }
        
        for ext, lang in extension_map.items():
            if file_path.endswith(ext):
                return lang
        
        return 'python'  # fallback
