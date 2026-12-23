<div align="center">

```text
  ___  ____  ____   ___  ____ _____ _   _ _   _ ___ _______   ____  __
 / _ \|  _ \|  _ \ / _ \|  _ \_   _| | | | \ | |_ _|_   _\ \ / /\ \/ /
| | | | |_) | |_) | | | | |_) || | | | | |  \| || |  | |  \ V /  \  / 
| |_| |  __/|  __/| |_| |  _ < | | | |_| | |\  || |  | |   | |   /  \ 
 \___/|_|   |_|    \___/|_| \_\|_|  \___/|_| \_|___| |_|   |_|  /_/\_\
```

### The Autonomous Live Opportunity Discovery & Action Planning Agent

*Built under a 90-minute competition clock for **Prompt Wars (Problem Statement 03)** — powered live by **TinyFish**.*

<p>
  <img src="https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/FastAPI-SSE_Streaming-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/TinyFish-Live_Web_Agent-00BFFF?style=for-the-badge" alt="TinyFish" />
  <img src="https://img.shields.io/badge/Gemini_2.5_Flash-Optional_Planner-9333EA?style=for-the-badge&logo=googlegemini&logoColor=white" alt="Gemini" />
  <img src="https://img.shields.io/badge/UI-Day_%2F_Night_Command_Center-0B1120?style=for-the-badge" alt="UI" />
</p>

</div>

---

## Why OpportunityX?

High-value **internships, hackathons, scholarships, grants, and startup programs** are scattered across dozens of dynamic websites with buried deadlines and messy eligibility rules. Static aggregators go stale quickly, chatbots hallucinate links, and traditional scrapers break whenever a site redesigns its DOM.

**OpportunityX** solves this end-to-end: it deploys a real autonomous web agent via **TinyFish** to discover active portals, browse live pages inside a real remote browser, extract structured fields, rank every opportunity transparently against your personal skill profile, and synthesize an executable action plan.

---

## Core Capabilities

* **Autonomous Web Discovery (`TinySearch`):** Dynamically queries the live web based on your skills, domain interests, preferences, and target streams—automatically filtering noisy social threads and falling back to verified live portals.
* **Live Remote Browser Extraction (`TinyAgent SSE`):** Drives a real browser to dismiss cookie banners, scroll dynamic listings, and extract exact **deadlines, eligibility, rewards/stipends, required skills, and verified apply links**.
* **Embedded Live Browser Viewport:** Streams TinyFish's live `streaming_url` directly inside the dashboard alongside a timestamped telemetry shell so you watch the agent work in real time—backed by an animated ASCII TinyFish radar on standby.
* **Transparent Multi-Factor Fit Ranking:** Scores every opportunity from `0–100%` with SVG match rings, ASCII fit bars (`[█████░]`), and visual breakdowns across Skills, Interests, Preferences, and Urgency.
* **Actionable Opportunity Plans:** Generates a personalized recommendation, winning positioning angle, 4-step execution roadmap, and an interactive pre-submission checklist with a live completion progress bar and `.txt` / Markdown export.
* **Command Center UX:** Includes **Day & Night Mode** switching, 1-click Persona Presets (`AI/ML`, `Web`, `Founder`, `Scholar`), Shortlisting/Bookmarking, Grid/List views, real-time filtering, keyboard shortcuts, and automatic `localStorage` persistence.

---

## System Architecture

```text
+-------------------------------------------------------------------------+
|                    Command Center UI (static/index.html)                |
|  Mission Config | Live Browser iframe | Telemetry Shell | Action Drawer |
+------------------------------------+------------------------------------+
                                     |
                        POST /api/discover (SSE Stream)
                        POST /api/plan     (JSON)
                                     v
+-------------------------------------------------------------------------+
|                   FastAPI Streaming Server (main.py)                    |
|     Real-time SSE bridge • Zero-timeout async streaming • Static host   |
+-------------------+---------------------------------+-------------------+
                    |                                 |
                    v                                 v
+---------------------------------------+ +-------------------------------+
|    Live Web Engine (tinyfish_agent)   | |  Ranking & Strategy (planner) |
|  1. TinySearch -> Target live portals | |  1. 100-pt weighted rubric    |
|  2. TinyAgent  -> Remote browser SSE  | |  2. Skill matches & gaps      |
|  3. JSON normalizer & link resolver   | |  3. Gemini 2.5 Flash + local  |
+---------------------------------------+ |     zero-failure fallback     |
                                          +-------------------------------+
```

