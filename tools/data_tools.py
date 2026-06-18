"""
DataVoice Tools
===============
These are the tools that agents call to interact with data.
Each tool is a pure function: data in, result out.

Tools are categorized as:
  READ:  profile_data, run_statistical_analysis, detect_outliers, compute_correlations
  WRITE: generate_chart, export_briefing
"""

import pandas as pd
import numpy as np
from typing import Optional
import os
import json


# ============================================================
# TOOL 1: DATA PROFILER (READ)
# ============================================================
def profile_data(file_paths: list[str]) -> dict:
    """
    Load CSV files, detect schemas, check quality, identify join keys.
    
    This is the first tool called. It answers:
    - What data do we have?
    - What's the quality like?
    - How do the tables connect?
    """
    tables = {}
    profiles = {}
    quality_issues = []
    
    for path in file_paths:
        try:
            df = pd.read_csv(path)
            table_name = os.path.basename(path).replace('.csv', '')
            tables[table_name] = df
            
            # Column type detection
            col_types = {}
            for col in df.columns:
                if pd.api.types.is_numeric_dtype(df[col]):
                    col_types[col] = "numeric"
                elif pd.api.types.is_bool_dtype(df[col]):
                    col_types[col] = "boolean"
                elif "date" in col.lower() or "period" in col.lower() or "month" in col.lower():
                    col_types[col] = "date"
                else:
                    col_types[col] = "categorical"
            
            # Missing values
            missing = {col: int(count) for col, count in df.isnull().sum().items() if count > 0}
            
            # Quality flags
            for col, count in missing.items():
                pct = count / len(df) * 100
                if pct > 5:
                    quality_issues.append(f"{table_name}.{col} has {pct:.1f}% missing values ({count} rows)")
            
            # Numeric stats
            numeric_stats = {}
            for col in df.select_dtypes(include=[np.number]).columns:
                numeric_stats[col] = {
                    "mean": round(float(df[col].mean()), 2),
                    "median": round(float(df[col].median()), 2),
                    "min": round(float(df[col].min()), 2),
                    "max": round(float(df[col].max()), 2),
                    "std": round(float(df[col].std()), 2),
                }
            
            # Categorical stats
            cat_stats = {}
            for col in df.select_dtypes(include=["object"]).columns:
                cat_stats[col] = {
                    "unique_count": int(df[col].nunique()),
                    "top_values": df[col].value_counts().head(5).to_dict(),
                }
            
            # Date range
            date_range = {}
            for col in df.columns:
                if col_types.get(col) == "date":
                    sorted_vals = sorted(df[col].dropna().unique())
                    if sorted_vals:
                        date_range = {"min_date": str(sorted_vals[0]), "max_date": str(sorted_vals[-1])}
            
            profiles[table_name] = {
                "num_rows": len(df),
                "num_columns": len(df.columns),
                "column_names": list(df.columns),
                "column_types": col_types,
                "missing_values": missing,
                "numeric_stats": numeric_stats,
                "categorical_stats": cat_stats,
                "date_range": date_range,
            }
            
        except Exception as e:
            quality_issues.append(f"Failed to load {path}: {str(e)}")
    
    # Detect join keys (columns that appear in multiple tables)
    all_columns = {}
    for table_name, profile in profiles.items():
        for col in profile["column_names"]:
            if col not in all_columns:
                all_columns[col] = []
            all_columns[col].append(table_name)
    
    join_keys = [col for col, tbls in all_columns.items() if len(tbls) > 1]
    
    return {
        "tables": tables,
        "profiles": profiles,
        "quality_issues": quality_issues,
        "join_keys": join_keys,
        "tables_loaded": list(tables.keys()),
    }


# ============================================================
# TOOL 2: MERGE TABLES (READ)
# ============================================================
def merge_tables(tables: dict, join_keys: list[str]) -> pd.DataFrame:
    """
    Join multiple tables on shared keys.
    For BC healthcare: hospital_id + reporting_period.
    """
    if len(tables) <= 1:
        return list(tables.values())[0]
    
    table_list = list(tables.values())
    merged = table_list[0]
    
    for df in table_list[1:]:
        # Find common columns to join on
        common_cols = [c for c in join_keys if c in merged.columns and c in df.columns]
        if common_cols:
            merged = merged.merge(df, on=common_cols, how="outer")
        else:
            # If no common columns, skip this table
            continue
    
    return merged


