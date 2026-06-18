"""
Agent 1: Data Profiler
======================
First agent in the pipeline. Loads CSVs, detects schemas,
checks data quality, identifies join keys, and merges tables.

If data is invalid → sets data_valid=False → pipeline routes to error handler.
If data is valid → sets data_valid=True → pipeline continues to Insight Hunter.
"""

from datavoice.tools.data_tools import profile_data, merge_tables


def data_profiler_node(state: dict) -> dict:
    """
    LangGraph node: Profile and merge uploaded datasets.
    
    Reads: state["file_paths"]
    Writes: state["profile"], state["dataframes"], state["merged_df"],
            state["data_valid"], state["current_step"], state["error"]
    """
    print("🔍 [Data Profiler] Starting data profiling...")
    
    file_paths = state.get("file_paths", [])
    
    # --- Guard: No files provided ---
    if not file_paths:
        return {
            "data_valid": False,
            "error": "No files were uploaded. Please provide at least one CSV file.",
            "current_step": "error",
        }
    
    # --- Run profiling tool ---
    try:
        result = profile_data(file_paths)
    except Exception as e:
        return {
            "data_valid": False,
            "error": f"Failed to read files: {str(e)}",
            "current_step": "error",
        }
    
    tables = result["tables"]
    profiles = result["profiles"]
    quality_issues = result["quality_issues"]
    join_keys = result["join_keys"]
    tables_loaded = result["tables_loaded"]
    
    # --- Guard: No tables loaded ---
    if not tables:
        return {
            "data_valid": False,
            "error": "No valid CSV files could be loaded. Check file format.",
            "current_step": "error",
        }
    
    # --- Check for fatal quality issues ---
    fatal_issues = [q for q in quality_issues if "Failed to load" in q]
    if fatal_issues:
        return {
            "data_valid": False,
            "error": f"Critical data errors: {'; '.join(fatal_issues)}",
            "current_step": "error",
        }
    
    # --- Merge tables if multiple ---
    try:
        merged_df = merge_tables(tables, join_keys)
    except Exception as e:
        return {
            "data_valid": False,
            "error": f"Failed to merge tables: {str(e)}",
            "current_step": "error",
        }
    
    # --- Build profile summary ---
    total_rows = sum(p["num_rows"] for p in profiles.values())
    total_cols = sum(p["num_columns"] for p in profiles.values())
    
    profile = {
        "num_rows": total_rows,
        "num_columns": total_cols,
        "column_names": list(merged_df.columns),
        "column_types": {},
        "missing_values": {},
        "numeric_stats": {},
        "categorical_stats": {},
        "date_range": {},
        "quality_issues": quality_issues,
        "tables_loaded": tables_loaded,
        "join_keys": join_keys,
    }
    
    # Aggregate profile info from all tables
    for table_name, p in profiles.items():
        profile["column_types"].update(p.get("column_types", {}))
        profile["missing_values"].update(p.get("missing_values", {}))
        profile["numeric_stats"].update(p.get("numeric_stats", {}))
        profile["categorical_stats"].update(p.get("categorical_stats", {}))
        if p.get("date_range"):
            profile["date_range"] = p["date_range"]
    
    # --- Generate natural language summary ---
    summary_parts = [
        f"Loaded {len(tables_loaded)} dataset(s): {', '.join(tables_loaded)}.",
        f"Total: {total_rows} rows across {len(merged_df.columns)} columns.",
    ]
    
    if join_keys:
        summary_parts.append(f"Tables joined on: {', '.join(join_keys)}.")
        summary_parts.append(f"Merged dataset: {len(merged_df)} rows x {len(merged_df.columns)} columns.")
    
    if profile["date_range"]:
        summary_parts.append(
            f"Date range: {profile['date_range'].get('min_date', '?')} to {profile['date_range'].get('max_date', '?')}."
        )
    
    # Count hospitals if present
    for col in ["hospital_name", "hospital_id"]:
        if col in merged_df.columns:
            n = merged_df[col].nunique()
            summary_parts.append(f"Covers {n} hospitals.")
            break
    
    # Health authorities
    for col in ["health_authority"]:
        if col in merged_df.columns:
            authorities = merged_df[col].unique().tolist()
            summary_parts.append(f"Health authorities: {', '.join(authorities)}.")
    
    if quality_issues:
        summary_parts.append(f"⚠ {len(quality_issues)} quality issue(s) detected.")
    else:
        summary_parts.append("✓ No data quality issues found.")
    
    profile["summary"] = " ".join(summary_parts)
    
    print(f"✅ [Data Profiler] Complete. {profile['summary']}")
    
    return {
        "profile": profile,
        "dataframes": tables,
        "merged_df": merged_df,
        "data_valid": True,
        "current_step": "profiled",
    }
