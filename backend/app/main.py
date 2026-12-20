from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import CORS_ORIGINS
from app.database import init_db
from app.routes import auth, papers, platform, questions


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="PS 07 – Board Question Paper Digitisation & Academic Content Governance",
    description="Role-based API for Platform Admin, School Admin, Teacher, and HOD workflows.",
    version="1.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(platform.router)
app.include_router(auth.router)
app.include_router(papers.router)
app.include_router(questions.router)


@app.get("/")
def root():
    return {
        "message": "PS 07 Board Question Paper Digitisation API is running.",
        "docs": "/docs",
    }