# ============================================================
# TOOL 3: STATISTICAL ANALYSIS (READ)
# ============================================================
def run_statistical_analysis(df: pd.DataFrame, profile: dict) -> list[dict]:
    """
    Run multiple analysis types to discover insights.
    Returns a list of raw findings for the Insight Hunter to interpret.
    """
    findings = []
    
    date_col = None
    for col in df.columns:
        if "period" in col.lower() or "date" in col.lower() or "month" in col.lower():
            date_col = col
            break
    
    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    categorical_cols = df.select_dtypes(include=["object"]).columns.tolist()
    
    # --- Analysis 1: Year-over-Year Trends ---
    if date_col:
        df_copy = df.copy()
        df_copy["_year"] = df_copy[date_col].astype(str).str[:4]
        years = sorted(df_copy["_year"].unique())
        
        if len(years) >= 2:
            for col in numeric_cols:
                if col == date_col or col.endswith("_id"):
                    continue
                yearly_means = df_copy.groupby("_year")[col].mean()
                if len(yearly_means) >= 2:
                    first_year = yearly_means.iloc[0]
                    last_year = yearly_means.iloc[-1]
                    if first_year != 0:
                        pct_change = ((last_year - first_year) / abs(first_year)) * 100
                        if abs(pct_change) > 10:  # only report >10% changes
                            findings.append({
                                "type": "trend",
                                "metric": col,
                                "direction": "up" if pct_change > 0 else "down",
                                "pct_change": round(pct_change, 1),
                                "from_value": round(first_year, 2),
                                "to_value": round(last_year, 2),
                                "period": f"{years[0]} to {years[-1]}",
                            })
    
    # --- Analysis 2: Group Comparisons ---
    # Skip size-related metrics when grouping by facility_size
    size_related_metrics = {"bed_count", "registered_nurses", "licensed_practical_nurses",
                            "physicians", "allied_health_professionals", "total_staff",
                            "budgeted_positions", "ed_visits", "surgical_cases_completed",
                            "surgical_cases_waiting", "vacant_positions", "agency_travel_nurses",
                            "agency_nurse_cost_monthly", "patient_safety_incidents"}
    
    group_cols = [c for c in categorical_cols if c not in [date_col] 
                  and df[c].nunique() <= 10 and df[c].nunique() >= 2
                  and not c.endswith("_id") and not c.endswith("_name")]
    
    for group_col in group_cols:
        for metric_col in numeric_cols:
            if metric_col.endswith("_id"):
                continue
            # Skip trivial comparisons
            if group_col == "facility_size" and metric_col in size_related_metrics:
                continue
            group_means = df.groupby(group_col)[metric_col].mean()
            if len(group_means) >= 2:
                max_group = group_means.idxmax()
                min_group = group_means.idxmin()
                max_val = group_means.max()
                min_val = group_means.min()
                if min_val != 0:
                    gap_pct = ((max_val - min_val) / abs(min_val)) * 100
                    if gap_pct > 20:  # only report >20% gaps
                        findings.append({
                            "type": "comparison",
                            "group_by": group_col,
                            "metric": metric_col,
                            "best": str(max_group),
                            "worst": str(min_group),
                            "best_value": round(max_val, 2),
                            "worst_value": round(min_val, 2),
                            "gap_pct": round(gap_pct, 1),
                        })
    
    # --- Analysis 3: Correlations ---
    # Filter out trivially related column pairs
    trivial_groups = [
        {"registered_nurses", "licensed_practical_nurses", "physicians", 
         "allied_health_professionals", "total_staff", "budgeted_positions",
         "vacant_positions", "agency_travel_nurses"},
        {"bed_count", "ed_visits", "surgical_cases_completed", "surgical_cases_waiting"},
    ]
    
    def is_trivial_pair(c1, c2):
        if c1 in c2 or c2 in c1:
            return True
        for group in trivial_groups:
            if c1 in group and c2 in group:
                return True
        return False
    
    if len(numeric_cols) >= 2:
        corr_matrix = df[numeric_cols].corr()
        for i, col1 in enumerate(numeric_cols):
            for j, col2 in enumerate(numeric_cols):
                if i >= j:
                    continue
                r = corr_matrix.loc[col1, col2]
                if abs(r) > 0.5 and not pd.isna(r):
                    if not is_trivial_pair(col1, col2):
                        findings.append({
                            "type": "correlation",
                            "metric_1": col1,
                            "metric_2": col2,
                            "r_value": round(r, 3),
                            "direction": "positive" if r > 0 else "negative",
                            "strength": "strong" if abs(r) > 0.7 else "moderate",
                        })
    
    # --- Analysis 4: Outlier Detection (by entity) ---
    # Focus on performance metrics, not size metrics
    size_metrics = {"bed_count", "registered_nurses", "licensed_practical_nurses",
                    "physicians", "allied_health_professionals", "total_staff",
                    "budgeted_positions", "ed_visits", "surgical_cases_completed",
                    "surgical_cases_waiting", "patient_safety_incidents"}
    
    entity_col = None
    for c in ["hospital_name", "hospital_id"]:
        if c in df.columns:
            entity_col = c
            break
    
    if entity_col:
        for metric_col in numeric_cols:
            if metric_col.endswith("_id") or metric_col in size_metrics:
                continue
            entity_means = df.groupby(entity_col)[metric_col].mean()
            overall_mean = entity_means.mean()
            overall_std = entity_means.std()
            
            if overall_std > 0:
                z_scores = (entity_means - overall_mean) / overall_std
                outliers = z_scores[z_scores.abs() > 1.5]
                for entity, z in outliers.items():
                    findings.append({
                        "type": "outlier",
                        "entity": str(entity),
                        "metric": metric_col,
                        "value": round(entity_means[entity], 2),
                        "overall_mean": round(overall_mean, 2),
                        "z_score": round(z, 2),
                        "direction": "above" if z > 0 else "below",
                    })
    
    return findings


