# Major Project

Full-stack starter for the Human Performance Intelligence Platform.

## Stack
- Frontend: React (Vite)
- Backend: Flask (app factory) + MongoDB

## Structure
- frontend/
- backend/

## Quick start

### Backend
1. Create a virtual environment and install dependencies:
	```bash
	cd backend
	python -m venv .venv
	.venv\Scripts\activate
	pip install -r requirements.txt
	```
2. Create your environment file:
	```bash
	copy .env.example .env
	```
3. Run the API:
	```bash
	python run.py
	```
4. Verify the API is running:
	- http://localhost:5000/api/health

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

## Next milestones
- Replace the landing UI with routes for Sleep, Fitness, Mental Wellness, and Insights
- Add MongoDB collections and Flask routes for uploads, logs, and analytics
- Connect the CNN staging pipeline and HRV analytics services