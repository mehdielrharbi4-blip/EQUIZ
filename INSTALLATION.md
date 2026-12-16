# Installation locale

## Prérequis

Python 3.12 ou 3.13, Node.js 22, npm et Docker Compose pour PostgreSQL 17 avec pgvector. Pour une connexion réelle, utiliser un projet Supabase de test réservé à E-QUIZ. Les tests hors ligne utilisent SQLite et des réponses simulées aux services externes.

Décompresser l’archive dans un dossier accessible en écriture. Exécuter les commandes depuis sa racine.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
npm.cmd --prefix frontend ci
Copy-Item backend/.env.example backend/.env
Copy-Item frontend/.env.local.example frontend/.env.local
```

Sous Linux ou macOS, utiliser `.venv/bin/python`, `npm` et `cp`. N’écrasez pas les fichiers d’environnement déjà configurés.

| Fichier | Valeurs à renseigner |
|---|---|
| `backend/.env` | `DJANGO_SECRET_KEY`, `DB_PASSWORD`, `SUPABASE_URL`, `SUPABASE_JWT_ISSUER`, `SUPABASE_JWKS_URL` et `EQUIZ_SUPABASE_SECRET_KEY` si les PDF sont utilisés |
| `frontend/.env.local` | `NEXT_PUBLIC_SUPABASE_URL` et `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` du projet de test |
| URL locales | Frontend `http://127.0.0.1:3000`. API `http://127.0.0.1:8000`. PostgreSQL `127.0.0.1:55432` |

Pour générer une clé Django locale, utiliser `python -c "import secrets; print(secrets.token_urlsafe(48))"`. L’issuer Supabase se termine par `/auth/v1` et l’URL JWKS par `/auth/v1/.well-known/jwks.json`. Utiliser un projet compatible avec la signature JWT ES256 configurée par E-QUIZ.

```powershell
docker compose --env-file backend/.env -f compose.local.yaml up -d --wait
.\.venv\Scripts\python.exe backend/manage.py migrate --plan --settings=config.settings_local
.\.venv\Scripts\python.exe backend/manage.py migrate --settings=config.settings_local
.\.venv\Scripts\python.exe backend/manage.py runserver 127.0.0.1:8000 --settings=config.settings_local
```

Dans un deuxième terminal démarrer `npm.cmd --prefix frontend run dev -- --hostname 127.0.0.1`.

Pour activer le dépôt PDF sur le projet Supabase de test, préparer le bucket privé `equiz-documents` au moyen de `.\.venv\Scripts\python.exe backend/manage.py shell --settings=config.settings_local -c "from academics.document_storage import ensure_bucket; ensure_bucket()"`.

Les comptes Supabase doivent être associés aux utilisateurs Django par `auth_user_id`. Avec une base locale neuve, créer des comptes de test dans Supabase puis utiliser le notebook pour inscrire leurs UUID dans la base locale. Pour tester les modules, renseigner la promotion et l’autorisation du professeur depuis l’espace administrateur. N’utilisez que des comptes et documents de test.

L’API doit répondre avec un statut HTTP 200 sur `/api/health/`. Ouvrir `/login` et essayer un compte associé. Les tests hors ligne et les commandes de démarrage figurent aussi dans le notebook.

Pour activer la synthèse IA dans les statistiques enseignant, renseigner `GEMINI_API_KEY` dans `backend/.env`. `EQUIZ_STATS_GEMINI_MODEL` permet de choisir le modèle. À la demande de l’enseignant, seuls les résultats agrégés et les énoncés des questions les plus mal répondues sont transmis au service.