# ============================================================
# TOOL 4: GENERATE CHART (WRITE)
# ============================================================
def generate_chart(
    df: pd.DataFrame,
    chart_type: str,
    x_col: str,
    y_col: str,
    group_col: Optional[str] = None,
    title: str = "Chart",
    output_dir: str = "datavoice/outputs",
) -> str:
    """
    Generate a chart and save as PNG.
    Returns the file path to the saved chart.
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    
    os.makedirs(output_dir, exist_ok=True)
    fig, ax = plt.subplots(figsize=(10, 6))
    
    try:
        if chart_type == "line":
            if group_col and group_col in df.columns:
                for group in df[group_col].unique():
                    subset = df[df[group_col] == group]
                    grouped = subset.groupby(x_col)[y_col].mean()
                    ax.plot(grouped.index, grouped.values, label=str(group), marker="o", markersize=3)
                ax.legend(fontsize=8, loc="best")
            else:
                grouped = df.groupby(x_col)[y_col].mean()
                ax.plot(grouped.index, grouped.values, marker="o", markersize=3)
            plt.xticks(rotation=45, ha="right", fontsize=7)
        
        elif chart_type == "bar":
            if group_col and group_col in df.columns:
                pivot = df.groupby(group_col)[y_col].mean().sort_values(ascending=False)
                pivot.plot(kind="bar", ax=ax)
            else:
                grouped = df.groupby(x_col)[y_col].mean().sort_values(ascending=False)
                grouped.plot(kind="bar", ax=ax)
            plt.xticks(rotation=45, ha="right", fontsize=8)
        
        elif chart_type == "scatter":
            ax.scatter(df[x_col], df[y_col], alpha=0.4, s=20)
            # Add trend line
            z = np.polyfit(df[x_col].dropna(), df[y_col].dropna(), 1)
            p = np.poly1d(z)
            x_range = np.linspace(df[x_col].min(), df[x_col].max(), 100)
            ax.plot(x_range, p(x_range), "r--", alpha=0.8, label=f"Trend (r={np.corrcoef(df[x_col].dropna(), df[y_col].dropna())[0,1]:.2f})")
            ax.legend()
        
        elif chart_type == "heatmap":
            pivot = df.pivot_table(values=y_col, index=group_col, columns=x_col, aggfunc="mean")
            im = ax.imshow(pivot.values, cmap="RdYlGn_r", aspect="auto")
            ax.set_xticks(range(len(pivot.columns)))
            ax.set_xticklabels(pivot.columns, rotation=45, ha="right", fontsize=7)
            ax.set_yticks(range(len(pivot.index)))
            ax.set_yticklabels(pivot.index, fontsize=8)
            plt.colorbar(im, ax=ax)
        
        ax.set_title(title, fontsize=13, fontweight="bold")
        ax.set_xlabel(x_col.replace("_", " ").title(), fontsize=10)
        ax.set_ylabel(y_col.replace("_", " ").title(), fontsize=10)
        
        plt.tight_layout()
        
        # Save
        safe_title = title.lower().replace(" ", "_").replace("/", "_")[:50]
        filepath = os.path.join(output_dir, f"{safe_title}.png")
        plt.savefig(filepath, dpi=150, bbox_inches="tight")
        plt.close(fig)
        
        return filepath
    
    except Exception as e:
        plt.close(fig)
        return f"ERROR: Chart generation failed - {str(e)}"


# ============================================================
# TOOL 5: EXPORT BRIEFING (WRITE)
# ============================================================
def export_briefing(briefing: dict, output_dir: str = "datavoice/outputs") -> str:
    """
    Export the narrative briefing as a markdown file.
    Returns the file path.
    """
    os.makedirs(output_dir, exist_ok=True)
    filepath = os.path.join(output_dir, "executive_briefing.md")
    
    lines = []
    lines.append(f"# {briefing.get('title', 'Healthcare Operations Briefing')}\n")
    lines.append(f"## Executive Summary\n")
    lines.append(f"{briefing.get('executive_summary', '')}\n")
    
    for section in briefing.get("sections", []):
        lines.append(f"## {section.get('heading', '')}\n")
        lines.append(f"{section.get('body', '')}\n")
        if section.get("chart_path"):
            lines.append(f"![Chart]({section['chart_path']})\n")
    
    if briefing.get("key_recommendations"):
        lines.append("## Key Recommendations\n")
        for rec in briefing["key_recommendations"]:
            lines.append(f"- {rec}")
        lines.append("")
    
    with open(filepath, "w") as f:
        f.write("\n".join(lines))
    
    return filepath
