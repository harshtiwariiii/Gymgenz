# GymFlow - Smart Gym Management Platform

GymFlow is a production-minded MVP for multi-tenant gym management. It includes a FastAPI backend, PostgreSQL schema, Next.js frontend, Docker Compose deployment, generated documentation, and architecture diagrams.

## Demo Credentials

- Owner: `owner@gymflow.example.com` / `password123`
- Receptionist: `reception@gymflow.example.com` / `password123`
- Trainer: `trainer@gymflow.example.com` / `password123`
- Member: `member@gymflow.example.com` / `password123`

## Local Backend

```bash
cd Backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m app.seed
uvicorn app.main:app --reload
```

API docs are available at `http://localhost:8000/docs`.

## Local Frontend

```bash
cd Frontend
npm install
npm run dev
```

The app runs at `http://localhost:3000`.

## Docker

```bash
docker compose up --build
```

Services:
- Frontend: `http://localhost:3000`
- Backend: `http://localhost:8000`
- PostgreSQL: `localhost:5432`

## Project Map

- `Backend/`: FastAPI application with repository and service layers.
- `Frontend/`: Next.js SaaS UI.
- `Database/`: PostgreSQL schema, seed SQL, and migrations.
- `Project-Documentation/`: Markdown sources and generated PDFs.
- `Diagrams/`: Mermaid sources and PNG exports.
- `Scripts/`: generation and operations scripts.
