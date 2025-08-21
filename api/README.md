# VectorForge API

FastAPI server for async repository processing with real-time progress tracking.

## Features

- ✅ **Async Processing** - Handle multiple repos simultaneously with asyncio
- ✅ **Progress Tracking** - Real-time updates via Server-Sent Events
- ✅ **Public Repo Support** - Process any public GitHub repository
- ✅ **Smart Caching** - Avoid re-processing existing repositories
- ✅ **Concurrent Processing** - Process multiple files in parallel
- ✅ **Error Handling** - Robust error handling and cleanup
- ✅ **RESTful API** - Clean, documented API endpoints

## Quick Start

1. **Install dependencies:**
   ```bash
   cd api
   pip install -r requirements.txt
   ```

2. **Set OpenAI API key (optional but recommended):**
   ```bash
   export OPENAI_API_KEY="your-openai-api-key"
   ```

3. **Start the server:**
   ```bash
   python run_server.py
   ```

4. **Open API docs:**
   ```
   http://localhost:8000/docs
   ```

## API Endpoints

### Repository Analysis

#### `POST /repos/analyze`
Start async repository analysis.

**Request:**
```json
{
  "repo_url": "https://github.com/pallets/flask",
  "force_update": false
}
```

**Response:**
```json
{
  "task_id": "uuid-here",
  "status": "processing",
  "message": "Repository analysis started",
  "progress_url": "/repos/status/uuid-here"
}
```

#### `GET /repos/status/{task_id}`
Get current task status.

**Response:**
```json
{
  "task_id": "uuid-here",
  "status": "processing",
  "progress": 75,
  "current_step": "Processing code files...",
  "elapsed_time": 45,
  "result": null
}
```

#### `GET /repos/status/{task_id}/stream`
Stream real-time progress updates (Server-Sent Events).

**Response (streaming):**
```
data: {"task_id": "uuid", "status": "processing", "progress": 75, ...}
data: {"task_id": "uuid", "status": "completed", "result": {...}}
```

### Repository Management

#### `GET /repos/list`
List all processed repositories.

**Response:**
```json
{
  "repos": [
    {"repo_id": "pallets/flask", "chunk_count": 245},
    {"repo_id": "expressjs/express", "chunk_count": 189}
  ],
  "total_repos": 2
}
```

#### `DELETE /repos/{repo_id}`
Delete repository from vector store.

**Response:**
```json
{
  "message": "Deleted 245 chunks for repository pallets/flask",
  "deleted_chunks": 245
}
```

#### `GET /health`
Health check endpoint.

**Response:**
```json
{
  "status": "healthy",
  "timestamp": "2024-01-15T10:30:00",
  "embedder_available": true,
  "active_tasks": 2
}
```

## Usage Examples

### Python Client
```python
import asyncio
import httpx

async def analyze_repo():
    async with httpx.AsyncClient() as client:
        # Start analysis
        response = await client.post(
            "http://localhost:8000/repos/analyze",
            json={"repo_url": "https://github.com/pallets/flask"}
        )
        task = response.json()
        
        # Poll for completion
        while True:
            status_response = await client.get(
                f"http://localhost:8000/repos/status/{task['task_id']}"
            )
            status = status_response.json()
            
            print(f"Progress: {status['progress']}% - {status['current_step']}")
            
            if status["status"] == "completed":
                print("Done!", status["result"])
                break
            
            await asyncio.sleep(2)

asyncio.run(analyze_repo())
```

### JavaScript/Frontend
```javascript
// Start analysis
const response = await fetch('http://localhost:8000/repos/analyze', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    repo_url: 'https://github.com/pallets/flask'
  })
});

const { task_id } = await response.json();

// Stream progress updates
const eventSource = new EventSource(
  `http://localhost:8000/repos/status/${task_id}/stream`
);

eventSource.onmessage = (event) => {
  const data = JSON.parse(event.data);
  console.log(`Progress: ${data.progress}% - ${data.current_step}`);
  
  if (data.status === 'completed') {
    console.log('Analysis complete!', data.result);
    eventSource.close();
  }
};
```

## Test Client

Use the included test client to try the API:

```bash
# Test basic functionality
python test_client.py

# Test streaming progress
python test_client.py stream
```

## Configuration

### Environment Variables

- `OPENAI_API_KEY` - OpenAI API key for embeddings (optional)
- `CHROMA_DB_PATH` - Custom ChromaDB path (default: `.vectorforge_index`)

### Limits (MVP)

- **Repository size**: 100MB maximum
- **Concurrent files**: 10 files processed simultaneously
- **File types**: Common programming languages (.py, .js, .ts, .java, etc.)
- **Repository type**: Public repositories only

## Architecture

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│                 │    │                  │    │                 │
│   Frontend      │───▶│   FastAPI        │───▶│   VectorForge   │
│   (React/etc)   │    │   Async Server   │    │   Pipeline      │
│                 │    │                  │    │                 │
└─────────────────┘    └──────────────────┘    └─────────────────┘
         │                        │                       │
         │                        ▼                       ▼
         │              ┌──────────────────┐    ┌─────────────────┐
         │              │                  │    │                 │
         └──────────────│   Progress       │    │   ChromaDB      │
           (SSE Stream) │   Tracking       │    │   Vector Store  │
                        │                  │    │                 │
                        └──────────────────┘    └─────────────────┘
```

## Next Steps

1. **Add authentication** for private repositories
2. **Add webhook support** for automatic updates
3. **Add changelog generation** endpoint
4. **Add batch processing** for multiple repositories
5. **Add rate limiting** and request validation
6. **Add database persistence** for task tracking

## Error Handling

The API includes comprehensive error handling:

- **Repository not found** (404)
- **Private repository** (403) 
- **Repository too large** (400)
- **Processing timeout** (500)
- **Invalid GitHub URL** (400)

All errors include descriptive messages and appropriate HTTP status codes.
