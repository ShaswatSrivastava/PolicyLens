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
