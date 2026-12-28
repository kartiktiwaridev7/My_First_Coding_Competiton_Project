<div align="center">

```text
  ___  ____  ____   ___  ____ _____ _   _ _   _ ___ _______   __
 / _ \|  _ \|  _ \ / _ \|  _ \_   _| | | | \ | |_ _|_   _\ \ / /
| | | | |_) | |_) | | | | |_) || | | | | |  \| || |  | |  \ V / 
| |_| |  __/|  __/| |_| |  _ < | | | |_| | |\  || |  | |   | |  
 \___/|_|   |_|    \___/|_| \_\|_|  \___/|_| \_|___| |_|   |_|  
```

### Autonomous Live Opportunity Discovery & Action-Planning Agent

*Originally built under a 90-minute competition clock for **Prompt Wars (Problem Statement 03)** and engineered into a production-ready, security-hardened full-stack web application.*

[![Live Demo](https://img.shields.io/badge/Live_App-OpportunityX-2563EB?style=for-the-badge&logo=render&logoColor=white)](https://opportunityx-ai.onrender.com/login)
[![Python](https://img.shields.io/badge/Python-3.13.7-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-SSE_Streaming-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/Neon-PostgreSQL-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://neon.tech/)
[![TinyFish](https://img.shields.io/badge/TinyFish-Live_Web_Agent-0EA5E9?style=for-the-badge)](https://tinyfish.ai/)

**[Launch Live Application](https://opportunityx-ai.onrender.com/login)** · **[Report a Bug](https://github.com/kartiktiwaridev7/Opportunityx_AI/issues)** · **[Request a Feature](https://github.com/kartiktiwaridev7/Opportunityx_AI/issues)**

</div>

---

## Overview

**OpportunityX** is a full-stack AI agent that actively browses live websites in real time to discover internships, hackathons, scholarships, and grants tailored to your exact skills and preferences. Instead of returning stale search links, it deploys autonomous browser sessions via **TinyFish**, streams live extraction progress over **Server-Sent Events (SSE)**, ranks matches against your profile, and generates a tailored next-step action plan.

> **Live Demo Note:** Hosted on Render's free tier (`Singapore` region) backed by Neon PostgreSQL. If the app has been idle for 15+ minutes, the very first request may take ~50 seconds to wake up—subsequent navigation and streaming run at full speed.

---

## Key Features

| Feature | Description |
| :--- | :--- |
| **Live Autonomous Web Discovery** | Uses TinyFish (`TinySearch` + live browser agents) to navigate real portals and extract current opportunities on demand. |
| **Real-Time SSE Streaming** | Streams discovery stages, browser navigation logs, and ranked opportunity cards directly to the dashboard without page reloads. |
| **In-Memory Resume Auto-Fill** | Upload a `.pdf` or `.docx` resume to extract your skills, interests, and preferences automatically—processed strictly in RAM with zero files saved to disk. |
| **Personalized Action Plans** | Ranks extracted opportunities against your saved criteria and builds a focused step-by-step application plan for your top matches. |
| **Dual-Mode Database Persistence** | Connects to encrypted **Neon PostgreSQL** in production (`DATABASE_URL`) and automatically falls back to local **SQLite** for effortless development. |
| **Responsive Multi-Page UI** | Clean, mobile-friendly interface with animated authentication flows, profile management, live command dashboard, and a dedicated developer showcase page. |

---

## Architecture

```text
┌───────────────────────────┐       HTTPS + HttpOnly Cookie       ┌─────────────────────────────────┐
│     Responsive Web UI     │ ◄─────────────────────────────────► │      FastAPI Backend (ASGI)     │
│  Login · Home · Dashboard │     Server-Sent Events (SSE)        │  Rate Limiter · Security Headers│
└───────────────────────────┘                                     └───────────┬────────────┬────────┘
                                                                              │            │
                                                    ┌─────────────────────────┘            └────────────────────────┐
                                                    ▼                                                               ▼
                                     ┌──────────────────────────────┐                                ┌──────────────────────────────┐
                                     │   Neon PostgreSQL (Prod)     │                                │     TinyFish Web Agent &     │
                                     │   SQLite (Local Fallback)    │                                │       Action Planner         │
                                     │  users · sessions · profiles │                                │  Live Crawl · Rank · Plan    │
                                     └──────────────────────────────┘                                └──────────────────────────────┘
```

---

## Security & Production Hardening

OpportunityX is built with defense-in-depth practices suitable for public deployment:

* **Password Security:** Passwords are never stored in plaintext. Every password uses **PBKDF2-HMAC-SHA256** (`100,000` iterations) with a unique 16-byte cryptographic salt and constant-time comparison (`hmac.compare_digest`).
* **Server-Side Session Management:** Sessions use 256-bit URL-safe random tokens (`secrets.token_urlsafe(32)`) stored server-side with a strictly enforced **7-day TTL**.
* **Hardened Cookies:** Session cookies are issued with `HttpOnly`, `SameSite=Lax`, and automatic `Secure` flags over HTTPS in production.
* **SSE-Safe Security Headers:** A custom pure-ASGI middleware attaches `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`, and `Strict-Transport-Security` (HSTS) without buffering live event streams.
* **Proxy-Aware IP Rate Limiting:** Sliding-window rate limits protect authentication and API quotas (`/api/login`: 8/min, `/api/signup`: 5/min, `/api/discover`: 4/min, `/api/parse-resume`: 10/min, `/api/plan`: 15/min).
* **Locked Production Surface:** Interactive OpenAPI/Swagger routes (`/docs`, `/redoc`, `/openapi.json`) are disabled in production, and internal exception details are sanitized before reaching clients.
* **Zero Secret Exposure:** Environment secrets and local database files (`.env`, `opportunityx.db`) are excluded via `.gitignore` and injected securely at runtime.

---

## Tech Stack

* **Backend:** Python 3.13.7, FastAPI, Uvicorn, Pydantic, HTTPX
* **Database:** PostgreSQL (`psycopg2-binary` on Neon) in production · SQLite locally
* **AI & Automation:** TinyFish Live Web Agent (`TinySearch` + streaming extraction), optional Gemini action planner
* **Document Parsing:** `pypdf`, `python-docx`, `python-multipart`
* **Frontend:** HTML5, CSS3 / Tailwind CSS, Vanilla JavaScript (EventSource / Fetch streaming)
* **Infrastructure:** Render (Web Service + Automatic HTTPS) · Neon (Serverless PostgreSQL)

---

## Project Structure

```text
Opportunityx_AI/
├── main.py                # FastAPI app, ASGI security headers, rate limiter, SSE & auth routes
├── database.py            # Dual PostgreSQL/SQLite layer, PBKDF2 hashing, 7-day sessions, profiles
├── tinyfish_agent.py      # TinySearch portal discovery & live browser streaming extraction
├── planner.py             # Opportunity ranking engine & personalized action-plan generator
├── resume_parser.py       # In-memory PDF/DOCX resume validator and skill extractor
├── requirements.txt       # Pinned Python dependencies
├── .gitignore             # Excludes .env, venv/, __pycache__/, and local opportunityx.db
└── static/
    ├── login.html         # Animated login portal
    ├── signup.html        # Account registration portal
    ├── home.html          # Profile builder & resume upload hub
    ├── index.html         # Live opportunity discovery & SSE streaming dashboard
    └── about.html         # Project overview & developer profile
```

---

## Local Development Setup

### 1. Clone the repository
```bash
git clone [https://github.com/kartiktiwaridev7/Opportunityx_AI.git](https://github.com/kartiktiwaridev7/Opportunityx_AI.git)
cd Opportunityx_AI
```

### 2. Create and activate a virtual environment (Python 3.13 recommended)
```bash
python -m venv venv

# Windows (PowerShell)
.\venv\Scripts\Activate.ps1

# macOS / Linux
source venv/bin/activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure environment variables
Create a `.env` file in the project root (never commit this file):
```env
TINYFISH_API_KEY=your_tinyfish_api_key_here
# Optional: enable AI-enhanced action planning if configured
# GEMINI_API_KEY=your_gemini_api_key_here
# Optional: omit locally to use automatic SQLite (opportunityx.db)
# DATABASE_URL=postgresql://user:password@host/dbname?sslmode=require
```

### 5. Run the application
```bash
python -m uvicorn main:app --reload --port 8000
```

Open **`http://127.0.0.1:8000/login`** in your browser, or check **`http://127.0.0.1:8000/health`** to verify status.

---

## Production Deployment (Render + Neon)

1. Provision a PostgreSQL database on **Neon** (`sslmode=require`) and copy the `postgresql://...` connection string.
2. Create a new **Web Service** on **Render** connected to this repository:
   * **Build Command:** `pip install -r requirements.txt`
   * **Start Command:** `uvicorn main:app --host 0.0.0.0 --port \$PORT`
3. Set the following **Environment Variables** in Render:
   * `DATABASE_URL` — your Neon PostgreSQL URI
   * `TINYFISH_API_KEY` — your TinyFish API key
   * `PYTHON_VERSION` — `3.13.7`
   * `ENV` — `production` *(auto-enabled on Render via `RENDER=true`)*
4. After deployment, verify **`/health`** returns `{"status":"ok","database":"postgresql","prod":true}` and **`/docs`** returns `404 Not Found`.

---

## Author

**Kartik Tiwari**

[![GitHub](https://img.shields.io/badge/GitHub-kartiktiwaridev7-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/kartiktiwaridev7)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-Kartik_Tiwari-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/kartik-tiwari-8b2bb5353)
[![Portfolio](https://img.shields.io/badge/Portfolio-Live_Site-2563EB?style=for-the-badge&logo=netlify&logoColor=white)](https://kartiktiwartiportfolio.netlify.app/)

---

<div align="center">
  If you found <strong>OpportunityX</strong> helpful or inspiring, consider giving the repository a ⭐ on GitHub!
</div>