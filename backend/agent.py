from langgraph.graph import StateGraph, END
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from typing import TypedDict, List, Any
import os
import json
from dotenv import load_dotenv

load_dotenv()

class AgentState(TypedDict):
    messages: List[Any]
    tool_name: str
    tool_input: dict
    tool_result: dict
    final_response: str
    db: Any

def create_agent(db):
    llm = ChatGroq(
        groq_api_key=os.getenv("GROQ_API_KEY"),
        model_name="llama-3.3-70b-versatile",
        temperature=0.3
    )

    def understand_intent(state: AgentState) -> AgentState:
        messages = state["messages"]
        last_message = messages[-1].content if messages else ""

        system_prompt = """You are an AI assistant for a pharma CRM system.
        Based on the user message, identify which tool to use and extract parameters.

        Available tools:
        1. log_interaction - to log a new HCP interaction
        2. edit_interaction - to edit existing interaction (needs interaction_id)
        3. get_hcp_profile - to get HCP details (needs hcp_id)
        4. schedule_followup - to schedule follow-up (needs interaction_id, follow_up_date)
        5. analyze_sentiment - to analyze text sentiment (needs text)

        Return ONLY a JSON like:
        {
            "tool": "tool_name",
            "params": { ... relevant parameters ... }
        }
        """

        response = llm.invoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=last_message)
        ])

        try:
            raw = response.content.strip()
            raw = raw.replace("```json", "").replace("```", "").strip()
            parsed = json.loads(raw)
            state["tool_name"] = parsed.get("tool", "analyze_sentiment")
            state["tool_input"] = parsed.get("params", {})
        except:
            state["tool_name"] = "analyze_sentiment"
            state["tool_input"] = {"text": last_message}

        return state

    def execute_tool(state: AgentState) -> AgentState:
        from tools import (
            log_interaction, edit_interaction,
            get_hcp_profile, schedule_followup, analyze_sentiment
        )

        tool = state["tool_name"]
        params = state["tool_input"]
        db = state["db"]

        if tool == "log_interaction":
            result = log_interaction(db, params)
        elif tool == "edit_interaction":
            result = edit_interaction(db, params.get("interaction_id"), params)
        elif tool == "get_hcp_profile":
            result = get_hcp_profile(db, params.get("hcp_id"))
        elif tool == "schedule_followup":
            result = schedule_followup(
                db,
                params.get("interaction_id"),
                params.get("follow_up_date"),
                params.get("notes", "")
            )
        elif tool == "analyze_sentiment":
            result = analyze_sentiment(params.get("text", ""))
        else:
            result = {"success": False, "error": "Unknown tool"}

        state["tool_result"] = result
        return state

    def generate_response(state: AgentState) -> AgentState:
        result = state["tool_result"]
        tool = state["tool_name"]

        prompt = f"""
        You are a helpful pharma CRM assistant.
        The tool '{tool}' returned this result: {json.dumps(result)}
        Write a friendly, clear response to the user explaining what happened.
        Keep it under 3 sentences.
        """

        response = llm.invoke([HumanMessage(content=prompt)])
        state["final_response"] = response.content
        return state

    # Build the graph
    graph = StateGraph(AgentState)
    graph.add_node("understand_intent", understand_intent)
    graph.add_node("execute_tool", execute_tool)
    graph.add_node("generate_response", generate_response)

    graph.set_entry_point("understand_intent")
    graph.add_edge("understand_intent", "execute_tool")
    graph.add_edge("execute_tool", "generate_response")
    graph.add_edge("generate_response", END)

    return graph.compile()


def run_agent(user_message: str, db) -> dict:
    agent = create_agent(db)

    initial_state = {
        "messages": [HumanMessage(content=user_message)],
        "tool_name": "",
        "tool_input": {},
        "tool_result": {},
        "final_response": "",
        "db": db
    }

    result = agent.invoke(initial_state)

    return {
        "response": result["final_response"],
        "tool_used": result["tool_name"],
        "tool_result": result["tool_result"]
    }