"""
DataVoice Graph Orchestrator
=============================
This is the LangGraph state machine that connects all agents.

Flow:
  START → data_profiler → [valid?] → insight_hunter → storyteller → qa_validator
    → human_review (INTERRUPT) → [approve|dig_deeper] → export | voice_qa

The graph handles:
  - Conditional routing (is data valid? are there insights?)
  - Error handling (bad data, no patterns found)
  - Human-in-the-loop (interrupt before export)
  - Voice Q&A loop (multiple follow-up questions)
"""

from langgraph.graph import StateGraph, START, END
from datavoice.state import AgentState
from datavoice.agents.profiler import data_profiler_node
from datavoice.agents.insight_hunter import insight_hunter_node
from datavoice.agents.storyteller import storyteller_node
from datavoice.agents.qa_validator import qa_validator_node
from datavoice.agents.voice_qa import voice_qa_node


# ============================================================
# ERROR HANDLER NODE
# ============================================================
def error_handler_node(state: dict) -> dict:
    """Handle errors gracefully — notify user what went wrong."""
    error = state.get("error", "An unknown error occurred.")
    print(f"❌ [Error Handler] {error}")
    return {
        "current_step": "error",
        "voice_response": f"I ran into a problem: {error}",
    }


# ============================================================
# HUMAN REVIEW NODE (INTERRUPT)
# ============================================================
def human_review_node(state: dict) -> dict:
    """
    Pause point — waits for human decision.
    In Streamlit, this shows the briefing and waits for user input.
    """
    print("⏸️  [Human Review] Briefing ready for review.")
    briefing = state.get("briefing", {})
    qa = state.get("qa_result", {})
    
    print(f"   Title: {briefing.get('title', 'Untitled')}")
    print(f"   Sections: {len(briefing.get('sections', []))}")
    print(f"   Charts: {len(briefing.get('generated_charts', []))}")
    print(f"   QA Confidence: {qa.get('confidence_score', 0):.0%}")
    
    if qa.get("issues_found"):
        print(f"   ⚠ QA Issues: {', '.join(qa['issues_found'][:3])}")
    
    return {"current_step": "human_review"}


# ============================================================
# CONDITIONAL ROUTING FUNCTIONS
# ============================================================
def route_after_profiler(state: dict) -> str:
    """After profiling: proceed if valid, error if not."""
    if state.get("data_valid", False):
        return "insight_hunter"
    return "error_handler"


def route_after_review(state: dict) -> str:
    """After human review: export, dig deeper (voice), or edit."""
    decision = state.get("human_decision", "approve")
    if decision == "dig_deeper":
        return "voice_qa"
    elif decision == "edit":
        return "storyteller"  # re-generate with feedback
    return END  # approve → done


def route_after_voice(state: dict) -> str:
    """After voice Q&A: continue conversation or end."""
    decision = state.get("human_decision", "")
    if decision == "end_voice":
        return END
    return "voice_qa"  # loop back for more questions


# ============================================================
# BUILD THE GRAPH
# ============================================================
def build_graph():
    """
    Construct the LangGraph state machine.
    
    Returns a compiled graph ready to run.
    """
    graph = StateGraph(AgentState)
    
    # --- Add nodes ---
    graph.add_node("data_profiler", data_profiler_node)
    graph.add_node("insight_hunter", insight_hunter_node)
    graph.add_node("storyteller", storyteller_node)
    graph.add_node("qa_validator", qa_validator_node)
    graph.add_node("human_review", human_review_node)
    graph.add_node("voice_qa", voice_qa_node)
    graph.add_node("error_handler", error_handler_node)
    
    # --- Add edges ---
    # START → profiler
    graph.add_edge(START, "data_profiler")
    
    # Profiler → conditional: valid or error
    graph.add_conditional_edges(
        "data_profiler",
        route_after_profiler,
        {"insight_hunter": "insight_hunter", "error_handler": "error_handler"},
    )
    
    # Insight Hunter → Storyteller
    graph.add_edge("insight_hunter", "storyteller")
    
    # Storyteller → QA Validator
    graph.add_edge("storyteller", "qa_validator")
    
    # QA Validator → Human Review
    graph.add_edge("qa_validator", "human_review")
    
    # Human Review → conditional: approve, edit, or dig deeper
    graph.add_conditional_edges(
        "human_review",
        route_after_review,
        {"voice_qa": "voice_qa", "storyteller": "storyteller", END: END},
    )
    
    # Voice Q&A → conditional: more questions or end
    graph.add_conditional_edges(
        "voice_qa",
        route_after_voice,
        {"voice_qa": "voice_qa", END: END},
    )
    
    # Error handler → END
    graph.add_edge("error_handler", END)
    
    # --- Compile with checkpointer for interrupt support ---
    compiled = graph.compile()
    
    return compiled


# ============================================================
# RUN PIPELINE
# ============================================================
def run_pipeline(file_paths: list[str], thread_id: str = "default") -> dict:
    """
    Run the full pipeline from CSV upload to briefing.
    
    Args:
        file_paths: List of CSV file paths to analyze
        thread_id: Unique thread ID for checkpointing
    
    Returns:
        The final state after human_review interrupt
    """
    graph = build_graph()
    
    initial_state = {
        "file_paths": file_paths,
        "voice_history": [],
        "messages": [],
    }
    
    config = {"configurable": {"thread_id": thread_id}}
    
    print("=" * 60)
    print("🚀 DataVoice Pipeline Starting")
    print(f"   Files: {file_paths}")
    print("=" * 60)
    
    # Run until human_review interrupt
    result = graph.invoke(initial_state, config)
    
    print("\n" + "=" * 60)
    print("⏸️  Pipeline paused at Human Review.")
    print("   Call resume_after_review() with the user's decision.")
    print("=" * 60)
    
    return result


def resume_after_review(graph, thread_id: str, decision: str, 
                         voice_query: str = None, feedback: str = None) -> dict:
    """
    Resume the pipeline after human review.
    
    Args:
        graph: The compiled LangGraph
        thread_id: Same thread_id used in run_pipeline
        decision: "approve" | "edit" | "dig_deeper"
        voice_query: If dig_deeper, the voice question to answer
        feedback: If edit, human's feedback text
    """
    config = {"configurable": {"thread_id": thread_id}}
    
    update = {
        "human_decision": decision,
        "human_feedback": feedback,
    }
    
    if voice_query:
        update["voice_query"] = voice_query
    
    result = graph.invoke(update, config)
    return result


# ============================================================
# CLI ENTRY POINT (for testing)
# ============================================================
if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python -m datavoice.graph <csv_path1> [csv_path2] [csv_path3]")
        print("Example: python -m datavoice.graph data/bc_hospital_operations.csv data/bc_hospital_staffing.csv data/bc_patient_experience.csv")
        sys.exit(1)
    
    file_paths = sys.argv[1:]
    result = run_pipeline(file_paths)
    
    # Print summary
    briefing = result.get("briefing", {})
    print(f"\n📋 Briefing: {briefing.get('title', 'N/A')}")
    print(f"   {briefing.get('executive_summary', 'N/A')}")
    
    insights = result.get("ranked_insights", [])
    print(f"\n🔎 Top Insights ({len(insights)}):")
    for i, ins in enumerate(insights[:5]):
        print(f"   {i+1}. {ins.get('title', 'N/A')}")
