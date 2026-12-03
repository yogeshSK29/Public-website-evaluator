# AI-Powered Digital Accessibility Evaluation and Improvement System for Public Websites

> **Enterprise Platform Reference & Technical Architecture Guide**  
> An automated, intelligent digital accessibility scanning and remediation platform designed for public-service portals, government platforms, educational institutions, and healthcare systems based on **WCAG 2.2 Level A and AA** standards.

---

## 1. System Architecture Overview

The system is designed with a decoupled, high-security client-server architecture:

```
[ User Browser / Public Auditor ]
               │
               ▼ HTTP (REST / JSON)
┌─────────────────────────────────────────────────────────────┐
│                      REACT FRONTEND                         │
│   • React 18 + Vite (SPA)                                   │
│   • Tailwind CSS (WCAG-accessible UI styling)               │
│   • Lucide React (Accessible iconography)                   │
│   • Recharts (Compliance analytics & score charts)          │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼ Proxy (/api -> :8000)
┌─────────────────────────────────────────────────────────────┐
│                      FASTAPI BACKEND                        │
│   • FastAPI + Uvicorn ASGI Server                           │
│   • Pydantic v2 (Input validation & SSRF security checks)   │
│   • SQLAlchemy ORM + SQLite (Scan history & metrics)        │
│   • ReportLab (PDF compliance certificate generation)       │
├──────────────────────────────┬──────────────────────────────┤
│  Accessibility Engine        │  AI Remediation Engine       │
│  • Playwright (Chromium)     │  • Google Gemini 1.5 Flash   │
│  • axe-core injection        │  • Contextual WCAG fix code  │
│  • DOM node isolation        │  • Plain-English impact      │
└──────────────────────────────┴──────────────────────────────┘
```

---

## 2. Directory Structure

```
Digital_Accessibility_Evaluator/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   └── routes.py             # API routers & endpoints
│   │   ├── core/
│   │   │   ├── __init__.py
│   │   │   ├── config.py             # Pydantic BaseSettings & env configs
│   │   │   └── security.py           # SSRF protection, URL validation
│   │   ├── db/
│   │   │   ├── __init__.py
│   │   │   ├── database.py           # SQLAlchemy engine & session maker
│   │   │   └── models.py             # ORM models (Scan, Violation, AIRecommendation)
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   ├── health_schema.py      # Health check schemas
│   │   │   └── scan_schema.py        # Scan request/response validation schemas
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── scanner.py            # Playwright + axe-core scanning service
│   │   │   ├── ai_service.py         # Google Gemini integration service
│   │   │   └── report_generator.py   # ReportLab PDF report generation
│   │   ├── __init__.py
│   │   └── main.py                   # FastAPI application factory & CORS
│   ├── tests/
│   │   └── __init__.py
│   ├── .env                          # Local environment variables
│   ├── .env.example                  # Template environment variables
│   └── requirements.txt              # Pinned backend dependencies
├── frontend/
│   ├── public/
│   │   └── favicon.svg               # Application icon
│   ├── src/
│   │   ├── assets/                   # Static logos and illustrations
│   │   ├── components/               # Reusable UI components (Sidebar, Navbar, Cards)
│   │   ├── pages/                    # Application pages (Scanner, Dashboard, History, Compare)
│   │   ├── services/
│   │   │   └── api.js                # Axios REST client with proxy support
│   │   ├── App.jsx                   # Main layout and view router
│   │   ├── index.css                 # Tailwind directives & base styles
│   │   └── main.jsx                  # Vite React entrypoint
│   ├── index.html                    # Root HTML document
│   ├── package.json                  # Frontend dependencies and scripts
│   ├── postcss.config.js             # PostCSS Tailwind config
│   ├── tailwind.config.js            # Tailwind theme colors and WCAG palettes
│   └── vite.config.js                # Vite build and dev server config
├── .gitignore                        # Git exclusion rules
└── README.md                         # Project documentation
```

---

## 3. Technology Stack & Compatible Versions

| Component | Technology | Version | Purpose |
| :--- | :--- | :--- | :--- |
| **Language** | Python | 3.12+ | Backend runtime |
| **Framework** | FastAPI | >=0.115.0 | Async high-performance REST API |
| **ASGI Server**| Uvicorn | >=0.32.0 | Async server runtime |
| **Validation** | Pydantic | >=2.10.0 | Request parsing, strict schemas |
| **Database** | SQLAlchemy | >=2.0.35 | Relational database ORM (SQLite) |
| **Scanner** | Playwright | >=1.49.0 | Headless browser rendering |
| **Test Rules** | axe-core | 4.10+ | Industry-standard WCAG 2.2 engine |
| **AI Engine** | Google Gemini | 1.5 Flash | AI-powered code fixes & explanations |
| **Reports** | ReportLab | >=4.2.0 | Executive PDF report generation |
| **Frontend** | React | 18.3.1 | Declarative component UI |
| **Build Tool** | Vite | 6.1+ | Ultra-fast HMR and bundling |
| **Styling** | Tailwind CSS | 3.4.17 | Accessible utility-first design system |
| **Charts** | Recharts | 2.15.0 | Interactive compliance visualizations |
| **Icons** | Lucide React | 0.475.0 | Clean accessible UI iconography |

---

## 4. How to Run the Application

### A. Backend Setup
1. Open a terminal in `backend/`:
   ```bash
   cd backend
   ```
2. Activate the virtual environment:
   - **Windows (PowerShell):**
     ```powershell
     .\venv\Scripts\Activate.ps1
     ```
   - **Windows (CMD):**
     ```cmd
     venv\Scripts\activate.bat
     ```
   - **Linux / macOS:**
     ```bash
     source venv/bin/activate
     ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Start the FastAPI development server:
   ```bash
   uvicorn app.main:app --reload --port 8000
   ```
5. Interactive API documentation is available at:  
   👉 [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) (Swagger UI)  
   👉 [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc) (ReDoc)

### B. Frontend Setup
1. Open a second terminal in `frontend/`:
   ```bash
   cd frontend
   ```
2. Install frontend dependencies:
   ```bash
   npm install
   ```
3. Start the Vite development server:
   ```bash
   npm run dev
   ```
4. Access the web application:  
   👉 [http://127.0.0.1:5173](http://127.0.0.1:5173)

---

## 5. Architectural & Technical FAQ

1. **Why use Playwright instead of simple `requests` or `BeautifulSoup`?**  
   Modern websites use dynamic client-side rendering (React, Angular, Vue). `requests` only downloads raw HTML before JavaScript executes. Playwright launches a headless browser, executes JavaScript, waits for the DOM to settle, and accurately audits dynamic accessibility states.

2. **Why keep the AI key on the backend?**  
   Putting API keys in frontend code exposes them to anyone using browser developer tools. By proxying AI requests through the FastAPI backend, keys remain securely stored in environment variables, and the backend can sanitize requests before sending them to Gemini.

3. **How does axe-core test against WCAG?**  
   axe-core evaluates the rendered DOM tree against documented WCAG 2.2 Level A and AA Success Criteria, identifying specific elements violating rules like contrast ratio, missing labels, and broken landmark hierarchies.
