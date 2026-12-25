import traceback
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import CORS_ORIGINS
from app.database import SessionLocal, init_db
from app.models import SystemErrorLog
from app.routes import (
    auth,
    blueprints,
    generated_papers,
    model_papers,
    papers,
    platform,
    questions,
    school_groups,
    syllabuses,
    system_admin,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="PS 07 – Board Question Paper Digitisation & Academic Content Governance",
    description="Role-based API for System Admin, Platform Admin, School Admin, Teacher, and HOD workflows.",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Persist unhandled backend exceptions to system_error_logs for System Administrator monitoring."""
    tb = traceback.format_exc()
    db = SessionLocal()
    try:
        db.add(
            SystemErrorLog(
                method=request.method[:16],
                path=str(request.url.path)[:300],
                status_code=500,
                error_type=type(exc).__name__[:150],
                message=str(exc)[:2000],
                traceback_text=tb[:8000],
            )
        )
        db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()

    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected internal server error occurred. It has been logged for technical review."},
    )


app.include_router(platform.router)
app.include_router(school_groups.router)
app.include_router(system_admin.router)
app.include_router(auth.router)
app.include_router(papers.router)
app.include_router(questions.router)
app.include_router(syllabuses.router)
app.include_router(blueprints.router)
app.include_router(generated_papers.router)
app.include_router(model_papers.router)


@app.get("/")
def root():
    return {
        "message": "PS 07 Board Question Paper Digitisation API is running.",
        "docs": "/docs",
    }
