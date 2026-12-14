# 🧠 Learning Assistant AI

> **An intelligent, adaptive learning platform powered by Groq LLaMA 3.3, Django REST Framework, ChromaDB RAG, and React.**
>
> Enter any topic, complete an adaptive diagnostic survey, and the system autonomously conducts multi-source research, builds a personalized curriculum, delivers rich RAG-grounded lessons with real source citations and interactive Mermaid diagrams, tests comprehension via module quizzes, and adapts your learner persona across sessions through a deterministic feedback analyzer.

---

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://python.org)
[![Django](https://img.shields.io/badge/Django-5.1-092E20?logo=django&logoColor=white)](https://djangoproject.com)
[![DRF](https://img.shields.io/badge/DRF-3.15-red)](https://www.django-rest-framework.org/)
[![React](https://img.shields.io/badge/React-18.3-61DAFB?logo=react&logoColor=black)](https://reactjs.org)
[![Vite](https://img.shields.io/badge/Vite-6.1-646CFF?logo=vite&logoColor=white)](https://vitejs.dev)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind-3.4-38B2AC?logo=tailwind-css&logoColor=white)](https://tailwindcss.com)
[![Groq LLaMA 3.3](https://img.shields.io/badge/LLM-Groq%20LLaMA%203.3%2070B-F55036)](https://groq.com)
[![ChromaDB](https://img.shields.io/badge/Vector%20Store-ChromaDB%200.5-purple)](https://trychroma.com)
[![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL%2016-336791?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)
[![Tests](https://img.shields.io/badge/Tests-160%20Passing-brightgreen)](backend/)

---

## 📑 Table of Contents

- [Key Features](#-key-features)
- [System Architecture & Data Flow](#-system-architecture--data-flow)
- [Core Workflow / Lifecycle](#-core-workflow--lifecycle)
- [Multi-Source Research & RAG Pipeline](#-multi-source-research--rag-pipeline)
- [Personalization & Adaptive Feedback Engine](#-personalization--adaptive-feedback-engine)
- [Tech Stack](#-tech-stack)
- [Project Directory Structure](#-project-directory-structure)
- [Getting Started](#-getting-started)
  - [Prerequisites](#prerequisites)
  - [Environment Configuration](#environment-configuration)
  - [Option 1: Local Development (Recommended)](#option-1-local-development-recommended)
  - [Option 2: Docker Compose Deployment](#option-2-docker-compose-deployment)
- [Running Automated Tests](#-running-automated-tests)
- [API Reference](#-api-reference)
- [Troubleshooting & FAQs](#-troubleshooting--faqs)
- [License & Credits](#-license--credits)

---

## ✨ Key Features

- **🔐 Robust JWT Authentication & Security** — Custom user model, token-based authentication (SimpleJWT) with refresh-token rotation and blacklisting on logout.
- **📋 Adaptive Diagnostic Survey** — AI-tailored surveys generated on-the-fly to gauge prior knowledge, preferred depth, explanation style, and career background (with resilient deterministic fallback).
- **🔎 Multi-Source Autonomous Research Engine** — Aggregates academic and industry sources across Wikipedia, arXiv papers, and Apify web/video scrapers with per-adapter failure isolation.
- **📚 Dynamic AI Curriculum Synthesis** — Groq (LLaMA 3.3 70B Versatile) generates hierarchical learning plans with structured modules, learning objectives, and reading estimates.
- **📖 Grounded RAG Lesson Delivery** — Lessons synthesized strictly from retrieved ChromaDB vector chunks with superscript citations (`[1]`, `[2]`) linked to real reference URLs and interactive Mermaid architecture/flow diagrams.
- **📝 Module Quizzes & Automated Scoring** — Auto-generated multi-choice quizzes with server-side validation against option UUIDs, a 70% passing threshold, instant explanations, and full attempt history.
- **⭐ Multi-Dimensional Session Review** — Post-session feedback capturing ratings across quality, pacing, relevance, and perceived difficulty.
- **🔄 Deterministic Profile Adaptation (Phase 11)** — Cross-session learning signals automatically adapt the learner's difficulty tier and explanation style with a transparent, append-only preference audit history (`LearnerPreferenceHistory`).
- **🎨 Modern Responsive UI** — React 18 SPA styled with Tailwind CSS, dark glassmorphism aesthetic, interactive Mermaid diagram visualizer with zoom/pan controls, and responsive progress tracking.

---

## 🏗️ System Architecture & Data Flow

```
┌──────────────────────────────────────────────────────────────────────────────────┐
│                            Frontend (React 18 + Vite)                            │
│  Tailwind CSS · React Router v6 · Lucide Icons · React-Markdown · Mermaid.js    │
│  [Auth Pages] ───► [Dashboard] ───► [Survey] ───► [Pipeline Orchestrator]        │
│                                                   │                              │
│                                                   ▼                              │
│                                       [Interactive Classroom]                    │
│                                       ├── RAG Lesson Viewer (Citations + Mermaid)│
│                                       ├── Module Quizzes & Scoring               │
│                                       └── Post-Learning Feedback & Review        │
└────────────────────────────────────────┬─────────────────────────────────────────┘
                                         │ Axios Client (JWT + Refresh Interceptor)
                                         ▼
┌──────────────────────────────────────────────────────────────────────────────────┐
│                            Backend (Django 5.1 + DRF)                            │
│                                                                                  │
│  apps/users        → CustomUser model, JWT Auth (register/login/refresh/logout)   │
│  apps/profiles     → LearnerProfile, Preference History, Rule-based Adaptation   │
│  apps/learning     → Sessions, Diagnostic Surveys, Plans, Lessons, Quizzes        │
│  apps/research     → Multi-Source Orchestrator (Wikipedia / arXiv / Apify)        │
│  apps/ai_service   → Groq Client (LLaMA 3.3 70B), Pydantic Schemas, Generators   │
└────────────┬───────────────────────────┬──────────────────────────┬──────────────┘
             │                           │                          │
             ▼                           ▼                          ▼
   PostgreSQL / SQLite               ChromaDB                  Groq Cloud API
  (Authoritative Store)       (Per-Session RAG Embeddings)    (LLaMA 3.3 70B)
```

---

## 🔄 Core Workflow / Lifecycle

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant FE as React Frontend
    participant BE as Django Backend
    participant Groq as Groq LLaMA 3.3
    participant Res as Research Adapters
    participant Vector as ChromaDB
    participant Adapt as Feedback Analyzer

    User->>FE: Enter Topic & Objective
    FE->>BE: POST /api/learning-sessions/
    BE->>Groq: Generate Topic Diagnostic Survey
    BE-->>FE: Return Survey Questions
    User->>FE: Submit Survey Responses
    FE->>BE: POST /api/learning-sessions/{id}/survey/submit/
    BE->>Groq: Formulate Research Plan (Queries & Focus Areas)
    BE->>Res: Run Wikipedia, arXiv, and Apify Scrapers
    Res-->>BE: Normalize Research Sources (PostgreSQL)
    BE->>Vector: Chunk (1000c/200o) & Index Chunks (session_id isolation)
    BE->>Groq: Generate Curriculum (LearningPlan & Modules)
    
    loop For Each Module
        User->>FE: Open Module Lesson
        FE->>BE: POST /api/modules/{id}/lesson/generate/
        BE->>Vector: RAG Retrieve Semantic Chunks
        BE->>Groq: Synthesize Lesson with Inline Citations & Mermaid
        BE-->>FE: Render Markdown Lesson + Diagrams + Citations
        User->>FE: Complete Lesson & Start Quiz
        FE->>BE: POST /api/modules/{id}/quiz/generate/
        BE->>Groq: Generate Quiz with Distractors & Explanations
        User->>FE: Submit Quiz Answers
        FE->>BE: POST /api/modules/{id}/quiz/submit/
        BE-->>FE: Server-Side Score (Pass ≥ 70%) & Explanations
    end

    User->>FE: Submit Post-Session Feedback
    FE->>BE: POST /api/learning-sessions/{id}/feedback/
    BE->>Adapt: Run Deterministic Analyzer (Quiz Scores + Feedback)
    Adapt->>BE: Update LearnerProfile & Append to LearnerPreferenceHistory
    BE-->>FE: Session Marked Completed
```

---

## 🔬 Multi-Source Research & RAG Pipeline

The research engine gathers information across diverse domains with robust error isolation:

| Source | Adapter | Content Gathered | Purpose |
|---|---|---|---|
| **Wikipedia** | `wikipedia` API | Page summaries, definitions, sections, canonical URLs | Foundational principles & overview |
| **arXiv** | `arxiv` API | Academic paper titles, abstracts, authors, PDF links | Deep theoretical rigor & scientific state of the art |
| **Web Search** | Apify Crawler | Real-time web articles, documentation, tutorials | Modern industry best practices & applications |
| **Video Search** | Apify Video Scraper | Video transcripts, titles, channel references | Audio-visual and practical step-by-step perspectives |

### RAG Vector Store & Context Chunking
- **Storage:** Persistent ChromaDB collection (`research_context`).
- **Isolation:** Every chunk is indexed with a `session_id` metadata tag; queries are strictly filtered by `session_id` so user data never bleeds across sessions.
- **Chunking Strategy:** 1000-character windows with a 200-character overlap.
- **Grounding & Citations:** The lesson generator retrieves the top 8 semantic chunks and maps them to bracketed superscript citations `[1]`, `[2]` linked directly to the original web URLs.

---

## 🎯 Personalization & Adaptive Feedback Engine

### 1. Multi-Dimensional Persona
Each user's profile (`LearnerProfile`) maintains:
- **Career Stage:** `EARLY_STUDENT`, `FINAL_YEAR`, `RECENT_GRAD`, `PROFESSIONAL`, `CAREER_SWITCHER`
- **Knowledge Level:** `BEGINNER`, `INTERMEDIATE`, `ADVANCED`
- **Preferred Difficulty:** `BEGINNER` (Gentle), `INTERMEDIATE` (Balanced), `ADVANCED` (Rigorous)
- **Explanation Style:** `CONCEPTUAL`, `CODE_FIRST`, `VISUAL`, `ANALOGY`
- **Primary Goal:** Free-text long-term career or learning objective

### 2. Deterministic Cross-Session Adaptation (Phase 11)
Instead of relying on unpredictable LLM calls for user profile updates, Learning Assistant AI employs a **deterministic, rule-based adaptation analyzer** (`feedback_analyzer.py`) executed at the conclusion of every session:

| Evidence Signal | Trigger Condition | Profile Adaptation Action |
|---|---|---|
| **Feedback Difficulty** | $\ge 2$ unanimous `TOO_HARD` ratings | Lowers `preferred_difficulty` by 1 level |
| **Feedback Difficulty** | $\ge 2$ unanimous `TOO_EASY` ratings | Raises `preferred_difficulty` by 1 level |
| **Quiz Low Performance** | $\ge 3$ quiz attempts with overall average score $< 40\%$ | Lowers `preferred_difficulty` by 1 level |
| **Quiz Mastery** | $\ge 3$ quiz attempts with overall average score $\ge 85\%$ | Raises `preferred_difficulty` by 1 level |
| **Explanation Preference** | User requests `wants_more_examples` or `wants_more_practical` | Switches `explanation_style` to `CODE_FIRST` |

### 3. Append-Only Audit Trail
Every automatic adaptation writes an immutable entry into `LearnerPreferenceHistory` capturing the previous value, new value, source trigger (`FEEDBACK` / `QUIZ_PERFORMANCE`), reason, and associated session ID. Users can review their preference evolution under `/profile`.

---

## 💻 Tech Stack

### Backend
- **Framework:** Python 3.12+, Django 5.1+, Django REST Framework 3.15+
- **Authentication:** `djangorestframework-simplejwt`
- **AI / LLM:** `groq` SDK calling `llama-3.3-70b-versatile`
- **Vector Database:** `chromadb` (Persistent RAG Vector Store)
- **Scrapers & Utilities:** `wikipedia`, `arxiv`, `apify-client`, `beautifulsoup4`, `pydantic v2`
- **Databases:** PostgreSQL 16 (Production / Docker), SQLite (Local Dev fallback)

### Frontend
- **Framework:** React 18.3, Vite 6.1
- **Routing:** React Router DOM v6
- **Styling:** Tailwind CSS 3.4, PostCSS, Lucide React Icons
- **Markdown & Diagramming:** `react-markdown`, `mermaid` 11.16
- **HTTP Client:** Axios with JWT auto-refresh interceptor

---

## 📂 Project Directory Structure

```
Learning Assistant/
├── backend/
│   ├── config/                      # Django project configuration (settings, root urls, wsgi, asgi)
│   ├── apps/
│   │   ├── users/                   # Custom User model, registration, JWT authentication
│   │   ├── profiles/                # LearnerProfile, LearnerPreferenceHistory, Feedback Analyzer
│   │   │   └── services/            # feedback_analyzer.py (Phase 11 deterministic rule engine)
│   │   ├── learning/                # Sessions, Diagnostic Surveys, Plans, Modules, Lessons, Quizzes
│   │   │   └── services/            # survey_generator.py
│   │   ├── research/                # Autonomous research pipeline, scrapers & ChromaDB RAG
│   │   │   └── services/            # wikipedia_service, arxiv_service, apify_service, rag_service
│   │   └── ai_service/              # Groq client, Pydantic schemas, prompt builders, generation engines
│   │       ├── generators/          # survey_engine, research_planner, curriculum_engine, lesson_engine
│   │       └── prompts/             # prompt templates for survey, research, curriculum, lesson, quiz
│   ├── manage.py
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/              # Navbar, ProtectedRoute, MermaidDiagram, Toast, AlertBanner
│   │   ├── context/                 # AuthContext (JWT auth state, user info, login/logout methods)
│   │   ├── pages/                   # Login, Register, Dashboard, NewSession, SurveyPage,
│   │   │                            # SessionDetail, LearnPage, ReviewPage, ProfilePage
│   │   ├── services/                # api.js (Axios instance), authService, sessionService, profileService
│   │   └── router/                  # AppRouter.jsx
│   ├── package.json
│   ├── vite.config.js
│   ├── tailwind.config.js
│   └── Dockerfile
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## 🚀 Getting Started

### Prerequisites

1. **Python 3.12+**
2. **Node.js 18+** & **npm**
3. **Groq API Key** — Available for free at [console.groq.com](https://console.groq.com/keys)
4. **Apify API Token** *(Optional)* — If omitted, web and video research seamlessly fall back to mock data in debug mode.

---

### Environment Configuration

Create a `.env` file in the project root directory (or copy `.env.example`):

```bash
cp .env.example .env
```

Ensure the following variables are configured:

```env
# ==========================================
# Learning Assistant AI - Environment Config
# ==========================================

# Django Configuration
DJANGO_SECRET_KEY=your-secure-django-secret-key
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=*

# AI & LLM Engine
GROQ_API_KEY=gsk_your_groq_api_key_here
GROQ_MODEL=llama-3.3-70b-versatile

# Web & Video Scrapers (Optional)
APIFY_API_TOKEN=your_apify_api_token_here

# Database Configuration (PostgreSQL when USE_POSTGRES=True)
USE_POSTGRES=False
DB_ENGINE=postgresql
DB_NAME=learning_assistant
DB_USER=postgres
DB_PASSWORD=postgres
DB_HOST=localhost
DB_PORT=5432
```

---

### Option 1: Local Development (Recommended)

#### Step 1: Backend Setup
```bash
# 1. Navigate to the project root and activate virtual environment
cd "Learning Assistant"
python -m venv .venv

# On Windows (PowerShell):
.venv\Scripts\activate
# On Linux / macOS:
source .venv/bin/activate

# 2. Install backend dependencies
pip install -r backend/requirements.txt

# 3. Apply database migrations
cd backend
python manage.py migrate

# 4. (Optional) Create superuser for Django Admin
python manage.py createsuperuser

# 5. Start the backend development server
python manage.py runserver 8000
```

#### Step 2: Frontend Setup
In a new terminal:
```bash
# 1. Navigate to frontend directory
cd "Learning Assistant/frontend"

# 2. Install dependencies
npm install

# 3. Start Vite dev server
npm run dev
```

Visit **`http://localhost:5173`** in your browser. The Vite development server automatically proxies `/api` requests to `http://127.0.0.1:8000`.

---

### Option 2: Docker Compose Deployment

Run the complete multi-container setup (PostgreSQL + Django + React) with a single command:

```bash
docker-compose up --build
```

- **Frontend App:** `http://localhost:5173`
- **Backend API:** `http://localhost:8000/api/`
- **Django Admin:** `http://localhost:8000/admin/`
- **PostgreSQL Database:** Port `5432`

To tear down containers and persist data volumes:
```bash
docker-compose down
```

---

### 🔒 Production Deployment Notes

The app defaults to development-friendly settings (`DJANGO_DEBUG=True`, permissive CORS/hosts, Django's dev server). For a real deployment, set in your `.env`:

```env
DJANGO_DEBUG=False
DJANGO_SECRET_KEY=<a unique, unpredictable secret>
DJANGO_ALLOWED_HOSTS=your.domain.com
DJANGO_CORS_ALLOWED_ORIGINS=https://your-frontend.domain.com
```

With `DJANGO_DEBUG=False`:
- The app **fails fast at startup** if `DJANGO_SECRET_KEY` is left at its insecure default, `DJANGO_ALLOWED_HOSTS` is `*`, or `DJANGO_CORS_ALLOWED_ORIGINS` is unset — this is intentional, to prevent an insecure config from silently reaching production.
- The backend Docker image (`docker-entrypoint.sh`) runs database migrations, then starts **gunicorn** instead of the Django dev server (workers via `GUNICORN_WORKERS`, default 3).
- JWT refresh tokens are rotated and blacklisted on every use (`BLACKLIST_AFTER_ROTATION=True`) — a leaked/replayed refresh token stops working the moment the legitimate client refreshes.
- `register`/`login` are rate-limited (`DRF_THROTTLE_AUTH_RATE`, default `10/min`) against brute-force/credential-stuffing.
- Generation endpoints (`/plan/generate/`, `/modules/{id}/lesson/generate/`, `/modules/{id}/quiz/generate/`) refuse to silently discard learner progress (completed lessons, quiz attempt history) on regeneration — they return `409` with `?force=true` required to confirm.

Known limitations not addressed in this pass (see codebase for rationale): the frontend container still serves the Vite dev server rather than a built+nginx-served bundle, and JWT access/refresh tokens are stored in `localStorage` rather than httpOnly cookies — both would require an architecture change beyond a hardening pass.

---

## 🧪 Running Automated Tests

The platform includes a comprehensive test suite covering authentication, survey generation, research orchestrator, RAG indexing, lesson/quiz generators, completion triggers, and Phase 11 deterministic profile adaptation.

```bash
cd backend
python manage.py test apps
```

**Expected Result:**
```text
Ran 160 tests in ~90s
OK
```

To run frontend build checks:
```bash
cd frontend
npm run build
```

---

## 🛠️ API Reference

All protected endpoints require the HTTP Authorization header: `Authorization: Bearer <access_token>`.

### 1. Authentication (`/api/auth/`)
| Method | Endpoint | Description | Request Body |
|---|---|---|---|
| `POST` | `/api/auth/register/` | Register new user account | `{ "username", "email", "password", "password_confirm" }` |
| `POST` | `/api/auth/login/` | Authenticate and obtain JWT pair | `{ "username", "password" }` |
| `POST` | `/api/auth/refresh/` | Refresh expired access token | `{ "refresh" }` |
| `GET` | `/api/auth/me/` | Fetch current user info & profile summary | None |
| `POST` | `/api/auth/logout/` | Blacklist active refresh token | `{ "refresh" }` |

### 2. Learner Profile & History (`/api/profile/`)
| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/profile/learner/` | Retrieve authenticated user's `LearnerProfile` |
| `PATCH` | `/api/profile/learner/` | Update learner preferences (`career_stage`, `preferred_difficulty`, etc.) |
| `GET` | `/api/profile/preference-history/` | View chronological adaptation audit history (`LearnerPreferenceHistory`) |

### 3. Learning Sessions & Survey (`/api/learning-sessions/`)
| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/learning-sessions/` | List all user learning sessions with status badges |
| `POST` | `/api/learning-sessions/` | Create a new session (`topic`, `objective`) & auto-generate survey |
| `GET` | `/api/learning-sessions/{id}/` | Get session details & status |
| `DELETE` | `/api/learning-sessions/{id}/` | Delete session and purge its ChromaDB vector index |
| `GET` | `/api/learning-sessions/{id}/survey/` | Fetch generated diagnostic survey questions |
| `POST` | `/api/learning-sessions/{id}/survey/submit/` | Submit answers, advance session to `IN_PROGRESS`, sync profile |

### 4. Research & RAG Pipeline (`/api/learning-sessions/{id}/research/`)
| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/learning-sessions/{id}/research/plan/` | Groq generates AI research plan with focus areas & search queries |
| `GET` | `/api/learning-sessions/{id}/research/plan/detail/` | Retrieve generated research plan |
| `POST` | `/api/learning-sessions/{id}/research/` | Run multi-source research (Wikipedia, arXiv, Apify) |
| `GET` | `/api/learning-sessions/{id}/research/sources/` | List all retrieved research sources and relevance scores |

### 5. Curriculum, Modules & Lessons
| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/learning-sessions/{id}/plan/generate/` | Chunk sources into ChromaDB and generate structured `LearningPlan` |
| `GET` | `/api/learning-sessions/{id}/plan/` | Get learning plan with module hierarchy |
| `GET` | `/api/learning-sessions/{id}/progress/` | Get completion progress percentage and lesson stats |
| `POST` | `/api/modules/{id}/lesson/generate/` | RAG retrieval + Groq synthesis of markdown lesson with Mermaid & citations |
| `GET` | `/api/modules/{id}/lesson/` | Retrieve generated module lesson |
| `POST` | `/api/lessons/{id}/complete/` | Mark lesson as completed |
| `POST` | `/api/modules/{id}/complete/` | Mark module as completed |

### 6. Quizzes & Feedback
| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/modules/{id}/quiz/generate/` | Generate module assessment quiz |
| `GET` | `/api/modules/{id}/quiz/` | Get module quiz questions and options (without answers) |
| `POST` | `/api/modules/{id}/quiz/submit/` | Submit quiz choices, server-side score (70% pass), return explanations |
| `GET` | `/api/modules/{id}/quiz/attempts/` | Get past quiz attempts and scores for the module |
| `GET` | `/api/learning-sessions/{id}/feedback/` | Get submitted session feedback |
| `POST` | `/api/learning-sessions/{id}/feedback/` | Submit 5-star ratings, complete session, trigger Phase 11 adaptation |
| `PATCH` | `/api/learning-sessions/{id}/feedback/` | Update existing feedback ratings |

---

## ❓ Troubleshooting & FAQs

### 1. `ModuleNotFoundError: No module named 'rest_framework'`
Make sure your virtual environment is active before running Django management commands:
```bash
# Windows
.venv\Scripts\activate
# Linux/macOS
source .venv/bin/activate
pip install -r backend/requirements.txt
```

### 2. Research without Apify Token
If `APIFY_API_TOKEN` is not set in `.env`, the system automatically runs Wikipedia and arXiv searches in live mode, and supplies mock data for web and video sources during `DEBUG=True`. Set an Apify token for live internet scraping.

### 3. ChromaDB SQLite compatibility on Windows / Linux
ChromaDB requires SQLite 3.35+. Modern Python 3.12 installations on Windows and Linux include compatible SQLite binaries out-of-the-box. Vector data is persisted inside `backend/chroma_data/`.

---

## 📄 License & Credits

- **License:** Educational & Open Source.
- **Built with:** Django, React, Groq Cloud, ChromaDB, Tailwind CSS, and Mermaid.js.
