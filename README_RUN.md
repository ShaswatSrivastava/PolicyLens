# Running PolicyLens Anytime on Windows

## 1. One-Click Launch (`start-policylens.bat`)
Double-click `start-policylens.bat` in the project root (`c:\Users\Dell\OneDrive\Documents\PolicyLens\start-policylens.bat`).

It automatically:
1. Starts the **FastAPI Backend** (`http://127.0.0.1:8000`) using `backend\.venv\Scripts\uvicorn.exe`.
2. Starts the **Vite React Frontend** (`http://127.0.0.1:5175`).
3. Waits 4 seconds and opens `http://127.0.0.1:5175/` in your default browser.

*(Optional developer split-window diagnostic view is available at `http://127.0.0.1:5175/split-demo.html`.)*

---

## 2. Pin to Desktop or Taskbar
- Right-click `start-policylens.bat` → **Show more options** → **Create shortcut**.
- Drag the shortcut onto your Desktop or pin it to Start.

---

## 3. Auto-Start Whenever Windows Boots (`shell:startup`)
1. Press `Win + R` to open the Run dialog.
2. Type `shell:startup` and press **Enter**.
3. Copy or move your shortcut to `start-policylens.bat` inside that Startup folder.

PolicyLens will now boot automatically whenever you log in to Windows.

---

## 4. Permanent Cloud Deployment (Render / Railway + Vercel)

### Backend (`backend/` via Docker)
- **Option A — Render (1-Click Blueprint):** Open `https://render.com/deploy?repo=https://github.com/ShaswatSrivastava/PolicyLens` (`render.yaml` configures Docker `backend/Dockerfile`, PostgreSQL `policylens-db`, `SECRET_KEY`, and `/api/health`). *(Recommended: Starter instance or Railway >=1 GB RAM for `sentence-transformers` embeddings.)*
- **Option B — Railway:** Connect `https://github.com/ShaswatSrivastava/PolicyLens`, set Root Directory to `backend` (uses `backend/railway.json` + `backend/Dockerfile`), add a PostgreSQL service (`DATABASE_URL`), and set `SECRET_KEY` and `GEMINI_API_KEY`.

### Frontend (`frontend/` on Vercel)
1. Import `https://github.com/ShaswatSrivastava/PolicyLens` on Vercel (`https://vercel.com/new`).
2. Set **Root Directory** to `frontend` (`frontend/vercel.json` handles Vite build + React Router SPA rewrites).
3. Add Environment Variable:
   - `VITE_API_BASE_URL=https://<your-deployed-backend-domain>/api`
4. Deploy — your permanent `https://...vercel.app` URL is automatically allowed by backend `CORS_ORIGIN_REGEX`.
