"""
FastAPI server for VectorForge changelog generator
Refactored into organized modules
"""

import os
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Import VectorForge components
sys.path.append('..')
from vectorforge import TreeSitterChunker, Embedder, VectorStoreClient

# Import our organized modules
from models import RepoRequest, ChangelogRequest, TaskResponse, TaskStatus
from services import RepoProcessor, ProgressTracker, ChangelogGenerator
from routes import repos_router, health_router
from routes.repos import set_dependencies
from routes.health import set_embedder
from utils.vector_store_utils import set_vector_store


# Global components
chunker = TreeSitterChunker(max_chunk_size=500)
embedder = None  # Will initialize if OPENAI_API_KEY available
vector_store = VectorStoreClient(use_cloud=True)  # Try to use cloud ChromaDB


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize components on startup"""
    global embedder
    
    # Check for OpenAI API key
    openai_key = os.getenv("OPENAI_API_KEY")
    if openai_key:
        embedder = Embedder()  # Will automatically use environment variables
        print("✅ Embedder initialized with OpenAI credentials")
    else:
        print("⚠️  No OpenAI API key found. Will store chunks without embeddings.")
    
    # Initialize services
    processor = RepoProcessor(chunker, embedder, vector_store)
    changelog_generator = ChangelogGenerator(embedder, vector_store)
    
    # Inject dependencies into routes
    set_dependencies(processor, changelog_generator)
    set_embedder(embedder)
    set_vector_store(vector_store)
    
    print("🚀 VectorForge API server initialized")
    yield
    
    # Cleanup on shutdown
    print("🛑 Shutting down...")


# Initialize FastAPI app
app = FastAPI(
    title="VectorForge Changelog API",
    description="Async repo processing for changelog generation",
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure properly for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(repos_router)
app.include_router(health_router)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
