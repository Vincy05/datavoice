"""
Agent 2: Insight Hunter
=======================
Takes the profiled + merged data and runs multiple analysis types
to discover trends, correlations, outliers, and comparisons.

Uses the LLM to interpret raw statistical findings into
human-readable insights with significance scores.
"""

from langchain_core.messages import HumanMessage, SystemMessage
from datavoice.tools.data_tools import run_statistical_analysis
import json


INSIGHT_SYSTEM_PROMPT = """You are a healthcare data analyst specializing in BC hospital operations.

You will receive raw statistical findings from an analysis of BC healthcare data 
covering hospital operations, staffing, and patient experience.

Your job is to:
1. Interpret each finding in healthcare context
2. Assign a significance_score (0.0-1.0) based on:
   - Size of the effect (bigger changes = higher score)
   - Relevance to healthcare stakeholders (patient impact, cost impact)
   - Actionability (can someone do something about this?)
3. Write a clear, concise title and description
4. Suggest the best chart type to visualize it
5. Categorize it: trend, correlation, outlier, comparison, or anomaly

Respond ONLY with a valid JSON array of insight objects. No other text.
Each insight must have:
{
    "insight_id": "INS-001",
    "category": "trend|correlation|outlier|comparison|anomaly",
    "title": "Short headline",
    "description": "2-3 sentence explanation a hospital executive would understand",
    "severity": "high|medium|low",
    "significance_score": 0.0-1.0,
    "supporting_data": {},
    "affected_entities": ["list of health authorities or hospitals"],
    "chart_type": "line|bar|scatter|heatmap|none"
}
"""


def insight_hunter_node(state: dict) -> dict:
    """
    LangGraph node: Discover insights from the merged dataset.
    
    Reads: state["merged_df"], state["profile"]
    Writes: state["insights"], state["current_step"], state["error"]
    """
    print("🔎 [Insight Hunter] Analyzing data for patterns...")
    
    merged_df = state.get("merged_df")
    profile = state.get("profile", {})
    
    if merged_df is None:
        return {
            "error": "No merged data available for analysis.",
            "current_step": "error",
        }
    
    # --- Run statistical analysis tool ---
    try:
        raw_findings = run_statistical_analysis(merged_df, profile)
    except Exception as e:
        return {
            "error": f"Statistical analysis failed: {str(e)}",
            "current_step": "error",
        }
    
    if not raw_findings:
        return {
            "insights": [],
            "ranked_insights": [],
            "error": "No significant patterns found in the data. The data may be too uniform or too small.",
            "current_step": "no_insights",
        }
    
    print(f"   Found {len(raw_findings)} raw findings. Interpreting with LLM...")
    
    # --- Use LLM to interpret findings ---
    # Limit findings to top 30 to avoid token overflow
    top_findings = sorted(
        raw_findings,
        key=lambda f: abs(f.get("pct_change", 0) or f.get("gap_pct", 0) or f.get("r_value", 0) or f.get("z_score", 0)),
        reverse=True,
    )[:30]
    
    # Build context for the LLM
    context_parts = [
        f"Dataset covers: {profile.get('summary', 'BC healthcare operations data')}",
        f"\nRaw statistical findings ({len(top_findings)} items):",
        json.dumps(top_findings, indent=2, default=str),
    ]
    
    from datavoice.utils.llm import get_llm
    llm = get_llm()
    
    try:
        messages = [
            SystemMessage(content=INSIGHT_SYSTEM_PROMPT),
            HumanMessage(content="\n".join(context_parts)),
        ]
        response = llm.invoke(messages)
        
        # Parse LLM response
        response_text = response.content.strip()
        # Handle markdown code blocks
        if response_text.startswith("```"):
            response_text = response_text.split("```")[1]
            if response_text.startswith("json"):
                response_text = response_text[4:]
        
        insights = json.loads(response_text)
        
    except json.JSONDecodeError:
        # Fallback: create insights directly from raw findings
        print("   ⚠ LLM response parsing failed. Using rule-based fallback.")
        insights = _fallback_interpret(top_findings)
    except Exception as e:
        print(f"   ⚠ LLM call failed: {e}. Using rule-based fallback.")
        insights = _fallback_interpret(top_findings)
    
    # --- Rank insights by significance ---
    ranked = sorted(insights, key=lambda x: x.get("significance_score", 0), reverse=True)
    top_insights = ranked[:8]  # Keep top 8 for the briefing
    
    print(f"✅ [Insight Hunter] Complete. {len(top_insights)} key insights ranked.")
    for i, ins in enumerate(top_insights[:5]):
        print(f"   {i+1}. [{ins.get('severity','?').upper()}] {ins.get('title','Untitled')}")
    
    return {
        "insights": insights,
        "ranked_insights": top_insights,
        "current_step": "insights_found",
    }


def _fallback_interpret(findings: list) -> list:
    """
    Rule-based fallback if LLM fails.
    Converts raw findings into structured insights without LLM.
    """
    insights = []
    
    for i, f in enumerate(findings[:15]):
        f_type = f.get("type", "unknown")
        
        if f_type == "trend":
            metric = f["metric"].replace("_", " ").title()
            direction = f["direction"]
            pct = abs(f["pct_change"])
            severity = "high" if pct > 20 else "medium" if pct > 10 else "low"
            insights.append({
                "insight_id": f"INS-{i+1:03d}",
                "category": "trend",
                "title": f"{metric} {'Increased' if direction == 'up' else 'Decreased'} {pct:.0f}%",
                "description": f"{metric} changed by {f['pct_change']}% from {f['from_value']} to {f['to_value']} over {f['period']}.",
                "severity": severity,
                "significance_score": min(pct / 30, 1.0),
                "supporting_data": f,
                "affected_entities": [],
                "chart_type": "line",
            })
        
        elif f_type == "comparison":
            metric = f["metric"].replace("_", " ").title()
            severity = "high" if f["gap_pct"] > 50 else "medium"
            insights.append({
                "insight_id": f"INS-{i+1:03d}",
                "category": "comparison",
                "title": f"{metric} Gap: {f['best']} vs {f['worst']}",
                "description": f"{f['best']} leads with {f['best_value']} while {f['worst']} trails at {f['worst_value']} ({f['gap_pct']:.0f}% gap) when grouped by {f['group_by']}.",
                "severity": severity,
                "significance_score": min(f["gap_pct"] / 60, 1.0),
                "supporting_data": f,
                "affected_entities": [f["best"], f["worst"]],
                "chart_type": "bar",
            })
        
        elif f_type == "correlation":
            m1 = f["metric_1"].replace("_", " ").title()
            m2 = f["metric_2"].replace("_", " ").title()
            insights.append({
                "insight_id": f"INS-{i+1:03d}",
                "category": "correlation",
                "title": f"{f['strength'].title()} {f['direction'].title()} Link: {m1} ↔ {m2}",
                "description": f"{m1} and {m2} show a {f['strength']} {f['direction']} correlation (r={f['r_value']}).",
                "severity": "high" if abs(f["r_value"]) > 0.7 else "medium",
                "significance_score": abs(f["r_value"]),
                "supporting_data": f,
                "affected_entities": [],
                "chart_type": "scatter",
            })
        
        elif f_type == "outlier":
            insights.append({
                "insight_id": f"INS-{i+1:03d}",
                "category": "outlier",
                "title": f"Outlier: {f['entity']} — {f['metric'].replace('_',' ').title()}",
                "description": f"{f['entity']} has a {f['metric'].replace('_',' ')} of {f['value']} vs the average of {f['overall_mean']} (z-score: {f['z_score']}).",
                "severity": "high" if abs(f["z_score"]) > 2 else "medium",
                "significance_score": min(abs(f["z_score"]) / 3, 1.0),
                "supporting_data": f,
                "affected_entities": [f["entity"]],
                "chart_type": "bar",
            })
    
    return insights
