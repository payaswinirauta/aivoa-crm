from sqlalchemy.orm import Session
from models import Interaction, HCP
from groq import Groq
import os
from dotenv import load_dotenv
import json

load_dotenv()

groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))

# ─────────────────────────────────────────
# TOOL 1: LOG INTERACTION
# ─────────────────────────────────────────
def log_interaction(db: Session, data: dict) -> dict:
    try:
        notes = data.get("notes", "")

        # Use LLM to summarize and extract entities
        prompt = f"""
        You are a CRM assistant for a pharma company.
        Analyze this interaction note and return a JSON with:
        - summary: 2-3 sentence summary
        - sentiment: positive/neutral/negative
        - sentiment_score: float between -1 and 1
        - key_points: list of key points

        Notes: {notes}

        Return only valid JSON, no extra text.
        """

        response = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3
        )

        raw = response.choices[0].message.content.strip()
        # clean markdown if present
        raw = raw.replace("```json", "").replace("```", "").strip()
        ai_result = json.loads(raw)

        interaction = Interaction(
            hcp_id=data.get("hcp_id", 1),
            hcp_name=data.get("hcp_name", ""),
            interaction_type=data.get("interaction_type", "Visit"),
            date=data.get("date", ""),
            notes=notes,
            summary=ai_result.get("summary", ""),
            sentiment=ai_result.get("sentiment", "neutral"),
            sentiment_score=ai_result.get("sentiment_score", 0.0),
        )

        db.add(interaction)
        db.commit()
        db.refresh(interaction)

        return {
            "success": True,
            "interaction_id": interaction.id,
            "summary": interaction.summary,
            "sentiment": interaction.sentiment,
            "sentiment_score": interaction.sentiment_score,
            "message": f"Interaction logged successfully with ID {interaction.id}"
        }

    except Exception as e:
        return {"success": False, "error": str(e)}


# ─────────────────────────────────────────
# TOOL 2: EDIT INTERACTION
# ─────────────────────────────────────────
def edit_interaction(db: Session, interaction_id: int, data: dict) -> dict:
    try:
        interaction = db.query(Interaction).filter(Interaction.id == interaction_id).first()

        if not interaction:
            return {"success": False, "error": f"Interaction {interaction_id} not found"}

        if "notes" in data:
            interaction.notes = data["notes"]
            # Re-summarize with LLM
            prompt = f"""
            Summarize this updated pharma rep interaction note in 2-3 sentences.
            Also give sentiment: positive/neutral/negative and sentiment_score between -1 and 1.
            Return only JSON with keys: summary, sentiment, sentiment_score.
            Notes: {data['notes']}
            """
            response = groq_client.chat.completions.create(
                model="gemma2-9b-it",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3
            )
            raw = response.choices[0].message.content.strip()
            raw = raw.replace("```json", "").replace("```", "").strip()
            ai_result = json.loads(raw)
            interaction.summary = ai_result.get("summary", interaction.summary)
            interaction.sentiment = ai_result.get("sentiment", interaction.sentiment)
            interaction.sentiment_score = ai_result.get("sentiment_score", interaction.sentiment_score)

        if "interaction_type" in data:
            interaction.interaction_type = data["interaction_type"]
        if "date" in data:
            interaction.date = data["date"]
        if "follow_up_date" in data:
            interaction.follow_up_date = data["follow_up_date"]

        db.commit()
        db.refresh(interaction)

        return {
            "success": True,
            "interaction_id": interaction.id,
            "summary": interaction.summary,
            "sentiment": interaction.sentiment,
            "message": f"Interaction {interaction_id} updated successfully"
        }

    except Exception as e:
        return {"success": False, "error": str(e)}


# ─────────────────────────────────────────
# TOOL 3: GET HCP PROFILE
# ─────────────────────────────────────────
def get_hcp_profile(db: Session, hcp_id: int) -> dict:
    try:
        hcp = db.query(HCP).filter(HCP.id == hcp_id).first()
        if not hcp:
            return {"success": False, "error": f"HCP with id {hcp_id} not found"}

        interactions = db.query(Interaction).filter(Interaction.hcp_id == hcp_id).all()

        return {
            "success": True,
            "hcp": {
                "id": hcp.id,
                "name": hcp.name,
                "specialization": hcp.specialization,
                "hospital": hcp.hospital,
                "email": hcp.email,
                "phone": hcp.phone
            },
            "total_interactions": len(interactions),
            "interactions": [
                {
                    "id": i.id,
                    "date": i.date,
                    "type": i.interaction_type,
                    "sentiment": i.sentiment,
                    "summary": i.summary
                } for i in interactions
            ]
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


# ─────────────────────────────────────────
# TOOL 4: SCHEDULE FOLLOW-UP
# ─────────────────────────────────────────
def schedule_followup(db: Session, interaction_id: int, follow_up_date: str, notes: str = "") -> dict:
    try:
        interaction = db.query(Interaction).filter(Interaction.id == interaction_id).first()
        if not interaction:
            return {"success": False, "error": f"Interaction {interaction_id} not found"}

        interaction.follow_up_date = follow_up_date
        interaction.follow_up_notes = notes
        db.commit()

        return {
            "success": True,
            "message": f"Follow-up scheduled for {follow_up_date}",
            "interaction_id": interaction_id,
            "follow_up_date": follow_up_date,
            "follow_up_notes": notes
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


# ─────────────────────────────────────────
# TOOL 5: SENTIMENT ANALYSIS
# ─────────────────────────────────────────
def analyze_sentiment(text: str) -> dict:
    try:
        prompt = f"""
        You are a pharma CRM sentiment analyzer.
        Analyze the following interaction note and return JSON with:
        - sentiment: positive/neutral/negative
        - sentiment_score: float between -1 (very negative) and 1 (very positive)
        - confidence: float between 0 and 1
        - key_emotions: list of emotions detected
        - recommendation: one sentence action recommendation for the sales rep

        Text: {text}

        Return only valid JSON, no extra text.
        """

        response = groq_client.chat.completions.create(
            model="gemma2-9b-it",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3
        )

        raw = response.choices[0].message.content.strip()
        raw = raw.replace("```json", "").replace("```", "").strip()
        result = json.loads(raw)

        return {
            "success": True,
            "sentiment": result.get("sentiment"),
            "sentiment_score": result.get("sentiment_score"),
            "confidence": result.get("confidence"),
            "key_emotions": result.get("key_emotions", []),
            "recommendation": result.get("recommendation", "")
        }

    except Exception as e:
        return {"success": False, "error": str(e)}