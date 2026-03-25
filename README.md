# 🎓 GrantHunter
> Find scholarships you actually qualify for — powered by local AI

GrantHunter matches your student profile against 38+ scholarships across central government, state government, private/corporate, and international sources — using hybrid AI matching (semantic search + rule filters + LLM re-ranking).

---

## 🗂 Project Structure

```
GrantHunter/
├── cli.py                   ← terminal interface
├── requirements.txt
├── README.md
├── scraper/
│   ├── central.py           ← NSP, AICTE, UGC scholarships
│   ├── state.py             ← State government scholarships
│   ├── private.py           ← Tata, Reliance, HDFC, Wipro, etc.
│   └── international.py     ← Fulbright, Commonwealth, Chevening, DAAD
├── matcher/
│   ├── store.py             ← ChromaDB vector storage
│   ├── profile.py           ← User profile management
│   └── match.py             ← Hybrid AI matching engine
└── web/
    └── app.py               ← FastAPI web server + HTML UI
```

---

## ⚙️ Setup

```bash
pip install -r requirements.txt
ollama pull llama3
```

---

## 🚀 Quickstart

### Step 1 — Index all scholarships (run once)
```bash
python cli.py setup
```

### Step 2 — Set up your profile
```bash
python cli.py profile
```

### Step 3 — Find your matches (CLI)
```bash
python cli.py match
```

### Step 4 — Or use the Web UI
```bash
python cli.py web
# Open http://localhost:8000
```

---

## 🖥 CLI Commands

| Command | What it does |
|---|---|
| `python cli.py setup` | Index all 38+ scholarships into ChromaDB |
| `python cli.py profile` | Set up your student profile |
| `python cli.py match` | Find scholarships matching your profile |
| `python cli.py match --model mistral` | Use a different Ollama model |
| `python cli.py search "girl engineering Maharashtra"` | Free text search |
| `python cli.py stats` | Show indexed count + your profile |
| `python cli.py web` | Start web server at localhost:8000 |

---

## 🌐 Web UI Pages

| Page | URL |
|---|---|
| Profile setup | `http://localhost:8000/` |
| Your matched scholarships | `http://localhost:8000/matches` |
| Search all scholarships | `http://localhost:8000/search` |
| Health check | `http://localhost:8000/health` |

---

## 🧠 How the Matching Works

```
Your profile (course + income + category + state + percentage)
        ↓
Semantic search — ChromaDB finds top candidates by meaning
        ↓
Rule-based hard filter — eliminates ineligible (income, %, category, state)
        ↓
Ollama LLM re-ranks remaining candidates
        ↓
Results sorted: Strong → Moderate → Partial match
        ↓
Each result shows: amount, deadline, apply link, reason why it matched
```

---

## 📊 Scholarship Sources (38+ total)

| Source | Count | Examples |
|---|---|---|
| Central Govt | 10 | Post Matric SC/ST/OBC, AICTE Pragati, UGC PG Merit, NMMS |
| State Govt | 10 | Maharashtra MahaDBT, UP Post Matric, WB Swami Vivekananda |
| Private/Corporate | 10 | Tata Pankh, Reliance Foundation, HDFC Parivartan, Wipro Cares |
| International | 8 | Fulbright-Nehru, Commonwealth, Chevening, DAAD, Erasmus |

---

## 📦 Tech Stack

| Tool | Role |
|---|---|
| **LangChain + ChromaDB** | Vector storage & semantic search |
| **sentence-transformers** | Local embeddings (all-MiniLM-L6-v2) |
| **Ollama (llama3)** | LLM re-ranking & eligibility reasoning |
| **FastAPI** | Web server |
| **BeautifulSoup** | Web scraping (extendable) |

---

## 🔮 Future / Startup Extensions

- Live scraping of NSP, state portals, and scholarship aggregators
- Email/WhatsApp alerts when new matching scholarships are added
- One-click application assistance with auto-filled forms
- College partnership integrations
- Hindi/regional language support
