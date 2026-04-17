# AIVOA CRM – HCP Module

AI-First CRM for pharma field reps to log HCP interactions.

## Tech Stack
- Frontend: React + Redux Toolkit
- Backend: Python FastAPI
- AI Agent: LangGraph
- LLM: Groq (llama-3.3-70b-versatile)
- Database: SQLite

## 5 LangGraph Tools
1. log_interaction – logs and AI-summarizes interaction
2. edit_interaction – edits existing interaction
3. get_hcp_profile – fetches HCP history
4. schedule_followup – schedules follow-up reminder
5. analyze_sentiment – analyzes interaction sentiment

## Setup Instructions

### Backend
cd backend
python -m venv venv
venv\Scripts\activate
pip install fastapi uvicorn langgraph langchain-groq sqlalchemy python-dotenv pydantic groq langchain-core
uvicorn main:app --reload

### Frontend
cd frontend
npm install
npm start

## URLs
- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs