"""
Agent 4: QA Validator
=====================
Sanity-checks the briefing before it reaches the human.
Catches hallucinated numbers, impossible values, and logical errors.

This is the safety net — if this agent flags issues, the pipeline
loops back to the Storyteller for corrections.
"""

import re
import json


def qa_validator_node(state: dict) -> dict:
    """
    LangGraph node: Validate the briefing for accuracy.
    
    Reads: state["briefing"], state["ranked_insights"], state["merged_df"]
    Writes: state["qa_result"], state["current_step"]
    """
    print("🔍 [QA Validator] Checking briefing for accuracy...")
    
    briefing = state.get("briefing", {})
    insights = state.get("ranked_insights", [])
    merged_df = state.get("merged_df")
    
    issues = []
    corrections = []
    
    # --- Check 1: Does the briefing have content? ---
    if not briefing.get("executive_summary"):
        issues.append("Briefing has no executive summary.")
    
    if not briefing.get("sections"):
        issues.append("Briefing has no content sections.")
    
    # --- Check 2: Validate numbers mentioned in the briefing ---
    briefing_text = json.dumps(briefing, default=str)
    
    # Extract percentages from briefing text
    percentages = re.findall(r'(\d+(?:\.\d+)?)\s*%', briefing_text)
    for pct in percentages:
        pct_val = float(pct)
        # Flag impossible percentages
        if pct_val > 500:
            issues.append(f"Suspicious percentage found: {pct}% — verify this is correct.")
    
    # --- Check 3: Verify insight claims against actual data ---
    if merged_df is not None:
        for insight in insights[:5]:
            data = insight.get("supporting_data", {})
            
            # Check trend values
            if insight.get("category") == "trend" and "metric" in data:
                metric = data["metric"]
                if metric in merged_df.columns:
                    actual_min = merged_df[metric].min()
                    actual_max = merged_df[metric].max()
                    
                    for key in ["from_value", "to_value", "value"]:
                        if key in data:
                            val = data[key]
                            if val < actual_min * 0.5 or val > actual_max * 1.5:
                                issues.append(
                                    f"Value {val} for {metric} seems outside plausible range "
                                    f"[{actual_min:.1f} - {actual_max:.1f}]."
                                )
            
            # Check outlier claims
            if insight.get("category") == "outlier" and "entity" in data:
                entity = data["entity"]
                entity_col = "hospital_name" if "hospital_name" in merged_df.columns else "hospital_id"
                if entity_col in merged_df.columns:
                    if entity not in merged_df[entity_col].values:
                        issues.append(f"Outlier entity '{entity}' not found in the dataset.")
    
    # --- Check 4: Verify recommendations exist ---
    if not briefing.get("key_recommendations"):
        issues.append("No recommendations provided. Add at least 3 actionable recommendations.")
    
    # --- Check 5: Check chart files exist ---
    for chart_path in briefing.get("generated_charts", []):
        import os
        if chart_path and not os.path.exists(chart_path):
            issues.append(f"Chart file missing: {chart_path}")
    
    # --- Determine result ---
    is_valid = len(issues) == 0
    confidence = max(0.5, 1.0 - (len(issues) * 0.15))
    
    qa_result = {
        "is_valid": is_valid,
        "issues_found": issues,
        "corrections_made": corrections,
        "confidence_score": round(confidence, 2),
    }
    
    if is_valid:
        print(f"✅ [QA Validator] Passed. Confidence: {confidence:.0%}")
    else:
        print(f"⚠️  [QA Validator] {len(issues)} issue(s) found:")
        for issue in issues:
            print(f"   - {issue}")
    
    return {
        "qa_result": qa_result,
        "current_step": "validated",
    }
