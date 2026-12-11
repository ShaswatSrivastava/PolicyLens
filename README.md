# PolicyLens — AI-Powered Indian Government Scheme Eligibility Assistant

PolicyLens helps Indian citizens discover Central and State government schemes, evaluate eligibility using a **deterministic rule-based reasoning engine**, ask natural-language questions in **Hindi or English**, and generate personalized **verified document checklists**.

---

## Key Capabilities

1. **Deterministic Rule-Based Eligibility Reasoning Engine (`backend/app/services/eligibility_engine.py`)**
   - Evaluates citizen profiles against structured JSON rules stored in PostgreSQL.
   - Supports `>`, `<`, `>=`, `<=`, `==`, `!=`, `in`, `not_in`, `between`, `AND`, `OR`, `NOT`, nested rule trees, and conditional applicability (`relevant_when`).
   - Separates hard **exclusion rules** from inclusion criteria.
   - Uses three-valued logic (`PASS`, `FAIL`, `UNKNOWN`) so **missing information never automatically causes failure** (`POTENTIALLY_ELIGIBLE` instead of `NOT_ELIGIBLE`).
   - Gemini AI explains decisions in Hindi or English but **never overrides** the deterministic engine.

2. **RAG Pipeline with ChromaDB & Multilingual Embeddings (`backend/app/ai/`)**
   - Extracts text from official PDFs (`pypdf`) and curated scheme references, cleans/normalizes English and Devanagari Hindi text, chunks with `RecursiveCharacterTextSplitter`, embeds using `paraphrase-multilingual-MiniLM-L12-v2` (`sentence-transformers`), and persists in ChromaDB with SHA-256 deduplication and source metadata.

3. **LangGraph Multi-Node Assistant Workflow (`backend/app/ai/langgraph_workflow.py`)**
   - Typed `StateGraph` (`AgentState`) with 9 modular nodes and conditional edges:
     `detect_language` → `classify_intent` → `extract_profile` → `retrieve_schemes` → *(conditional)* `evaluate_eligibility` → `retrieve_documents` → `generate_explanation` → `validate_response` → `finalize_response`.

4. **Verified Initial Indian Government Scheme Dataset (`backend/app/database/seed.py`)**
   - **PM-KISAN** (`pmkisan.gov.in`)
   - **Ayushman Bharat PM-JAY** (`pmjay.gov.in`)
   - **Pradhan Mantri Awas Yojana – Urban 2.0 (PMAY-U 2.0)** (`pmay-urban.gov.in`)
   - **PM-USP Central Sector Scheme of Scholarship (NSP)** (`scholarships.gov.in`)
   - **Sukanya Samriddhi Yojana (SSY)** (`nsiindia.gov.in`)
   - **Atal Pension Yojana (APY)** (`npscra.nsdl.co.in`)
   - **PM SVANidhi** (`pmsvanidhi.mohua.gov.in`)

5. **Premium SaaS Frontend (`frontend/`)**
   - React + Vite + TypeScript + Tailwind CSS + Lucide icons + React Hook Form + Zod + Axios + React Router.
   - Bilingual UI (`EN` / `हिन्दी`), Landing Page, Personalized Dashboard, Explore Schemes, Scheme Details, Multi-Step Eligibility Checker, Streaming AI Assistant with inline Scheme Cards & Citations, and Document Checklist Generator.

---

## Architecture & Data Flow

```
Citizen Browser (React + Vite + TypeScript)
   │
   ├── REST / SSE (Axios + JWT Bearer Auth) ──▶ FastAPI Backend (Python)
   │                                              │
   │                                              ├── Auth & Profiles (bcrypt + PyJWT)
   │                                              ├── Deterministic Eligibility Engine
   │                                              ├── Checklist & Scheme Services
   │                                              ├── LangGraph Workflow
   │                                              │     ├── ChromaDB + Multilingual Embeddings
   │                                              │     └── Google Gemini (via LangChain)
   │                                              ▼
   │                                           PostgreSQL (SQLAlchemy 2.0 + Alembic)
```

---

## Project Structure

