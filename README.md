# DataVoice — Healthcare BI Voice Agent

> Upload healthcare data → Get an executive briefing → Ask follow-up questions by voice

A multi-agent AI system that analyzes BC healthcare operations data, generates narrative briefings with charts, and answers stakeholder follow-up questions via voice.

Built for **The Gen Academy — Mastering Agentic AI Bootcamp (Week 3)**.

---

## What It Does

1. **Upload** 3 linked CSV files (hospital operations, staffing, patient experience)
2. **Auto-analyze** — 4 agents profile data, discover insights, write a narrative, and validate accuracy
3. **Review** — Human reviews the briefing before it's exported
4. **Voice Q&A** — Ask follow-up questions: *"Which hospitals are the outliers?"*

## Architecture

```
CSV Upload → Data Profiler → Insight Hunter → Storyteller → QA Validator
                                                                  ↓
                                                          Human Review (interrupt)
                                                           ↙          ↘
                                                    Export          Voice Q&A (ElevenLabs)
```

### Agents

| Agent | Role | Tools Used |
|-------|------|-----------|
| Data Profiler | Load CSVs, detect schemas, merge tables | pandas (read) |
| Insight Hunter | Find trends, correlations, outliers | scipy stats, correlation engine (read) |
| Storyteller | Generate narrative briefing + charts | matplotlib (write), export (write) |
| QA Validator | Sanity-check numbers before human review | validation rules (read) |
| Voice Q&A | Answer follow-up questions by voice | ElevenLabs STT/TTS, pandas (read) |

### State Machine

Built with **LangGraph** — each agent reads from and writes to a shared `AgentState`. The graph has:
- **Conditional routing**: invalid data → error handler
- **Interrupt**: pauses before export for human review
- **Loop**: voice Q&A allows multiple follow-up questions

## Quick Start

### 1. Install

```bash
pip install -r requirements.txt
```

### 2. Set API Keys

```bash
export NEBIUS_API_KEY="your-nebius-token-factory-key"
# Optional: use OpenAI or Anthropic instead
export LLM_PROVIDER="nebius"  # or "openai" or "anthropic"
```

### 3. Run (Streamlit)

```bash
streamlit run app.py
```

Then upload the 3 CSV files from `data/`.

### 4. Run (CLI)

```bash
python -m datavoice.graph data/bc_hospital_operations.csv data/bc_hospital_staffing.csv data/bc_patient_experience.csv
```

## Dataset

3 linked synthetic datasets modeled on BC's real healthcare reporting structure:

| File | Rows | Columns | Content |
|------|------|---------|---------|
| `bc_hospital_operations.csv` | 1,152 | 16 | ER waits, occupancy, surgical volumes |
| `bc_hospital_staffing.csv` | 1,152 | 16 | Nurses, vacancies, overtime, agency costs |
| `bc_patient_experience.csv` | 1,152 | 9 | Satisfaction, readmissions, complaints |

**32 real BC hospitals** across **5 health authorities** (Fraser, Vancouver Coastal, Island, Interior, Northern), **36 months** of monthly data (Jul 2022 – Jun 2025).

### Hidden Patterns the Agent Should Discover

| # | Pattern | What the Agent Finds |
|---|---------|---------------------|
| 1 | ER wait time increase | +20% over 18 months |
| 2 | Staffing crisis | Vacancy rate tripled (4.8% → 15.6%) |
| 3 | Staffing → satisfaction link | High vacancy = 6.3 point satisfaction drop |
| 4 | Outlier hospitals | VGH, Royal Jubilee, Kelowna General outperform |
| 5 | Northern Health crisis | 27.3% vacancy, 44h overtime (worst in BC) |
| 6 | Fraser Health overcrowding | ER visits up 20% (population growth) |

### Swapping to Real Data

The synthetic data mirrors BC's real reporting structure. To use real data:

| Synthetic | Real Source |
|-----------|-----------|
| Operations CSV | BC Surgery Wait Times + HealthIdeas |
| Staffing CSV | BC Health Workday (when available) |
| Patient Experience CSV | CIHI Patient Experience Reports |

Same column names, same health authorities — just replace the CSVs.

## Tech Stack

| Layer | Tool |
|-------|------|
| Agent orchestration | LangGraph |
| LLM | Nebius Token Factory (required) |
| Data analysis | pandas, scipy |
| Charts | matplotlib |
| Voice | ElevenLabs Conversational AI |
| Frontend | Streamlit |
| Tracing | LangSmith |

## Project Structure

```
datavoice/
├── app.py                    # Streamlit frontend
├── graph.py                  # LangGraph orchestrator
├── state.py                  # Shared state definition
├── agents/
│   ├── profiler.py           # Agent 1: Data Profiler
│   ├── insight_hunter.py     # Agent 2: Insight Hunter
│   ├── storyteller.py        # Agent 3: Storyteller
│   ├── qa_validator.py       # Agent 4: QA Validator
│   └── voice_qa.py           # Agent 5: Voice Q&A
├── tools/
│   └── data_tools.py         # All tool functions
├── utils/
│   └── llm.py                # LLM provider config
├── data/                     # Sample datasets
├── outputs/                  # Generated briefings + charts
├── requirements.txt
└── README.md
```

## Error Handling

| Error | How It's Handled |
|-------|-----------------|
| Bad/empty CSV | Profiler detects, routes to error handler with specific message |
| Missing columns | Profiler flags quality issues, warns user |
| Tables can't be joined | Profiler attempts merge, reports if join keys missing |
| No patterns found | Insight Hunter reports honestly instead of fabricating |
| LLM fails | Agents fall back to rule-based analysis |
| Hallucinated numbers | QA Validator cross-checks claims against actual data |

## Human-in-the-Loop

The pipeline **pauses** before exporting the briefing. The user can:
- **Approve** → Export as markdown
- **Dig deeper** → Switch to voice Q&A mode
- **Request changes** → Loop back to Storyteller with feedback

## Voice Q&A Examples

After the briefing is generated, ask:
- *"Which hospitals are the outliers?"*
- *"What drives patient satisfaction?"*
- *"Show regional trends"*
- *"Compare Surrey Memorial against similar hospitals"*
- *"What happens when vacancy rates exceed 15%?"*
