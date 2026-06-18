"""
DataVoice State Definition
==========================
This is the shared state that flows through all agents in the LangGraph pipeline.
Every agent reads from and writes to this state.
"""

from typing import TypedDict, Optional, Literal
from dataclasses import dataclass, field


class DataProfile(TypedDict, total=False):
    """Output of the Data Profiler agent."""
    num_rows: int
    num_columns: int
    column_names: list[str]
    column_types: dict[str, str]          # col_name -> "numeric" | "categorical" | "date" | "boolean"
    missing_values: dict[str, int]        # col_name -> count of nulls
    numeric_stats: dict[str, dict]        # col_name -> {mean, median, min, max, std}
    categorical_stats: dict[str, dict]    # col_name -> {unique_count, top_values}
    date_range: dict[str, str]            # {min_date, max_date}
    quality_issues: list[str]             # e.g. ["Column X has 15% missing values"]
    tables_loaded: list[str]              # which CSVs were loaded
    join_keys: list[str]                  # detected join columns


class Insight(TypedDict):
    """A single insight discovered by the Insight Hunter."""
    insight_id: str
    category: str                         # "trend" | "correlation" | "outlier" | "comparison" | "anomaly"
    title: str                            # e.g. "ER Wait Times Rose 20%"
    description: str                      # full natural language description
    severity: str                         # "high" | "medium" | "low"
    significance_score: float             # 0.0 - 1.0, used for ranking
    supporting_data: dict                 # numbers backing the insight
    affected_entities: list[str]          # e.g. ["Northern Health", "Fraser Health"]
    chart_type: str                       # "line" | "bar" | "scatter" | "heatmap" | "none"


class Briefing(TypedDict, total=False):
    """Output of the Storyteller agent."""
    title: str
    executive_summary: str
    sections: list[dict]                  # [{heading, body, chart_path}]
    key_recommendations: list[str]
    generated_charts: list[str]           # file paths to chart images


class QAResult(TypedDict, total=False):
    """Output of the QA Validator."""
    is_valid: bool
    issues_found: list[str]
    corrections_made: list[str]
    confidence_score: float               # 0.0 - 1.0


class AgentState(TypedDict, total=False):
    """
    The main state object passed through the LangGraph pipeline.
    
    This is the single source of truth. Every agent reads what it needs
    and writes its output back here.
    """
    # --- Input ---
    file_paths: list[str]                 # paths to uploaded CSV files
    
    # --- Data Layer (shared across all agents + voice Q&A) ---
    dataframes: dict                      # table_name -> pandas DataFrame (not serialized)
    merged_df: object                     # the joined dataframe for analysis
    
    # --- Pipeline Outputs ---
    profile: DataProfile                  # from Data Profiler
    insights: list[Insight]               # from Insight Hunter
    ranked_insights: list[Insight]        # top insights sorted by significance
    briefing: Briefing                    # from Storyteller
    qa_result: QAResult                   # from QA Validator
    
    # --- Control Flow ---
    current_step: str                     # tracks where we are in the pipeline
    error: Optional[str]                  # error message if something breaks
    data_valid: bool                      # gate: did profiler approve the data?
    
    # --- Human Review ---
    human_decision: Optional[str]         # "approve" | "edit" | "dig_deeper"
    human_feedback: Optional[str]         # free text from the user
    
    # --- Voice Q&A ---
    voice_query: Optional[str]            # transcribed voice question
    voice_response: Optional[str]         # agent's spoken response
    voice_history: list[dict]             # [{query, response}] for context
    
    # --- Metadata ---
    run_id: Optional[str]
    start_time: Optional[str]
    messages: list                        # LangChain message history
