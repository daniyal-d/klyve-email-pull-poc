"""FastAPI main application"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .config import get_settings
from .routers import auth, emails

# Create FastAPI app
app = FastAPI(
    title="Klyve Email Pull API",
    description="API for extracting networking emails from Gmail",
    version="0.1.0",
)

# Configure CORS
settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        settings.frontend_url,
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth.router)
app.include_router(emails.router)


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "name": "Klyve Email Pull API",
        "version": "0.1.0",
        "docs": "/docs",
    }


@app.get("/health")
async def health():
    """Health check endpoint"""
    from .services.llm import LLMService
    
    llm_available = False
    try:
        llm = LLMService()
        llm_available = llm.is_available()
    except Exception:
        pass
    
    return {
        "status": "healthy",
        "ollama_available": llm_available,
    }