---

## Transparent Ranking Rubric

Every live opportunity is scored out of **100 points** so users always know *why* an opportunity is ranked `#1`:

| Dimension | Max Weight | What It Evaluates |
| :--- | :---: | :--- |
| **Skill Match** | **45 pts** | Overlap between user skills and listing requirements; flags matched skills (`✓`) and skill gaps |
| **Interests & Category** | **30 pts** | Alignment with chosen opportunity streams and target domains (e.g., Agentic AI, SaaS, Web3) |
| **Preference Fit** | **15 pts** | Matches constraints such as remote/India, paid stipend, cash prizes, or student eligibility |
| **Deadline Clarity** | **10 pts** | Rewards verified, actionable deadlines over vague listings |

---

## Project Structure

```text
opportunityx/
├── main.py                # FastAPI server & SSE streaming endpoints (/api/discover, /api/plan)
├── tinyfish_agent.py      # TinyFish TinySearch discovery + TinyAgent SSE extraction & normalizer
├── planner.py             # Multi-factor ranking engine + Gemini/fallback action plan synthesizer
├── static/
│   └── index.html         # Single-file Command Center UI (ASCII radar, Day/Night, drawer, exports)
├── requirements.txt       # Python dependencies
├── for_running.txt        # Quick local run notes
├── .gitignore             # Excludes .env, venv/, and __pycache__/
└── .env                   # Local API secrets (never committed)
```

---

## Quick Start

### 1. Clone the repository

```bash
git clone [https://github.com/kartiktiwaridev7/My_First_Coding_Competiton_Project.git](https://github.com/kartiktiwaridev7/My_First_Coding_Competiton_Project.git)
cd My_First_Coding_Competiton_Project
```

### 2. Create a virtual environment and install dependencies

```bash
python -m venv venv

# Windows (PowerShell):
.\venv\Scripts\activate
# macOS / Linux:
source venv/bin/activate

pip install -r requirements.txt
```

### 3. Configure environment variables

Create a `.env` file in the project root:

```env
TINYFISH_API_KEY=sk-tinyfish-your_api_key_here
GEMINI_API_KEY=optional_gemini_api_key_here
```

> Get your free TinyFish API key at [agent.tinyfish.ai/api-keys](https://agent.tinyfish.ai/api-keys). `GEMINI_API_KEY` is optional—when omitted, `planner.py` automatically uses its built-in deterministic strategy engine so the app never fails.

### 4. Launch the server

```bash
python -m uvicorn main:app --reload --port 8000
```

Open **[http://127.0.0.1:8000](http://127.0.0.1:8000)** in your browser, pick a preset or enter your skills, and click **Deploy Autonomous Agent**.

---

## API Reference

| Method | Endpoint | Response Type | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | `text/html` | Serves the OpportunityX Command Center UI |
| `POST` | `/api/discover` | `text/event-stream` | Runs TinySearch + TinyAgent SSE; streams live browser URLs, logs, and ranked results |
| `POST` | `/api/plan` | `application/json` | Generates a personalized recommendation, positioning angle, roadmap, and checklist |

---

## Keyboard Shortcuts

| Key | Action |
| :---: | :--- |
| `/` | Focus the live opportunity search filter |
| `T` | Toggle between **Night Mode** and **Day Mode** |
| `Esc` | Close the slide-over Action Plan drawer |

---

## Roadmap

* **Scheduled Autonomous Alerts:** Integrate TinyFish Monitor to watch target portals daily and send automated alerts when high-match opportunities open.
* **Resume PDF Parsing:** Upload a resume to auto-populate skills, interests, and tailored positioning angles.
* **Calendar Sync:** One-click `.ics` / Google Calendar deadline reminders with 48-hour submission buffers.

---
If you like my repo then star the repo -----------------------------------------------------------------

## Author

**Kartik Tiwari** — Frontend Developer & Machine Learning Enthusiast

* GitHub: [@kartiktiwaridev7](https://github.com/kartiktiwaridev7)
* Portfolio: [kartiktiwartiportfolio.netlify.app](https://kartiktiwartiportfolio.netlify.app/)
