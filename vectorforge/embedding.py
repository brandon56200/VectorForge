from __future__ import annotations

import os
from typing import List, Optional

from openai import OpenAI
from tqdm import tqdm
from dotenv import load_dotenv

from .chunking import Chunk

# Load environment variables from .env file
load_dotenv()


class Embedder:
    """Embeds code chunks using OpenAI's embeddings API."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        organization: Optional[str] = None,
        project: Optional[str] = None,
        model: str = "text-embedding-3-small",
        batch_size: int = 96,
        show_progress: bool = True,
    ) -> None:
        # Use environment variables if not provided
        self.client = OpenAI(
            api_key=api_key or os.getenv("OPENAI_API_KEY"),
            organization=organization or os.getenv("OPENAI_ORG_ID"),
            project=project or os.getenv("OPENAI_PROJECT_ID")
        )
        self.model = model
        self.batch_size = batch_size
        self.show_progress = show_progress

    def embed_chunks(self, chunks: List[Chunk]) -> List[Chunk]:
        if not chunks:
            return chunks

        iterator = range(0, len(chunks), self.batch_size)
        if self.show_progress:
            iterator = tqdm(iterator, desc="Embedding chunks", unit="batch")

        for start in iterator:
            batch = chunks[start : start + self.batch_size]
            inputs = [c.text for c in batch]

            response = self.client.embeddings.create(model=self.model, input=inputs)
            vectors = [d.embedding for d in response.data]

            for chunk, vector in zip(batch, vectors):
                chunk.metadata["embedding"] = vector
                chunk.metadata["embedding_model"] = self.model

        return chunks
