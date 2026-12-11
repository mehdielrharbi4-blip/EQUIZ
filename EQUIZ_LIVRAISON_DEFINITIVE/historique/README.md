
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

## Database infrastructure

- Provider: Supabase
- Environment: equiz-dev
- Region: Frankfurt (eu-central-1)
- Engine: PostgreSQL
- Driver: Psycopg 3.3.9
- Connection: Direct IPv6
- Port: 5432
- SSL mode: verify-full
- TLS 1.3: verified
- Vector extension: pgvector
- Extension schema: extensions

## Validation

- Frontend lint: passed
- TypeScript checks: passed
- Frontend production build: passed
- Backend health API: passed
- Backend automated tests: 2/2 passed
- PostgreSQL connection: passed
- TLS encryption: passed
- pgvector cosine distance: passed

## Pending implementation

- Database models and migrations
- Supabase authentication
- User roles and permissions
- PDF storage
- Frontend/backend integration
- RAG and AI generation
