# api/app/main.py

from dotenv import load_dotenv
load_dotenv()

import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="PrepForge API",
    version="0.1.0",
)

ALLOWED_ORIGINS = os.getenv(
    "ALLOWED_ORIGINS",
    "http://localhost:3000",
).split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from app.api.v1.resumes import router as resume_router
app.include_router(resume_router, prefix="/api/v1")

from app.api.v1.grilling import router as grilling_router
app.include_router(grilling_router, prefix="/api/v1")

@app.get("/health")
async def health_check():
    return {"status": "ok"}