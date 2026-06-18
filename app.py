"""
DataVoice — Streamlit Frontend
===============================
Upload CSVs → Auto-generate briefing → Review → Voice Q&A

Run: streamlit run app.py
"""

import streamlit as st
import os
import io
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '.env'))
import sys
import tempfile

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from datavoice.graph import build_graph

st.set_page_config(page_title="DataVoice — Healthcare BI Agent", layout="wide", page_icon="🏥")


def export_to_word(briefing, output_path="datavoice/outputs/executive_briefing.docx"):
    """Export briefing as a Word document."""
    from docx import Document
    from docx.shared import Pt, Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    
    doc = Document()
    
    # Title
    title = doc.add_heading(briefing.get("title", "Healthcare Operations Briefing"), level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    # Executive Summary
    doc.add_heading("Executive Summary", level=1)
    doc.add_paragraph(briefing.get("executive_summary", ""))
    
    # Sections
    for section in briefing.get("sections", []):
        doc.add_heading(section.get("heading", ""), level=1)
        doc.add_paragraph(section.get("body", ""))
    
    # Recommendations
    if briefing.get("key_recommendations"):
        doc.add_heading("Key Recommendations", level=1)
        for rec in briefing["key_recommendations"]:
            doc.add_paragraph(rec, style="List Bullet")
    
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    doc.save(output_path)
    return output_path


def export_to_excel(state, output_path="datavoice/outputs/insights_data.xlsx"):
    """Export insights and key data to Excel."""
    import pandas as pd
    
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        # Sheet 1: Top Insights
        insights = state.get("ranked_insights", [])
        if insights:
            insights_df = pd.DataFrame([{
                "Rank": i+1,
                "Title": ins.get("title", ""),
                "Category": ins.get("category", ""),
                "Severity": ins.get("severity", ""),
                "Score": ins.get("significance_score", 0),
                "Description": ins.get("description", ""),
            } for i, ins in enumerate(insights)])
            insights_df.to_excel(writer, sheet_name="Key Insights", index=False)
        
        # Sheet 2: Hospital Summary
        merged_df = state.get("merged_df")
        if merged_df is not None:
            for col in ["hospital_name", "health_authority"]:
                if col in merged_df.columns:
                    numeric_cols = merged_df.select_dtypes(include=["number"]).columns
                    summary = merged_df.groupby(col)[numeric_cols].mean().round(2)
                    sheet_name = "By Hospital" if col == "hospital_name" else "By Health Authority"
                    summary.to_excel(writer, sheet_name=sheet_name)
        
        # Sheet 3: Q&A History
        voice_history = state.get("voice_history", [])
        if voice_history:
            qa_df = pd.DataFrame(voice_history)
            qa_df.to_excel(writer, sheet_name="Q&A History", index=False)
    
    return output_path


def export_to_word(briefing, output_path="datavoice/outputs/executive_briefing.docx"):
    """Export briefing as a Word document."""
    from docx import Document
    from docx.shared import Pt, Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    
    doc = Document()
    
    # Title
    title = doc.add_heading(briefing.get("title", "Healthcare Operations Briefing"), level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    # Executive Summary
    doc.add_heading("Executive Summary", level=1)
    doc.add_paragraph(briefing.get("executive_summary", ""))
    
    # Sections
    for section in briefing.get("sections", []):
        doc.add_heading(section.get("heading", ""), level=1)
        doc.add_paragraph(section.get("body", ""))
    
    # Recommendations
    if briefing.get("key_recommendations"):
        doc.add_heading("Key Recommendations", level=1)
        for rec in briefing["key_recommendations"]:
            doc.add_paragraph(rec, style="List Bullet")
    
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    doc.save(output_path)
    return output_path


def export_to_excel(state, output_path="datavoice/outputs/insights_data.xlsx"):
    """Export insights and key data to Excel."""
    import pandas as pd
    
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        # Sheet 1: Top Insights
        insights = state.get("ranked_insights", [])
        if insights:
            insights_df = pd.DataFrame([{
                "Rank": i+1,
                "Title": ins.get("title", ""),
                "Category": ins.get("category", ""),
                "Severity": ins.get("severity", ""),
                "Score": ins.get("significance_score", 0),
                "Description": ins.get("description", ""),
            } for i, ins in enumerate(insights)])
            insights_df.to_excel(writer, sheet_name="Key Insights", index=False)
        
        # Sheet 2: Hospital Summary
        merged_df = state.get("merged_df")
        if merged_df is not None:
            for col in ["hospital_name", "health_authority"]:
                if col in merged_df.columns:
                    numeric_cols = merged_df.select_dtypes(include=["number"]).columns
                    summary = merged_df.groupby(col)[numeric_cols].mean().round(2)
                    sheet_name = "By Hospital" if col == "hospital_name" else "By Health Authority"
                    summary.to_excel(writer, sheet_name=sheet_name)
        
        # Sheet 3: Q&A History
        voice_history = state.get("voice_history", [])
        if voice_history:
            qa_df = pd.DataFrame(voice_history)
            qa_df.to_excel(writer, sheet_name="Q&A History", index=False)
    
    return output_path


def text_to_speech(text_input):
    """Convert agent response to spoken audio using ElevenLabs."""
    try:
        from elevenlabs import ElevenLabs
        api_key = os.getenv("ELEVENLABS_API_KEY")
        if not api_key:
            return None
        client = ElevenLabs(api_key=api_key)
        audio = client.text_to_speech.convert(
            text=text_input,
            voice_id="JBFqnCBsd6RMkjVDRZzb",
            model_id="eleven_monolingual_v1",
        )
        audio_bytes = b""
        for chunk in audio:
            audio_bytes += chunk
        return audio_bytes
    except Exception as e:
        print(f"Voice error: {e}")
        return None


def main():
    st.title("🏥 DataVoice")
    st.markdown("**Upload healthcare data → Get an executive briefing → Ask follow-up questions by voice**")
    
    # --- Initialize session state ---
    if "pipeline_state" not in st.session_state:
        st.session_state.pipeline_state = None
    if "graph" not in st.session_state:
        st.session_state.graph = None
    if "step" not in st.session_state:
        st.session_state.step = "upload"
    if "voice_history" not in st.session_state:
        st.session_state.voice_history = []
    
    # --- Sidebar ---
    with st.sidebar:
        st.header("⚙️ Configuration")
        
        nebius_key = st.text_input("Nebius API Key", type="password", 
                                    value=os.getenv("NEBIUS_API_KEY", ""))
        if nebius_key:
            os.environ["NEBIUS_API_KEY"] = nebius_key
        
        provider = st.selectbox("LLM Provider", ["nebius", "openai", "anthropic"])
        os.environ["LLM_PROVIDER"] = provider
        
        st.divider()
        st.markdown("### 📊 Sample Data")
        st.markdown("""
        Upload these 3 CSV files:
        1. `bc_hospital_operations.csv`
        2. `bc_hospital_staffing.csv`  
        3. `bc_patient_experience.csv`
        """)
        
        st.divider()
        st.markdown("### 🎙️ Voice Q&A")
        st.markdown("After the briefing is generated, ask follow-up questions by typing (voice integration via ElevenLabs).")
    
    # --- Step 1: Upload ---
    if st.session_state.step == "upload":
        _render_upload_step()
    
    # --- Step 2: Processing ---
    elif st.session_state.step == "processing":
        _render_processing_step()
    
    # --- Step 3: Review ---
    elif st.session_state.step == "review":
        _render_review_step()
    
    # --- Step 4: Voice Q&A ---
    elif st.session_state.step == "voice_qa":
        _render_voice_qa_step()
    
    # --- Error ---
    elif st.session_state.step == "error":
        _render_error_step()


def _render_upload_step():
    """File upload interface."""
    st.header("📁 Step 1: Upload Your Data")
    
    uploaded_files = st.file_uploader(
        "Upload CSV files (operations, staffing, patient experience)",
        type=["csv"],
        accept_multiple_files=True,
    )
    
    if uploaded_files and st.button("🚀 Analyze Data", type="primary"):
        # Save uploaded files to temp directory
        temp_dir = tempfile.mkdtemp()
        file_paths = []
        for f in uploaded_files:
            path = os.path.join(temp_dir, f.name)
            with open(path, "wb") as out:
                out.write(f.getbuffer())
            file_paths.append(path)
        
        st.session_state.file_paths = file_paths
        st.session_state.step = "processing"
        st.rerun()


def _render_processing_step():
    """Run the pipeline and show progress."""
    st.header("⚙️ Step 2: Analyzing...")
    
    progress = st.progress(0)
    status = st.empty()
    
    file_paths = st.session_state.file_paths
    graph = build_graph()
    st.session_state.graph = graph
    
    initial_state = {
        "file_paths": file_paths,
        "voice_history": [],
        "messages": [],
    }
    config = {"configurable": {"thread_id": "streamlit-session"}}
    
    # Run pipeline
    status.text("🔍 Profiling data...")
    progress.progress(20)
    
    try:
        # This runs until the human_review interrupt
        result = graph.invoke(initial_state, config)
        st.session_state.pipeline_state = result
        
        if result.get("current_step") == "error":
            st.session_state.step = "error"
        else:
            progress.progress(100)
            status.text("✅ Briefing ready for review!")
            st.session_state.step = "review"
        
        st.rerun()
        
    except Exception as e:
        st.error(f"Pipeline failed: {str(e)}")
        st.session_state.step = "error"
        st.session_state.pipeline_state = {"error": str(e)}
        st.rerun()


def _render_review_step():
    """Show the briefing for human review."""
    st.header("📋 Step 3: Review Briefing")
    
    state = st.session_state.pipeline_state
    briefing = state.get("briefing", {})
    qa = state.get("qa_result", {})
    insights = state.get("ranked_insights", [])
    profile = state.get("profile", {})
    
    # --- Data Profile Summary ---
    with st.expander("📊 Data Profile", expanded=False):
        st.markdown(profile.get("summary", "No profile available."))
        if profile.get("quality_issues"):
            for issue in profile["quality_issues"]:
                st.warning(issue)
    
    # --- QA Status ---
    col1, col2 = st.columns(2)
    with col1:
        confidence = qa.get("confidence_score", 0)
        st.metric("QA Confidence", f"{confidence:.0%}")
    with col2:
        st.metric("Insights Found", len(insights))
    
    if qa.get("issues_found"):
        for issue in qa["issues_found"]:
            st.warning(f"⚠️ {issue}")
    
    # --- Executive Briefing ---
    st.subheader(briefing.get("title", "Healthcare Operations Briefing"))
    st.markdown(f"**{briefing.get('executive_summary', '')}**")
    
    for section in briefing.get("sections", []):
        st.markdown(f"### {section.get('heading', '')}")
        st.markdown(section.get("body", ""))
        if section.get("chart_path") and os.path.exists(section["chart_path"]):
            st.image(section["chart_path"])
    
    # --- Charts ---
    charts = briefing.get("generated_charts", [])
    if charts:
        st.subheader("📈 Generated Charts")
        cols = st.columns(min(len(charts), 3))
        for i, chart_path in enumerate(charts):
            if os.path.exists(chart_path):
                with cols[i % 3]:
                    st.image(chart_path)
    
    # --- Recommendations ---
    if briefing.get("key_recommendations"):
        st.subheader("💡 Recommendations")
        for rec in briefing["key_recommendations"]:
            st.markdown(f"- {rec}")
    
    # --- Human Decision ---
    st.divider()
    st.subheader("Your Decision")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if st.button("✅ Approve & Export", type="primary"):
            briefing = state.get('briefing', {})
            word_path = export_to_word(briefing)
            excel_path = export_to_excel(state)
            st.success('Briefing approved and exported!')
            st.balloons()
            with open(word_path, 'rb') as f:
                st.download_button('Download Word Report', f.read(), 'executive_briefing.docx')
            with open(excel_path, 'rb') as f:
                st.download_button('Download Excel Data', f.read(), 'insights_data.xlsx')
    
    with col2:
        if st.button("🎙️ Ask Follow-up Questions"):
            st.session_state.step = "voice_qa"
            st.rerun()
    
    with col3:
        if st.button("✏️ Request Changes"):
            st.session_state.step = "processing"
            st.rerun()


def _render_voice_qa_step():
    """Voice Q&A interface."""
    st.header("🎙️ Step 4: Ask Your Data")
    
    state = st.session_state.pipeline_state
    briefing = state.get("briefing", {})
    with st.expander("📋 Briefing Summary"):
        st.markdown(briefing.get("executive_summary", ""))
    
    # Show conversation history
    for exchange in st.session_state.voice_history:
        st.chat_message("user").write(exchange["query"])
        st.chat_message("assistant").write(exchange["response"])
    
    # Example questions
    st.markdown("**Try asking:**")
    example_cols = st.columns(3)
    examples = [
        "Which hospitals are the outliers?",
        "What drives patient satisfaction?",
        "Show regional trends",
    ]
    for i, ex in enumerate(examples):
        with example_cols[i]:
            if st.button(ex, key=f"ex_{i}"):
                st.session_state.pending_query = ex
                st.rerun()
    
    # Text input
    pending = st.session_state.pop("pending_query", None)
    query = pending or st.chat_input("Type your question (or use voice)")
    
    if query:
        st.chat_message("user").write(query)
        
        with st.chat_message("assistant"):
            with st.spinner("Analyzing..."):
                from datavoice.agents.voice_qa import voice_qa_node
                
                state["voice_query"] = query
                state["voice_history"] = st.session_state.voice_history
                result = voice_qa_node(state)
                
                response = result.get("voice_response", "I couldn't process that question.")
                st.markdown(response)
                
                audio = text_to_speech(response)
                if audio:
                    st.audio(audio, format="audio/mp3")
                
                st.session_state.voice_history.append({"query": query, "response": response})
                st.session_state.pipeline_state = state
    
    # Back to review
    if st.button("← Back to Briefing"):
        st.session_state.step = "review"
        st.rerun()


def _render_error_step():
    """Show error message."""
    st.header("❌ Error")
    state = st.session_state.pipeline_state or {}
    st.error(state.get("error", "An unknown error occurred."))
    
    if st.button("🔄 Try Again"):
        st.session_state.step = "upload"
        st.session_state.pipeline_state = None
        st.rerun()


if __name__ == "__main__":
    main()
