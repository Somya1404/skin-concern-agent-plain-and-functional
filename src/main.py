"""
FastAPI backend for the Skincare Concern-to-Purchase Agent.

Run with:  uvicorn main:app --reload --app-dir src
Then open: http://127.0.0.1:8000
"""

import sys
import os
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional

from agent import SkincareAgent, AUDIT_LOG_PATH

app = FastAPI(title="Skincare Concern-to-Purchase Agent")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

agent = SkincareAgent()

FRONTEND_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend")


class RecommendRequest(BaseModel):
    query: str
    budget_inr: Optional[int] = None


class ConfirmRequest(BaseModel):
    product_id: str
    user_confirmed: bool


@app.post("/recommend")
def recommend(req: RecommendRequest):
    return agent.recommend(req.query, budget_inr=req.budget_inr)


@app.post("/confirm")
def confirm(req: ConfirmRequest):
    return agent.confirm_purchase(req.product_id, req.user_confirmed)


@app.get("/audit-log")
def audit_log():
    if not os.path.exists(AUDIT_LOG_PATH):
        return {"events": []}
    events = []
    with open(AUDIT_LOG_PATH, "r") as f:
        for line in f:
            line = line.strip()
            if line:
                events.append(json.loads(line))
    return {"events": events[-50:]}  # most recent 50


@app.get("/")
def serve_frontend():
    return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))


app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")
