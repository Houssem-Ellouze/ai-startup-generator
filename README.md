# AI Startup Generator (MVP)
Idée → analyse + SWOT, Business Model Canvas, roadmap (modifiables, export PDF).

## Lancement
1. `cp .env.example .env` puis renseigner OPENAI_API_KEY, OPENAI_MODEL, SECRET_KEY
2. `docker compose up --build` (API : http://localhost:8000/docs)
3. `cd frontend && npm install && npm start` (http://localhost:4200)

Tests : `cd backend && pip install -r requirements.txt pytest && pytest`

## Pas encore inclus
Concurrents, marketing, specs, architecture, finances, DOCX, recherche web,
rate limiting, Alembic, ARQ + Redis (ici BackgroundTasks : une génération
interrompue par un redémarrage peut être relancée), SSE (ici polling), Chart.js, Tailwind.
Les résultats du LLM sont des hypothèses à vérifier.
