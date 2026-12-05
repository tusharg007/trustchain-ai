# TrustChain AI ⚖️

Self-auditing loan decision engine for SNH'26 problem **SNH-AI-05**. See [DESIGN.md](DESIGN.md) for the architecture.

## Run the backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env   # optional: add GEMINI_API_KEY, otherwise offline agents run
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs. The first boot downloads UCI German Credit (1000 rows) into `backend/data/`.

## Run the frontend ("Courtroom Noir")

```powershell
cd frontend
npm install
npm run dev   # http://localhost:5173 (proxies /api to :8000)
```

**Views:** Docket (300 sealed cases), Courtroom (exhibits, Prosecution vs. Defence, Judge, verdict stamp,
confidence engine, policy clerk, self-audit, Evidence Board graph, JSON trace with SHA-256), Time Machine
(reveal outcomes, post-mortems, trust deltas), and Learning Lab (assumed vs. learned trust, overconfidence index,
reliability diagram, trend charts).

## Quick demo via API
1. `POST /api/cases/TC-0788/decide`: full courtroom trace
2. `POST /api/batch {"n": 80}`: decide 80 docket cases offline
3. `POST /api/time-machine {"months": 6}`: reveal outcomes, post-mortems, trust update
4. `GET /api/learning`: trust, calibration, overconfidence index
