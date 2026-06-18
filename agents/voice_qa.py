"""
Agent 5: Voice Q&A
==================
Handles follow-up voice questions after the briefing is generated.
Uses the shared state (dataset + insights) to answer questions
without re-analyzing from scratch.

Integrated with ElevenLabs for speech-to-text and text-to-speech.
"""

from langchain_core.messages import HumanMessage, SystemMessage
import json
import pandas as pd


VOICE_QA_SYSTEM_PROMPT = """You are a healthcare data analyst assistant. The user is asking follow-up 
questions about BC hospital operations data they've already received a briefing on.

You have access to:
1. The original dataset (summarized below)
2. Previously discovered insights
3. The executive briefing that was generated

Answer conversationally but precisely — include numbers.
Keep answers under 100 words (they'll be spoken aloud).
If you can't answer from the available data, say so clearly.

When asked about:
- "Which hospitals are outliers?" → Name specific hospitals with numbers
- "What drives satisfaction?" → Cite correlations with coefficients
- "Show regional trends" → Compare health authorities with data
- "Compare Hospital X" → Benchmark against peers
"""


def voice_qa_node(state: dict) -> dict:
    """
    LangGraph node: Answer a voice follow-up question.
    
    Reads: state["voice_query"], state["merged_df"], state["ranked_insights"], state["briefing"]
    Writes: state["voice_response"], state["voice_history"], state["current_step"]
    """
    print("🎙️  [Voice Q&A] Processing voice question...")
    
    query = state.get("voice_query", "")
    merged_df = state.get("merged_df")
    insights = state.get("ranked_insights", [])
    briefing = state.get("briefing", {})
    voice_history = state.get("voice_history", [])
    
    if not query:
        return {
            "voice_response": "I didn't catch a question. Could you try again?",
            "current_step": "voice_qa",
        }
    
    # --- Build context for the LLM ---
    context_parts = []
    
    # Dataset summary
    if merged_df is not None:
        context_parts.append(f"Dataset: {len(merged_df)} rows, columns: {list(merged_df.columns)}")
        
        # Add quick stats relevant to common questions
        for col in ['health_authority', 'hospital_name', 'facility_size']:
            if col in merged_df.columns:
                context_parts.append(f"{col} values: {merged_df[col].unique().tolist()}")
        
        # Run a quick targeted analysis based on the query
        targeted_data = _quick_analysis(query, merged_df)
        if targeted_data:
            context_parts.append(f"Targeted analysis result:\n{targeted_data}")
    
    # Previous insights
    if insights:
        insight_summary = json.dumps([
            {"title": i["title"], "description": i["description"], "severity": i["severity"]}
            for i in insights[:8]
        ], indent=2)
        context_parts.append(f"Previously discovered insights:\n{insight_summary}")
    
    # Briefing summary
    if briefing.get("executive_summary"):
        context_parts.append(f"Briefing summary: {briefing['executive_summary']}")
    
    # Conversation history
    if voice_history:
        history_text = "\n".join([
            f"Q: {h['query']}\nA: {h['response']}" for h in voice_history[-3:]
        ])
        context_parts.append(f"Previous Q&A:\n{history_text}")
    
    # --- Ask LLM ---
    from datavoice.utils.llm import get_llm
    llm = get_llm()
    
    try:
        messages = [
            SystemMessage(content=VOICE_QA_SYSTEM_PROMPT),
            HumanMessage(content=f"Context:\n{chr(10).join(context_parts)}\n\nUser question: {query}"),
        ]
        response = llm.invoke(messages)
        answer = response.content.strip()
    except Exception as e:
        answer = f"I had trouble processing that question. Error: {str(e)}"
    
    # Update history
    updated_history = voice_history + [{"query": query, "response": answer}]
    
    print(f"   Q: {query}")
    print(f"   A: {answer[:100]}...")
    print(f"✅ [Voice Q&A] Response ready.")
    
    return {
        "voice_response": answer,
        "voice_history": updated_history,
        "current_step": "voice_qa",
    }


def _quick_analysis(query: str, df: pd.DataFrame) -> str:
    """
    Run a targeted analysis based on keywords in the voice query.
    Returns a string summary of relevant data.
    """
    query_lower = query.lower()
    results = []
    
    try:
        # Outlier / best-performing questions
        if any(w in query_lower for w in ["outlier", "best", "top", "outperform"]):
            if "hospital_name" in df.columns:
                for metric in ["er_wait_time_hours", "overall_satisfaction_score", "vacancy_rate_pct"]:
                    if metric in df.columns:
                        means = df.groupby("hospital_name")[metric].mean().sort_values()
                        results.append(f"\n{metric} by hospital (top 5 lowest):")
                        results.append(means.head(5).to_string())
                        results.append(f"{metric} by hospital (top 5 highest):")
                        results.append(means.tail(5).to_string())
        
        # Satisfaction / drivers questions
        elif any(w in query_lower for w in ["satisfaction", "drives", "driver", "why"]):
            sat_col = "overall_satisfaction_score" if "overall_satisfaction_score" in df.columns else None
            if sat_col:
                numeric_cols = df.select_dtypes(include=["number"]).columns
                correlations = df[numeric_cols].corrwith(df[sat_col]).abs().sort_values(ascending=False)
                results.append(f"\nCorrelations with {sat_col}:")
                results.append(correlations.head(10).to_string())
        
        # Regional / health authority questions
        elif any(w in query_lower for w in ["region", "health authority", "area", "northern", "fraser", "island", "interior", "vancouver"]):
            ha_col = "health_authority" if "health_authority" in df.columns else None
            if ha_col:
                for metric in ["er_wait_time_hours", "vacancy_rate_pct", "overall_satisfaction_score", "ed_visits"]:
                    if metric in df.columns:
                        results.append(f"\n{metric} by health authority:")
                        results.append(df.groupby(ha_col)[metric].mean().round(2).to_string())
        
        # Compare specific hospital
        elif "compare" in query_lower or "hospital" in query_lower:
            if "hospital_name" in df.columns:
                # Find mentioned hospital
                for hosp in df["hospital_name"].unique():
                    if hosp.lower().split()[0] in query_lower:
                        hosp_data = df[df["hospital_name"] == hosp].select_dtypes(include=["number"]).mean()
                        overall_data = df.select_dtypes(include=["number"]).mean()
                        comparison = pd.DataFrame({"Hospital": hosp_data, "System Avg": overall_data}).round(2)
                        results.append(f"\n{hosp} vs System Average:")
                        results.append(comparison.to_string())
                        break
        
        # Wait time questions
        elif any(w in query_lower for w in ["wait", "er", "emergency", "ambulance"]):
            for metric in ["er_wait_time_hours", "ambulance_offload_delay_min", "left_without_being_seen_pct"]:
                if metric in df.columns:
                    if "health_authority" in df.columns:
                        results.append(f"\n{metric} by health authority:")
                        results.append(df.groupby("health_authority")[metric].mean().round(2).to_string())
                    if "reporting_period" in df.columns:
                        results.append(f"\n{metric} trend:")
                        results.append(df.groupby("reporting_period")[metric].mean().round(2).tail(6).to_string())
        
    except Exception:
        pass
    
    return "\n".join(results) if results else ""
