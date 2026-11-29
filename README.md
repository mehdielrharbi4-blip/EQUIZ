
# E-QUIZ

AI-powered educational assessment platform.

## Architecture

- Frontend: Next.js, React, TypeScript, Tailwind CSS
- UI: shadcn/ui, Base UI, Lucide
- Backend: Python, Django, Django REST Framework
- Database: Supabase PostgreSQL (planned)
- Authentication: Supabase Auth (planned)
- AI: Retrieval-Augmented Generation (planned)

## Project structure

- frontend/ : User interfaces
- backend/ : Business logic and REST API
- rag/ : AI and document processing
- prototype/ : Validated V8 prototype
- docs/ : Technical documentation
- tests/ : Integration tests

## Local services

- Frontend: http://localhost:3000
- Backend: http://127.0.0.1:8000
- Health API: http://127.0.0.1:8000/api/health/

## Git workflow

- main: Validated versions
- develop: Active development
- prototype-v8: Official prototype reference

## Security

Never commit .env files, passwords or private API keys.
