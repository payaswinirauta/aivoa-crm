from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database import get_db
from models import Interaction, HCP
from tools import (
    log_interaction, edit_interaction,
    get_hcp_profile, schedule_followup, analyze_sentiment
)
from agent import run_agent
from pydantic import BaseModel
from typing import Optional

router = APIRouter()

# ── Pydantic schemas ──────────────────────
class InteractionCreate(BaseModel):
    hcp_id: int
    hcp_name: str
    interaction_type: str
    date: str
    notes: str

class InteractionEdit(BaseModel):
    notes: Optional[str] = None
    interaction_type: Optional[str] = None
    date: Optional[str] = None
    follow_up_date: Optional[str] = None

class FollowUpCreate(BaseModel):
    follow_up_date: str
    notes: Optional[str] = ""

class SentimentRequest(BaseModel):
    text: str

class ChatMessage(BaseModel):
    message: str

class HCPCreate(BaseModel):
    name: str
    specialization: str
    hospital: str
    email: Optional[str] = ""
    phone: Optional[str] = ""

# ── Routes ────────────────────────────────

@router.post("/interactions/log")
def api_log_interaction(data: InteractionCreate, db: Session = Depends(get_db)):
    return log_interaction(db, data.dict())

@router.put("/interactions/{interaction_id}/edit")
def api_edit_interaction(interaction_id: int, data: InteractionEdit, db: Session = Depends(get_db)):
    return edit_interaction(db, interaction_id, data.dict(exclude_none=True))

@router.get("/hcp/{hcp_id}/profile")
def api_get_hcp_profile(hcp_id: int, db: Session = Depends(get_db)):
    return get_hcp_profile(db, hcp_id)

@router.post("/interactions/{interaction_id}/followup")
def api_schedule_followup(interaction_id: int, data: FollowUpCreate, db: Session = Depends(get_db)):
    return schedule_followup(db, interaction_id, data.follow_up_date, data.notes)

@router.post("/sentiment")
def api_analyze_sentiment(data: SentimentRequest):
    return analyze_sentiment(data.text)

@router.post("/chat")
def api_chat(data: ChatMessage, db: Session = Depends(get_db)):
    result = run_agent(data.message, db)
    return result

@router.get("/interactions")
def api_get_all_interactions(db: Session = Depends(get_db)):
    interactions = db.query(Interaction).all()
    return interactions

@router.post("/hcp/create")
def api_create_hcp(data: HCPCreate, db: Session = Depends(get_db)):
    hcp = HCP(**data.dict())
    db.add(hcp)
    db.commit()
    db.refresh(hcp)
    return hcp

@router.get("/hcp/all")
def api_get_all_hcps(db: Session = Depends(get_db)):
    return db.query(HCP).all()