```text
PolicyLens/
├── backend/
│   ├── app/
│   │   ├── ai/                  # Embeddings, ChromaDB vector store, PDF ingestion, LangGraph workflow
│   │   ├── api/routes/          # auth, schemes, eligibility, chatbot, documents, checklists
│   │   ├── core/                # Pydantic Settings config & bcrypt/JWT security
│   │   ├── database/            # SQLAlchemy engine & verified seed dataset
│   │   ├── models/              # ORM models (Users, Profiles, Schemes, Rules, Docs, Checklists, Chats)
│   │   ├── schemas/             # Pydantic v2 request/response schemas
│   │   └── services/            # Deterministic eligibility engine, RAG, Gemini, checklists
│   ├── migrations/              # Alembic database migrations (0001_initial_schema)
│   ├── tests/                   # Pytest suite (engine, auth, schemes, checklists, RAG, LangGraph)
│   ├── .env.example
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/          # Reusable UI primitives, Navbar, Footer, ProtectedRoute
│   │   ├── context/             # AuthContext, LanguageContext (EN/HI)
│   │   ├── layouts/             # MainLayout
│   │   ├── pages/               # Landing, Auth, Dashboard, Explore, Details, Checker, Assistant, Checklists
│   │   ├── services/            # Typed Axios API client
│   │   └── types/               # TypeScript interfaces
│   ├── .env.example
│   ├── Dockerfile
│   └── package.json
├── docker-compose.yml
└── README.md
```

---

## Local Setup & Running Instructions

### Option A: Docker Compose (Recommended for PostgreSQL + Backend + Frontend)

1. Copy environment templates:
   ```bash
   cp backend/.env.example backend/.env
   cp frontend/.env.example frontend/.env
   ```
2. Add your `GEMINI_API_KEY` and a strong `SECRET_KEY` inside `backend/.env`.
3. Start all services:
   ```bash
   docker compose up --build
   ```
4. Open:
   - Frontend: `http://localhost:5173`
   - Backend Swagger API Docs: `http://localhost:8000/docs`

### Option B: Run Locally Without Docker

#### 1. Backend (FastAPI + PostgreSQL + Alembic)
1. Create and configure `backend/.env` from `backend/.env.example`:
   - Set `DATABASE_URL` to your PostgreSQL instance:
     `postgresql+psycopg://policylens:policylens_password@localhost:5432/policylens`
     *(Note: For quick local evaluation without PostgreSQL installed, you may temporarily set `DATABASE_URL=sqlite:///./data/policylens_dev.db`)*
   - Set `GEMINI_API_KEY` from [Google AI Studio](https://aistudio.google.com/). *(If omitted, PolicyLens runs transparently in deterministic RAG fallback mode without fabricating LLM output.)*
2. Create virtual environment and install dependencies:
   ```bash
   cd backend
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # macOS/Linux:
   source .venv/bin/activate

   pip install -r requirements.txt
   ```
3. Run Alembic database migrations:
   ```bash
   alembic upgrade head
   ```
4. Start the FastAPI server:
   ```bash
   uvicorn app.main:app --reload --port 8000
   ```
   Swagger UI will be available at `http://localhost:8000/docs`.

#### 2. Frontend (React + Vite + TypeScript)
```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```
Open `http://localhost:5173`.

---

## Running Automated Tests

From `backend/`:
```bash
pytest -v
```
Tests verify:
- Deterministic eligibility evaluation (`PM-KISAN`, `PM-JAY`, `PMAY-U 2.0`, `PM-USP CSSS`, `Sukanya Samriddhi`, `APY`, `PM SVANidhi`)
- Boundary values (income & age limits), nested `AND`/`OR` trees, and hard exclusions
- Missing information handling (`UNKNOWN` -> `POTENTIALLY_ELIGIBLE`)
- Bcrypt password hashing & JWT-protected routes
- Checklist generation and progress recalculation
- ChromaDB RAG ingestion, SHA-256 deduplication, and retrieval
- LangGraph workflow execution in English and Hinglish/Hindi

---

## Demo Account (Development Seed)
- **Email:** `demo@policylens.in`
- **Password:** `DemoPass@123`

---

## Disclaimer
PolicyLens provides preliminary eligibility guidance and document preparation assistance based on verified scheme guidelines. It is not an official government portal; always confirm final eligibility and submit applications on the official government portals linked within each scheme.
