# Major Project

Full-stack starter for the Human Performance Intelligence Platform.

## Stack
- Frontend: React (Vite)
- Backend: Flask (app factory) + MongoDB

## Structure
- frontend/ - React (Vite) app: Sleep, Circadian, Fitness, Mental Wellness, and Insights pages
- backend/
  - app/routes/ - one Flask blueprint per domain (sleep, fitness, mental, insights, core)
  - app/sleep_inference.py, app/sleep_timing.py - CNN-BiLSTM stage classifier + circadian analytics
  - app/hrv.py - HRV metrics (RMSSD/SDNN) and rule-based workout-intensity classification
  - app/sentiment.py - lexicon-based sentiment scoring for mood-journal text
  - app/scoring.py, app/plotting.py, app/reports.py - sleep score + PDF report generation
  - app/seed.py - procedurally generates sample sleep/fitness/mood logs for demos (see below)
  - evaluate_model.py - confusion matrix / per-class F1 / Cohen's kappa against a labeled dataset
  - test_*.py - unit tests (sleep timing, HRV, sentiment)

## Quick start

### Backend
1. Create a virtual environment and install dependencies:
	```bash
	cd backend
	python -m venv .venv
	.venv\Scripts\activate
	pip install -r requirements.txt
	```
2. (Optional) create your environment file:
	```bash
	copy .env.example .env
	```
	Leaving `MONGO_URI` empty is fine - see "Database & demo data" below.
3. Run the API:
	```bash
	python run.py
	```
4. Verify the API is running:
	- http://localhost:5000/api/health - also reports which database mode is active

### Frontend
1. Install dependencies:
	```bash
	cd frontend
	npm install
	```
2. Start the dev server:
	```bash
	npm run dev
	```

The Vite dev server proxies `/api` to `http://localhost:5000`.

## Database & demo data

- If `MONGO_URI` is not set, the backend automatically falls back to an
  in-memory MongoDB-compatible database (`mongomock`) and seeds it on
  startup with ~14 days of sample sleep sessions (with full hypnograms),
  workouts, and mood entries. This is what makes the dashboard tabs and
  the Sleep hypnogram show data immediately without any setup - no
  MongoDB install required for local dev/demo. Data resets whenever the
  server restarts.
- The frontend uses a stable per-browser demo user id
  (`demo-user-001`, see `frontend/src/lib/userId.js`) so a fresh browser
  automatically lines up with the seeded data.
- Every seeded value is generated procedurally (randomized within
  physiologically plausible ranges) and passed through the same
  scoring/HRV/sentiment functions the live API uses - none of it is a
  fixed, hardcoded metric.
- To use a real, persistent MongoDB instead (local `mongod` or MongoDB
  Atlas), set `MONGO_URI` in `.env`. Auto-seeding is skipped in that case;
  run `python seed_sample_data.py` manually if you want the same kind of
  sample data there too.

## Implemented
- Sleep: EDF upload, CNN-BiLSTM stage prediction, an interactive hypnogram
  and raw-EEG preview chart, sleep score, PDF report, and session history
  (each analyzed recording is saved to `/api/sleep/sessions` and shown in
  a session list you can click through)
- Circadian: chronotype estimation, sleep-onset/final-awakening detection, multi-night analysis
- Fitness: workout logging with real RMSSD/SDNN computed from raw IBI data and a rule-based
  intensity classifier (`app/hrv.py`)
- Mental Wellness: mood/journal logging with automatic sentiment scoring (`app/sentiment.py`)
- Insights: cross-domain sleep/recovery correlation and a stress-signal detector, each with a
  plain-language explanation, surfaced on a new `/dashboard/insights` page
- Model evaluation: `evaluate_model.py` computes accuracy, per-class precision/recall/F1, and
  Cohen's kappa against a labeled `.npz` dataset and saves a confusion-matrix plot; inference
  responses now include per-epoch confidence and low-confidence flags
- Responsive layout: dashboard sidebar collapses to a horizontal scrollable nav on tablet/mobile,
  and chart/metric grids reflow down to a single column on narrow screens

## Possible next steps
- Add authentication in place of the per-browser demo `user_id`
- Point `MONGO_URI` at a real MongoDB for persistent, multi-user storage