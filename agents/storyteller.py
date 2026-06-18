"""
Agent 3: Storyteller
====================
Takes ranked insights and generates an executive-ready narrative briefing
with charts. Writes like a healthcare strategy consultant.
"""

from langchain_core.messages import HumanMessage, SystemMessage
from datavoice.tools.data_tools import generate_chart, export_briefing
import json


STORYTELLER_SYSTEM_PROMPT = """You are a senior healthcare strategy consultant writing an executive briefing 
for BC health authority leadership.

You will receive ranked insights from an analysis of hospital operations, staffing, and patient experience data.

Write a briefing that:
1. Leads with the most impactful finding (the headline)
2. Tells a STORY — don't just list facts. Connect the dots between insights.
   e.g. "Staffing shortages are driving up wait times, which in turn erodes patient satisfaction."
3. Uses precise numbers from the supporting data
4. Highlights outlier hospitals as examples of what's possible
5. Ends with 3-4 actionable recommendations

Tone: Professional but direct. No jargon. Numbers always included.
Length: 400-600 words total.

Respond ONLY with a JSON object:
{
    "title": "Briefing title",
    "executive_summary": "2-3 sentence overview",
    "sections": [
        {"heading": "Section title", "body": "Section content", "chart_suggestion": "description of chart to create"}
    ],
    "key_recommendations": ["rec 1", "rec 2", "rec 3"]
}
"""


def storyteller_node(state: dict) -> dict:
    """
    LangGraph node: Generate narrative briefing from ranked insights.
    
    Reads: state["ranked_insights"], state["merged_df"], state["profile"]
    Writes: state["briefing"], state["current_step"]
    """
    print("📝 [Storyteller] Generating executive briefing...")
    
    ranked_insights = state.get("ranked_insights", [])
    merged_df = state.get("merged_df")
    profile = state.get("profile", {})
    
    if not ranked_insights:
        return {
            "briefing": {
                "title": "Healthcare Operations Briefing",
                "executive_summary": "Insufficient insights were found to generate a meaningful briefing.",
                "sections": [],
                "key_recommendations": ["Consider expanding the dataset or time range for more meaningful analysis."],
                "generated_charts": [],
            },
            "current_step": "briefing_generated",
        }
    
    # --- Generate charts for top insights ---
    chart_paths = []
    if merged_df is not None:
        for insight in ranked_insights[:5]:
            chart_path = _generate_insight_chart(insight, merged_df)
            if chart_path and not chart_path.startswith("ERROR"):
                chart_paths.append(chart_path)
    
    # --- Use LLM to write the narrative ---
    insight_context = json.dumps(ranked_insights, indent=2, default=str)
    data_context = profile.get("summary", "BC healthcare operations data")
    
    from datavoice.utils.llm import get_llm
    llm = get_llm()
    
    try:
        messages = [
            SystemMessage(content=STORYTELLER_SYSTEM_PROMPT),
            HumanMessage(content=f"Dataset context: {data_context}\n\nRanked insights:\n{insight_context}"),
        ]
        response = llm.invoke(messages)
        
        response_text = response.content.strip()
        if response_text.startswith("```"):
            response_text = response_text.split("```")[1]
            if response_text.startswith("json"):
                response_text = response_text[4:]
        
        briefing = json.loads(response_text)
        briefing["generated_charts"] = chart_paths
        
    except Exception as e:
        print(f"   ⚠ LLM call failed: {e}. Using fallback briefing.")
        briefing = _fallback_briefing(ranked_insights, chart_paths)
    
    # --- Export briefing to file ---
    try:
        export_path = export_briefing(briefing)
        briefing["export_path"] = export_path
        print(f"   📄 Briefing exported to: {export_path}")
    except Exception as e:
        print(f"   ⚠ Export failed: {e}")
    
    print(f"✅ [Storyteller] Complete. {len(briefing.get('sections', []))} sections, {len(chart_paths)} charts.")
    
    return {
        "briefing": briefing,
        "current_step": "briefing_generated",
    }


def _generate_insight_chart(insight: dict, df) -> str:
    """Generate an appropriate chart for a single insight."""
    try:
        chart_type = insight.get("chart_type", "bar")
        category = insight.get("category", "")
        data = insight.get("supporting_data", {})
        title = insight.get("title", "Chart")
        
        if category == "trend" and "metric" in data:
            date_col = None
            for col in df.columns:
                if "period" in col.lower() or "month" in col.lower():
                    date_col = col
                    break
            if date_col and data["metric"] in df.columns:
                return generate_chart(df, "line", date_col, data["metric"], title=title)
        
        elif category == "comparison" and "group_by" in data and "metric" in data:
            if data["group_by"] in df.columns and data["metric"] in df.columns:
                return generate_chart(df, "bar", data["group_by"], data["metric"], title=title)
        
        elif category == "correlation" and "metric_1" in data and "metric_2" in data:
            if data["metric_1"] in df.columns and data["metric_2"] in df.columns:
                return generate_chart(df, "scatter", data["metric_1"], data["metric_2"], title=title)
        
        elif category == "outlier" and "metric" in data:
            entity_col = "hospital_name" if "hospital_name" in df.columns else "hospital_id"
            if entity_col in df.columns and data["metric"] in df.columns:
                return generate_chart(df, "bar", entity_col, data["metric"], title=title)
        
        return None
    except Exception:
        return None


def _fallback_briefing(insights: list, chart_paths: list) -> dict:
    """Generate a basic briefing without LLM."""
    sections = []
    for ins in insights[:5]:
        sections.append({
            "heading": ins.get("title", "Finding"),
            "body": ins.get("description", ""),
            "chart_path": chart_paths.pop(0) if chart_paths else None,
        })
    
    return {
        "title": "BC Healthcare Operations — Executive Briefing",
        "executive_summary": f"Analysis identified {len(insights)} key findings across hospital operations, staffing, and patient experience.",
        "sections": sections,
        "key_recommendations": [
            "Address staffing shortages in the hardest-hit health authorities.",
            "Investigate outlier hospitals to identify best practices for system-wide adoption.",
            "Monitor ER wait time trends monthly with automated alerting.",
        ],
        "generated_charts": chart_paths,
    }
