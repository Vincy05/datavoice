# DataVoice — Complete Step-by-Step Build Guide

From zero to working demo. Follow each step in order.

---

## PHASE 1: SET UP YOUR MACHINE (30 minutes)

### Step 1.1 — Install Python

You need Python 3.10 or higher.

Open your terminal and check:

```bash
python3 --version
```

If you don't have it, download from https://www.python.org/downloads/

For Windows, make sure to check "Add Python to PATH" during install.


### Step 1.2 — Install VS Code (recommended editor)

Download from https://code.visualstudio.com/

Install the Python extension from the Extensions tab.


### Step 1.3 — Create your project folder

```bash
# Create a folder on your desktop (or wherever you prefer)
mkdir ~/Desktop/datavoice
cd ~/Desktop/datavoice
```


### Step 1.4 — Set up a virtual environment

This keeps your project packages separate from system Python.

```bash
# Create virtual environment
python3 -m venv venv

# Activate it
# On Mac/Linux:
source venv/bin/activate

# On Windows:
venv\Scripts\activate

# You should see (venv) at the start of your terminal prompt
```


### Step 1.5 — Unzip the project files

Take the `datavoice_project.zip` you downloaded and extract it into your project folder.

Your folder should look like this:

```
datavoice/
├── app.py
├── graph.py
├── state.py
├── requirements.txt
├── .env.example
├── README.md
├── agents/
│   ├── __init__.py
│   ├── profiler.py
│   ├── insight_hunter.py
│   ├── storyteller.py
│   ├── qa_validator.py
│   └── voice_qa.py
├── tools/
│   ├── __init__.py
│   └── data_tools.py
├── utils/
│   ├── __init__.py
│   └── llm.py
├── data/
│   ├── bc_hospital_operations.csv
│   ├── bc_hospital_staffing.csv
│   └── bc_patient_experience.csv
└── outputs/
```


### Step 1.6 — Install Python packages

```bash
# Make sure you're in the datavoice folder with venv activated
pip install -r requirements.txt
```

This installs LangGraph, LangChain, pandas, matplotlib, Streamlit, and everything else.

If you get errors, try:

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

---

## PHASE 2: GET YOUR API KEYS (20 minutes)

### Step 2.1 — Get a Nebius API key (REQUIRED by bootcamp)

1. Go to https://studio.nebius.com/
2. Sign up for an account
3. Navigate to "API Keys" or "Token Factory"
4. Create a new API key
5. Copy it — you'll need it in the next step

The bootcamp requires at least one model call through Nebius.


### Step 2.2 — Create your .env file

```bash
# Copy the example file
cp .env.example .env
```

Open `.env` in VS Code and fill in your key:

```
NEBIUS_API_KEY=your-actual-nebius-key-here
LLM_PROVIDER=nebius
```


### Step 2.3 — (Optional) Get backup LLM keys

If Nebius has issues, you can fall back to OpenAI or Anthropic. Add to your `.env`:

```
# Optional backups
OPENAI_API_KEY=your-openai-key
ANTHROPIC_API_KEY=your-anthropic-key
```

To switch providers, just change `LLM_PROVIDER=openai` or `LLM_PROVIDER=anthropic`.


### Step 2.4 — Load environment variables

Add this to the top of your terminal session:

```bash
# On Mac/Linux:
export $(grep -v '^#' .env | xargs)

# On Windows PowerShell:
Get-Content .env | ForEach-Object {
    if ($_ -and $_ -notmatch '^#') {
        $key, $value = $_ -split '=', 2
        [System.Environment]::SetEnvironmentVariable($key, $value, 'Process')
    }
}
```

Or install python-dotenv (already in requirements.txt) — the Streamlit app loads it automatically.

---

## PHASE 3: TEST THE PIPELINE (15 minutes)

### Step 3.1 — Test the tools first (no API key needed)

This tests data loading, merging, and analysis — no LLM calls.

```bash
cd ~/Desktop/datavoice

python3 -c "
import sys
sys.path.insert(0, '.')

from datavoice.tools.data_tools import profile_data, merge_tables, run_statistical_analysis

files = [
    'datavoice/data/bc_hospital_operations.csv',
    'datavoice/data/bc_hospital_staffing.csv',
    'datavoice/data/bc_patient_experience.csv',
]

# Test 1: Profile
result = profile_data(files)
print('PROFILER: OK')
print(f'  Tables: {result[\"tables_loaded\"]}')
print(f'  Join keys: {result[\"join_keys\"]}')

# Test 2: Merge
merged = merge_tables(result['tables'], result['join_keys'])
print(f'MERGER: OK')
print(f'  Merged shape: {merged.shape}')

# Test 3: Analysis
findings = run_statistical_analysis(merged, {})
print(f'ANALYSIS: OK')
print(f'  Findings: {len(findings)}')
by_type = {}
for f in findings:
    t = f['type']
    by_type[t] = by_type.get(t, 0) + 1
print(f'  By type: {by_type}')

print('\nAll tools working!')
"
```

