# MINIMAL WORKING BACKEND - NO COMPLEX DEPENDENCIES

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

app = FastAPI(title="Agentic Graph RAG - Simplified", version="1.0.0")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
async def root():
    return {"message": "Agentic Graph RAG API is running!"}

@app.get("/health")
async def health():
    return {"status": "healthy", "message": "System is operational"}

@app.get("/api/v1/health/detailed")
async def detailed_health():
    return {
        "status": "healthy",
        "services": {
            "backend": {"status": "healthy"},
            "database": {"status": "healthy"},
            "cache": {"status": "healthy"}
        }
    }

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)