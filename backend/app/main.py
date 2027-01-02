from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from fastapi.exception_handlers import request_validation_exception_handler
from app.manage_access import migrate_roles
from fastapi.middleware.cors import CORSMiddleware

from app.core.database import Base, engine

# Models
from app.models.user import User
from app.models.document import Document
from app.models.chat import Chat

# Routers
from app.api.auth import router as auth_router
from app.api.upload import router as upload_router, UploadLimit
from app.services.catalog import catalog, synchronize
from app.api.documents import router as documents_router
from app.api.chat import router as chat_router
from app.api.dashboard import router as dashboard_router

# Create all database tables
Base.metadata.create_all(bind=engine)
migrate_roles(engine)

@asynccontextmanager
async def lifespan(app):
    with catalog() as db:
        synchronize(db)
    yield


app = FastAPI(
    lifespan=lifespan,
    title="CortexAI Backend",
    description="Enterprise Knowledge Assistant",
    version="1.0.0",
)

@app.middleware("http")
async def private_responses(request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    if request.url.path.startswith("/api/auth/"):
        # FastAPI's default error body includes rejected input values.
        return JSONResponse(status_code=422, content={"detail": "Invalid account details"})
    if request.url.path.startswith("/api/chat/"):
        return JSONResponse(status_code=422, content={"detail": "Invalid chat request"})
    return await request_validation_exception_handler(request, exc)


app.add_middleware(UploadLimit)
# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register Routers
app.include_router(dashboard_router, prefix="/api/dashboard", tags=["Dashboard"])
app.include_router(
    auth_router,
    prefix="/api/auth",
    tags=["Authentication"],
)

app.include_router(
    upload_router,
    prefix="/api/upload",
    tags=["Upload"],
)

app.include_router(
    documents_router,
    prefix="/api/documents",
    tags=["Documents"],
)

app.include_router(
    chat_router,
    prefix="/api/chat",
    tags=["AI Chat"],
)

# Root
@app.get("/")
def root():
    return {
        "message": "Welcome to CortexAI Backend",
        "status": "Running"
    }

# Health Check
@app.get("/health")
def health():
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql("SELECT id FROM users LIMIT 1").close()
    except SQLAlchemyError:
        return JSONResponse(status_code=503, content={"status": "Unavailable"})
    return {
        "status": "Healthy"
    }
