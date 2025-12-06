"""
FastAPI server for Browsing AI Agent
"""
import os
import yaml
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .routes import router
from ..utils.logging import setup_logging, get_logger

# Load configuration
def load_config():
    """Load application configuration"""
    config_path = "configs/app_config.yml"
    if os.path.exists(config_path):
        with open(config_path, 'r') as f:
            return yaml.safe_load(f)
    return {
        "server": {"host": "0.0.0.0", "port": 8000},
        "logging": {"level": "INFO", "format": "json"}
    }

config = load_config()

# Setup logging
logger = setup_logging(
    level=config.get("logging", {}).get("level", "INFO"),
    json_format=config.get("logging", {}).get("format") == "json"
)

# Create FastAPI app
app = FastAPI(
    title="Browsing AI Agent",
    description="An intelligent web automation system for e-commerce product discovery",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(router, prefix="/api")

@app.on_event("startup")
async def startup_event():
    """Application startup event"""
    logger.info("Browsing AI Agent starting up")

@app.on_event("shutdown")
async def shutdown_event():
    """Application shutdown event"""
    logger.info("Browsing AI Agent shutting down")

if __name__ == "__main__":
    import uvicorn
    
    host = config.get("server", {}).get("host", "0.0.0.0")
    port = config.get("server", {}).get("port", 8000)
    
    uvicorn.run(
        "src.api.server:app",
        host=host,
        port=port,
        reload=True,
        log_level="info"
    )