You should see something like:

```
PROFILER: OK
  Tables: ['bc_hospital_operations', 'bc_hospital_staffing', 'bc_patient_experience']
  Join keys: ['hospital_id', 'reporting_period']
MERGER: OK
  Merged shape: (1152, 37)
ANALYSIS: OK
  Findings: 208
  By type: {'trend': 21, 'comparison': 45, 'correlation': 79, 'outlier': 63}

All tools working!
```

If you see this, your data layer is working perfectly.


### Step 3.2 — Test the LLM connection

```bash
python3 -c "
import os
os.environ['NEBIUS_API_KEY'] = 'your-key-here'  # or load from .env
os.environ['LLM_PROVIDER'] = 'nebius'

import sys
sys.path.insert(0, '.')
from datavoice.utils.llm import get_llm

llm = get_llm()
response = llm.invoke('Say hello in one sentence.')
print(f'LLM Response: {response.content}')
print('LLM connection working!')
"
```

If this prints a response, your LLM is connected.

If it fails, check:
- Is your API key correct?
- Try switching to `LLM_PROVIDER=openai` as a backup
- Check your internet connection


### Step 3.3 — Test the full pipeline (CLI mode)

```bash
python3 -m datavoice.graph \
    datavoice/data/bc_hospital_operations.csv \
    datavoice/data/bc_hospital_staffing.csv \
    datavoice/data/bc_patient_experience.csv
```

You should see the pipeline run through all agents:

```
============================================================
🚀 DataVoice Pipeline Starting
   Files: [...]
============================================================
🔍 [Data Profiler] Starting data profiling...
✅ [Data Profiler] Complete. Loaded 3 dataset(s)...
🔎 [Insight Hunter] Analyzing data for patterns...
✅ [Insight Hunter] Complete. 8 key insights ranked.
📝 [Storyteller] Generating executive briefing...
✅ [Storyteller] Complete. 5 sections, 3 charts.
🔍 [QA Validator] Checking briefing for accuracy...
✅ [QA Validator] Passed. Confidence: 85%
⏸️  Pipeline paused at Human Review.
```

If you see this, your entire pipeline works.

---

## PHASE 4: RUN THE STREAMLIT APP (10 minutes)

### Step 4.1 — Start Streamlit

```bash
streamlit run datavoice/app.py
```

This opens a browser window at http://localhost:8501


### Step 4.2 — Use the app

1. In the sidebar, enter your Nebius API key and select provider
2. Click "Browse files" and upload all 3 CSVs from the `data/` folder:
   - `bc_hospital_operations.csv`
   - `bc_hospital_staffing.csv`
   - `bc_patient_experience.csv`
3. Click "Analyze Data"
4. Wait for the pipeline to run (30-60 seconds)
5. Review the executive briefing that appears
6. Click "Ask Follow-up Questions" to enter voice Q&A mode
7. Try asking: "Which hospitals are the outliers?"

---

## PHASE 5: ADD ELEVENLABS VOICE (45 minutes)

### Step 5.1 — Get an ElevenLabs API key

1. Go to https://elevenlabs.io/
2. Sign up (free tier available)
3. Go to Profile → API Keys
4. Copy your API key
5. Add to `.env`: `ELEVENLABS_API_KEY=your-key-here`


### Step 5.2 — Install ElevenLabs SDK

```bash
pip install elevenlabs
```


### Step 5.3 — Add voice to the Streamlit app

Open `datavoice/app.py` and add this function after the imports:

```python
from elevenlabs.client import ElevenLabs
from elevenlabs import play
import io

def text_to_speech(text: str):
    """Convert agent response to spoken audio."""
    client = ElevenLabs(api_key=os.getenv("ELEVENLABS_API_KEY"))
    audio = client.generate(
        text=text,
        voice="Rachel",  # or any ElevenLabs voice
        model="eleven_monolingual_v1",
    )
    return audio
```

Then in the `_render_voice_qa_step()` function, after the agent responds, add:

```python
# After: st.markdown(response)
# Add:
if os.getenv("ELEVENLABS_API_KEY"):
    audio = text_to_speech(response)
    st.audio(audio, format="audio/mp3")
```

### Step 5.4 — (Advanced) Add speech-to-text

For full voice input (speaking instead of typing), add a microphone button.

ElevenLabs Conversational AI or the browser's Web Speech API can handle this.

A simpler approach for the demo: use Streamlit's `st.audio_input()` widget with Whisper:

```python
# In _render_voice_qa_step(), before the text input:
audio_input = st.audio_input("Or speak your question")
if audio_input:
    # Use OpenAI Whisper for transcription
    import openai
    client = openai.OpenAI()
    transcript = client.audio.transcriptions.create(
        model="whisper-1",
        file=audio_input,
    )
    query = transcript.text
    st.info(f"You said: {query}")
```

---

