# 🤖 Job & Learning Agent - Local Dashboard

A fully local, token-efficient job hunting and learning platform that runs on your machine.

## 🎯 What It Does

| Agent | Schedule | Purpose |
|-------|----------|---------|
| **Mobility ES** | Every 30 min | Fetch jobs from Glovo, Uber Eats, Cabify, Bolt, Stuart, Just Eat, Deliveroo, Getir, Gorillas |
| **Mobility EU** | Every 30 min | Same companies, Europe (excl. Spain) - remote/hybrid/onsite |
| **Marketplace ES** | Every 12 hrs | InfoJobs, LinkedIn, Tecnoempleo, Malt, Domestika, Freelancer.es |
| **Marketplace EU** | Every 12 hrs | Eurojobs, EURES, Wellfound, AngelList, etc. |
| **ETT ES** | Daily 8 AM | Randstad, Adecco, Manpower, ETT Catalunya + more - prioritizes Moia → Barcelona → Tarragona |
| **DGT Learning** | Daily 7 AM | Motorcycle & car license prep - official exam format |
| **Spanish Learning** | Daily 9 AM | A1→B2 speaking fluency - based on Paul Mini Course progress |
| **Application Tracker** | Every 15 min | Tracks all applications, follow-ups, status changes |

## 🚀 Quick Start

### Prerequisites
- Python 3.11+
- Git
- (Optional) Ollama for local LLM: `winget install Ollama.Ollama` then `ollama pull llama3.2`

### Installation
```bash
cd C:\Users\Samina\Documents\agent
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

### Configuration
Edit `config.yaml` with your details:
```yaml
resume:
  path: "C:/Users/Samina/Documents/resume.pdf"
  experience_years: 5
  min_salary_eur: 40000

location:
  city: "Moia"
  radius_km: 50
```

### Run
**Double-click `start.bat`** or run:
```bash
python main.py
```

## 🎮 Dashboard Controls

| Key | Action |
|-----|--------|
| `1` / `←` | Job Hunting tab |
| `2` | DGT Learning tab |
| `3` | Spanish Learning tab |
| `4` / `→` | Application Tracking tab |
| `R` | Refresh current tab |
| `F` | Force fetch all job workflows now |
| `Q` / `Ctrl+C` | Quit |

## 📁 Project Structure

```
agent/
├── start.bat              # Double-click to run
├── main.py                # Entry point
├── config.yaml            # Your settings
├── schedules.yaml         # When each agent runs
├── requirements.txt       # Python dependencies
├── data/
│   └── app.db             # SQLite database (auto-created)
├── src/
│   ├── models.py          # Database schema + seeding
│   ├── scheduler.py       # APScheduler setup
│   ├── dashboard.py       # Textual TUI (4 tabs)
│   ├── config.py          # Config loader
│   ├── intelligence.py    # Job scoring + resume tailoring
│   ├── workflows/         # Workflow runners
│   ├── connectors/        # Job source connectors
│   │   ├── __init__.py    # Base connector + factory
│   │   └── glovo.py       # Glovo, Uber, Cabify, Bolt, InfoJobs, LinkedIn
│   ├── learning/          # DGT + Spanish modules
│   │   ├── dgt.py         # Question bank, quiz, exam sim
│   │   └── spanish.py     # A1→B2 curriculum, speaking practice
│   └── utils/             # Resume parser, LLM client
```

## 🔧 Adding New Job Sources

1. Create `src/connectors/newsource.py` extending `BaseConnector`
2. Implement `fetch_jobs()` method
3. Add to `get_connector()` factory in `src/connectors/__init__.py`
4. Add company to `schedules.yaml` under appropriate workflow
5. Run `start.bat` - it'll pick up automatically

## 💡 Efficiency Features

- **Zero cloud costs** - Runs entirely on your machine
- **Token-minimal** - LLM only used for final resume tailoring (top 3-5 jobs/day)
- **Deterministic first** - Rule-based filtering → vector similarity → LLM (in that order)
- **Caching** - ETag/Last-Modified headers, parsed job hashes, resume embeddings
- **Local LLM** - Ollama or llama.cpp, no API keys needed
- **Persistent state** - SQLite + APScheduler jobstore survives restarts

## 📊 Dashboard Tabs

### 1. Job Hunting (🎯)
- **Summary**: Fetched 24h, GO/NO-GO counts, Applied count
- **GO Jobs**: Ready-to-apply list with scores and links
- **All Jobs**: Recent fetches with verdicts
- **Actions**: Fetch Now, Export GO jobs

### 2. DGT Learning (🏍️)
- **Progress**: Sessions, avg score, best score by license type
- **Categories**: Official DGT structure (signs, roundabouts, priority, speed, safety)
- **Actions**: Motorcycle/Car practice, Exam simulation, Review mistakes

### 3. Spanish Learning (🇪🇸)
- **Today**: Speaking minutes, vocab reviewed, new words, streak
- **Stats**: Max streak, total speaking time, vocab progress
- **Vocab**: Words by level/category (A1→B2)
- **Actions**: Speaking, Listening, Reading, Writing, Vocab review

### 4. Applications (📋)
- **Status**: Count by NEW/APPLIED/INTERVIEW/OFFER/REJECTED
- **Follow-ups**: Due today, upcoming with days remaining
- **All Apps**: Full history with status, dates, follow-up dates
- **Actions**: Add manual, Refresh status, Send follow-up, Export CSV

## 🛠 Troubleshooting

| Issue | Fix |
|-------|-----|
| `ModuleNotFoundError` | Run `pip install -r requirements.txt` in activated venv |
| Dashboard won't start | Check Python 3.11+, try `python -m textual` test |
| No jobs fetched | Check `connector_health` table, verify company URLs in `config.yaml` |
| LLM errors | Ensure Ollama running (`ollama serve`) and model pulled (`ollama pull llama3.2`) |
| Database locked | Only run one instance; check for hanging `python main.py` processes |

## 📈 Extending

- **New workflow**: Add to `schedules.yaml` + create handler in `src/workflows/__init__.py`
- **New DGT questions**: Scrape `dgt.es` and insert into `dgt_questions` table
- **Spanish content**: Add to `spanish_vocab` table or extend `CEFR_CURRICULUM` in `spanish.py`
- **Notifications**: Add webhook URL in `config.yaml` for Discord/Slack alerts

## 📝 License

MIT - Free for personal use.