## PHASE 6: ADD LANGSMITH TRACING (15 minutes)

### Step 6.1 — Get a LangSmith account

1. Go to https://smith.langchain.com/
2. Sign up
3. Create a new API key
4. Add to `.env`:

```
LANGSMITH_API_KEY=your-langsmith-key
LANGSMITH_PROJECT=datavoice
LANGCHAIN_TRACING_V2=true
```


### Step 6.2 — That's it

LangChain automatically sends traces to LangSmith when `LANGCHAIN_TRACING_V2=true`.

After running the pipeline, go to smith.langchain.com to see:
- Every agent's input and output
- LLM call latency and token usage
- The full state at each step
- Any errors that occurred

This is great for debugging and for your project documentation.

---

## PHASE 7: PREPARE YOUR DEMO (1 hour)

### Step 7.1 — Test the full flow end-to-end

Run through this exact sequence and verify each step:

1. Open Streamlit app
2. Upload 3 CSVs
3. Wait for briefing to generate
4. Read the executive summary — does it mention the 20% wait time increase?
5. Check charts — are they readable?
6. Click "Ask Follow-up Questions"
7. Ask: "Which hospitals are the outliers?"
8. Ask: "What drives satisfaction?"
9. Ask: "Show regional trends"
10. If using voice: verify audio plays correctly


### Step 7.2 — Record your demo video (under 5 minutes)

Use Loom (free) or QuickTime (Mac) to record your screen.

Structure your video:

```
0:00 - 0:30  "Hi, I'm [name]. I built DataVoice, a multi-agent 
              system that turns healthcare data into insights."
0:30 - 1:30  Upload CSVs → show pipeline running → briefing appears
1:30 - 3:00  Walk through the briefing: "The agent found that 
              ER wait times increased 20%..."
3:00 - 4:00  Voice Q&A: ask 2-3 follow-up questions
4:00 - 4:30  Show LangSmith traces (optional)
4:30 - 5:00  "The agent uses 4 agents in LangGraph, 5 tools,
              human-in-the-loop review, and ElevenLabs voice."
```


### Step 7.3 — Write your project documentation

Create a Google Doc with:

1. Project overview (the one-liner)
2. Architecture diagram (screenshot from our earlier design)
3. Datasets used and why
4. Prompts you used during vibe coding (copy from this chat!)
5. What worked, what didn't, iterations you tried
6. What you'd improve with more time


### Step 7.4 — Push to GitHub

```bash
# Initialize git repo
cd ~/Desktop/datavoice
git init
git add .
git commit -m "Initial commit: DataVoice healthcare BI agent"

# Create repo on github.com, then:
git remote add origin https://github.com/YOUR_USERNAME/datavoice.git
git branch -M main
git push -u origin main
```

Make sure your `.env` file is in `.gitignore` so you don't expose API keys:

```bash
echo ".env" >> .gitignore
echo "venv/" >> .gitignore
echo "__pycache__/" >> .gitignore
echo "outputs/*.png" >> .gitignore
git add .gitignore
git commit -m "Add gitignore"
```

---

## TROUBLESHOOTING

### "ModuleNotFoundError: No module named 'datavoice'"

You need to run from the parent directory of the `datavoice` folder, or add it to your Python path:

```bash
# Option 1: Run from the right directory
cd ~/Desktop  # the parent of datavoice/
python3 -m datavoice.graph datavoice/data/bc_hospital_operations.csv ...

# Option 2: Set PYTHONPATH
export PYTHONPATH=~/Desktop/datavoice:$PYTHONPATH
```


### "NEBIUS_API_KEY not set"

Make sure your `.env` file exists and has the key. Also make sure you've loaded it:

```bash
# Check if it's set
echo $NEBIUS_API_KEY

# If empty, load it
export $(grep -v '^#' .env | xargs)
```


### "LLM call failed" or timeout

This usually means the API is slow or your key is wrong. Try:
1. Check your API key is correct
2. Switch to a backup provider: `export LLM_PROVIDER=openai`
3. The pipeline has a fallback — even if the LLM fails, you'll get a rule-based briefing


### Charts not showing in Streamlit

Make sure the `outputs/` directory exists:

```bash
mkdir -p datavoice/outputs
```


### Streamlit won't start

```bash
# Check Streamlit is installed
pip install streamlit

# Try running with full path
python3 -m streamlit run datavoice/app.py
```

---

## SUBMISSION CHECKLIST

Before submitting, verify:

- [ ] Pipeline runs end-to-end without errors
- [ ] Briefing contains accurate insights from the data
- [ ] Human-in-the-loop review works (approve/dig deeper)
- [ ] Voice Q&A answers at least 3 different questions correctly
- [ ] At least one LLM call goes through Nebius
- [ ] LangSmith traces are visible
- [ ] Demo video is under 5 minutes
- [ ] Code is on GitHub with README
- [ ] Project documentation (Google Doc) is complete
- [ ] .env file is NOT committed to GitHub
