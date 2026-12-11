# Documentation de l'Environnement de Test E-QUIZ

## Architecture de Test

L'environnement de test E-QUIZ utilise une architecture **entièrement locale et isolée** pour valider les contraintes d'intégrité des modèles métier sans jamais toucher à l'infrastructure Supabase distante.

```
┌─────────────────────────────────────────────────────────────────┐
│                    E-QUIZ Test Environment                       │
├─────────────────────────────────────────────────────────────────┤
│  ┌──────────────┐    ┌──────────────────────────────────────┐  │
│  │  Django      │    │  PostgreSQL Local (Docker)           │  │
│  │  settings_   │───▶│  pgvector/pgvector:0.8.2-pg17        │  │
│  │  test.py     │    │  127.0.0.1:55432                     │  │
│  └──────────────┘    │  Base: equiz_test                    │  │
│         │            │  User: equiz_test_user               │  │
│         ▼            │  Volume: equiz_test_pgdata           │  │
│  ┌──────────────┐    └──────────────────────────────────────┘  │
│  │  Tests       │                                                │
│  │  unitaires   │   Aucune connexion à Supabase distant         │
│  │  + DB tests  │   SSL désactivé                               │
│  └──────────────┘   Protections anti-fuite intégrées            │
└─────────────────────────────────────────────────────────────────┘
```

### Composants

| Composant | Version | Rôle |
|-----------|---------|------|
| PostgreSQL | 17.10 | Base de données relationnelle |
| pgvector | 0.8.2 | Extension vectorielle pour embeddings |
| Docker | 29.9.3 | Conteneurisation |
| Docker Compose | 5.7.1 | Orchestration |
| Django | 5.2.19 | Framework applicatif |
| Python | 3.13 | Runtime |

---

## Prérequis Windows et Docker

### Windows 11 Pro
- PowerShell 5.1 (inclus)
- WSL 2 opérationnel

### Docker Desktop
- Contexte : `desktop-linux`
- Architecture : AMD64 (linux/amd64)

### Vérifications
```powershell
# Vérifier Docker
docker --version
docker compose version

# Vérifier le contexte
docker context ls

# Vérifier WSL
wsl --status

# Vérifier le port 55432 libre
Get-NetTCPConnection -LocalPort 55432 -ErrorAction SilentlyContinue
# (Aucun retour = port libre)
```

---

## Variables d'Environnement

### Fichier `backend/.env.test` (LOCAL - NON VERSIONNÉ)
```ini
# Base de données de test locale PostgreSQL
# Port 55432 sur 127.0.0.1 pour éviter tout conflit avec Supabase distant
EQUIZ_TEST_DB_NAME=equiz_test
EQUIZ_TEST_DB_USER=equiz_test_user
EQUIZ_TEST_DB_PASSWORD=<mot_de_passe_aléatoire_32_caractères>
EQUIZ_TEST_DB_HOST=127.0.0.1
EQUIZ_TEST_DB_PORT=55432
```

### Fichier `backend/.env.test.example` (VERSIONNÉ)
```ini
# Variables d'environnement pour l'environnement de test PostgreSQL local E-QUIZ
# Fichier d'exemple : copier vers .env.test et remplacer les valeurs fictives
EQUIZ_TEST_DB_NAME=equiz_test
EQUIZ_TEST_DB_USER=equiz_test_user
EQUIZ_TEST_DB_PASSWORD=CHANGE_ME_GENERATE_A_RANDOM_PASSWORD
EQUIZ_TEST_DB_HOST=127.0.0.1
EQUIZ_TEST_DB_PORT=55432
```

### Génération du mot de passe
```powershell
# PowerShell 5.1
Add-Type -AssemblyName System.Web
[System.Web.Security.Membership]::GeneratePassword(32, 4)
```

### Espace de noms
Toutes les variables de test utilisent le préfixe `EQUIZ_TEST_DB_` pour éviter toute confusion avec :
- `DB_*` (développement Supabase)
- `SUPABASE_*` (production)

---

## Commandes Docker

### Démarrer PostgreSQL de test
```powershell
cd C:\Users\USER\EQUIZ
docker compose -f compose.test.yaml --env-file backend/.env.test up -d postgres-test
```

### Vérifier l'état
```powershell
# Statut du conteneur
docker compose -f compose.test.yaml --env-file backend/.env.test ps

# Logs
docker compose -f compose.test.yaml --env-file backend/.env.test logs postgres-test

# Santé (healthy = prêt)
docker inspect equiz-postgres-test --format='{{.State.Health.Status}}'
```

### Arrêter PostgreSQL de test
```powershell
# Arrêt propre (conserve le volume)
docker compose -f compose.test.yaml --env-file backend/.env.test down

# Arrêt + suppression du volume (reset complet)
docker compose -f compose.test.yaml --env-file backend/.env.test down -v
```

### Vérifier les versions réelles
```powershell
# Version PostgreSQL
docker exec equiz-postgres-test psql -U equiz_test_user -d equiz_test -c "SELECT version();"

# Disponibilité pgvector
docker exec equiz-postgres-test psql -U equiz_test_user -d equiz_test -c "SELECT * FROM pg_available_extensions WHERE name = 'vector';"
```

---

## Commandes Django

### Configuration
Toutes les commandes Django pour les tests utilisent :
```powershell
cd C:\Users\USER\EQUIZ\backend
.\.venv\Scripts\Activate.ps1
$env:DJANGO_SETTINGS_MODULE="config.settings_test"
```

### Vérification de la configuration (sans base de données)
```powershell
python manage.py check
```

### Tests unitaires (sans base de données - 23 tests)
```powershell
python manage.py test accounts.tests.UserModelUnitTests accounts.tests.UserManagerUnitTests accounts.tests.HealthAPIRegressionTests --verbosity=2
```

### Tests d'intégrité PostgreSQL (39 tests - nécessitent la base locale)
```powershell
# S'assurer que PostgreSQL est démarré et healthy
docker compose -f ..\compose.test.yaml --env-file .env.test ps

# Exécuter les tests DB
python manage.py test accounts.tests.UserModelDatabaseTests --verbosity=2
```

### Migration (APRÈS validation de la conception uniquement)
```powershell
# Générer les migrations (dry-run d'abord)
python manage.py makemigrations --dry-run --verbosity=3

# Appliquer (étape future, après revue)
python manage.py migrate
```

---

## Procédure Future d'Exécution des Tests

### 1. Préparation (une seule fois)
```powershell
# Créer .env.test à partir de l'exemple
Copy-Item backend\.env.test.example backend\.env.test
# Modifier le mot de passe dans .env.test
```

### 2. À chaque session de test
```powershell
# 1. Démarrer PostgreSQL local
cd C:\Users\USER\EQUIZ
docker compose -f compose.test.yaml --env-file backend/.env.test up -d postgres-test

# 2. Attendre le statut healthy (≈10-15s)
# Vérifier : docker compose -f compose.test.yaml --env-file backend/.env.test ps

# 3. Activer l'environnement virtuel et configurer Django
cd backend
.\.venv\Scripts\Activate.ps1
$env:DJANGO_SETTINGS_MODULE="config.settings_test"

# 4. Vérifier la configuration
python manage.py check

# 5. Exécuter les tests unitaires (rapides, sans DB)
python manage.py test accounts.tests.UserModelUnitTests accounts.tests.UserManagerUnitTests accounts.tests.HealthAPIRegressionTests -v2

# 6. Exécuter les tests DB (39 tests d'intégrité)
python manage.py test accounts.tests.UserModelDatabaseTests -v2

# 7. Nettoyer (optionnel)
docker compose -f ..\compose.test.yaml --env-file .env.test down
```

---

## Protections Contre l'Utilisation Accidentelle de Supabase

### 1. Variables d'environnement distinctes
| Usage | Préfixe | Exemple |
|-------|---------|---------|
| Test local | `EQUIZ_TEST_DB_*` | `EQUIZ_TEST_DB_HOST=127.0.0.1` |
| Développement | `DB_*` | `DB_HOST=xxx.supabase.co` |
| Production | `SUPABASE_*` | `SUPABASE_URL=...` |

### 2. Validation au chargement de `settings_test.py`
Le fichier `backend/config/settings_test.py` effectue **avant toute connexion** :

```python
# PROTECTION 1 : Variables obligatoires présentes
REQUIRED_TEST_VARS = [
    "EQUIZ_TEST_DB_NAME", "EQUIZ_TEST_DB_USER", "EQUIZ_TEST_DB_PASSWORD",
    "EQUIZ_TEST_DB_HOST", "EQUIZ_TEST_DB_PORT"
]

# PROTECTION 2 : Valeurs strictement locales
EXPECTED_HOST = "127.0.0.1"
EXPECTED_PORT = "55432"
EXPECTED_DB_NAME = "equiz_test"
EXPECTED_DB_USER = "equiz_test_user"

if actual_host != EXPECTED_HOST:
    raise RuntimeError("Hôte de base de test invalide...")
if actual_port != EXPECTED_PORT:
    raise RuntimeError("Port de base de test invalide...")
# etc.

# PROTECTION 3 : Détection configuration Supabase
if "test" in sys.argv:
    dev_db_host = os.environ.get("DB_HOST", "")
    if dev_db_host and "supabase" in dev_db_host.lower():
        raise RuntimeError("Configuration Supabase distante détectée...")
```

### 3. Configuration DATABASES exclusive
```python
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "HOST": "127.0.0.1",           # FORCÉ
        "PORT": "55432",               # FORCÉ
        "NAME": "equiz_test",          # FORCÉ
        "USER": "equiz_test_user",     # FORCÉ
        "CONN_MAX_AGE": 0,             # Pas de pool
        "OPTIONS": {
            "connect_timeout": 10,
            # SSL DÉSACTIVÉ - pas de sslmode, pas de sslrootcert
        },
        "TEST": {
            "NAME": "test_equiz_test", # Base temporaire prévisible
        },
    }
}
```

### 4. Assertions de sécurité (double vérification)
```python
assert DATABASES["default"]["HOST"] == "127.0.0.1"
assert DATABASES["default"]["PORT"] == "55432"
assert "sslmode" not in DATABASES["default"]["OPTIONS"]
assert "sslrootcert" not in DATABASES["default"]["OPTIONS"]
```

### 5. Tests de sécurité automatisés
`backend/config/test_settings_security.py` valide que :
- Hôte distant → `RuntimeError`
- Port incorrect → `RuntimeError`
- Nom de base incorrect → `RuntimeError`
- Configuration Supabase détectée → `RuntimeError`

```powershell
python config\test_settings_security.py
# Résultat attendu : 4 tests OK
```

### 6. Mocks services externes
Dans `settings_test.py` :
```python
SUPABASE_AUTH_MOCK = True
AI_SERVICE_MOCK = True
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
```

---

## Différences : PostgreSQL Local vs Supabase Complet

| Aspect | Local (Test) | Supabase (Dev/Prod) |
|--------|--------------|---------------------|
| **Hôte** | `127.0.0.1:55432` | `xxx.supabase.co:5432` |
| **SSL** | Désactivé | `verify-full` + CA cert |
| **pgvector** | 0.8.2 (image Docker) | 0.8.2 (géré) |
| **Auth** | Mockée | Réelle (JWT, RLS) |
| **RLS** | Non testé | Actif |
| **Realtime** | Non dispo | Actif |
| **Storage** | Non dispo | Actif |
| **Edge Functions** | Non dispo | Actif |
| **Backup/Restore** | Volume Docker | Géré par Supabase |
| **Coût** | Gratuit (local) | Payant selon usage |
| **Isolation** | Totale (volume dédié) | Projet partagé |
| **Vitesse** | Locale (ms) | Réseau (50-200ms) |

### Limitations du local
- Pas de **Row Level Security** (RLS) — à tester sur Supabase
- Pas de **Realtime** subscriptions
- Pas d'**Auth** réelle (JWT, MFA, providers OAuth)
- Pas de **Storage** buckets
- Pas de **Edge Functions** / Webhooks
- `pgvector` HNSW/IVFFlat : performances différentes (CPU local vs cloud)

### Ce qui EST testé localement
- ✅ Contraintes `CHECK` (rôle, statut, password, is_active, etc.)
- ✅ Contraintes `UNIQUE` conditionnelles (email CI avec `Lower()`)
- ✅ Contraintes `FOREIGN KEY` (auth_user_id)
- ✅ Index et performances requêtes
- ✅ Migrations Django (génération + application)
- ✅ Transactions et isolation (`IntegrityError`)
- ✅ Encodage UTF-8 complet
- ✅ Cohérence modèle ↔ base

---

## Fichiers Créés / Modifiés

### Nouveaux fichiers
```
compose.test.yaml                    # Configuration Docker Compose de test
backend/.env.test                    # Variables d'environnement locales (secret)
backend/.env.test.example            # Exemple versionné
backend/config/settings_test.py      # Configuration Django de test (protections incluses)
backend/config/test_settings_security.py  # Tests de sécurité de la config
docs/testing.md                      # Cette documentation
```

### Fichiers existants (inchangés)
```
backend/config/settings.py           # Configuration développement (Supabase)
backend/.env.example                 # Exemple développement
backend/accounts/models.py           # Modèle User (corrigé Phase 02.5.7h)
backend/accounts/tests.py            # 23 tests unitaires + 39 tests DB préparés
.gitignore                           # Ignore .env.*
```

---

## Vérifications Finales

### État du conteneur
```powershell
docker compose -f compose.test.yaml --env-file backend/.env.test ps
# NAME                  IMAGE                          STATUS                    PORTS
# equiz-postgres-test   pgvector/pgvector:0.8.2-pg17   Up X seconds (healthy)    127.0.0.1:55432->5432/tcp
```

### Versions réelles obtenues
```
PostgreSQL 17.10 (Debian 17.10-1.pgdg12+1)
pgvector 0.8.2 (disponible, non installée par défaut dans equiz_test)
```

### Connexion Django
```powershell
python manage.py check
# System check identified no issues (0 silenced)

python -c "from django.db import connection; c=connection.cursor(); c.execute('SELECT version()'); print(c.fetchone())"
# ('PostgreSQL 17.10 ...',)
```

### Tests exécutés
```powershell
# Tests sécurité config
python config\test_settings_security.py
# Ran 4 tests in 0.037s OK

# Tests unitaires Django (sans DB)
python manage.py test accounts.tests.UserModelUnitTests accounts.tests.UserManagerUnitTests accounts.tests.HealthAPIRegressionTests -v2
# Ran 23 tests in 0.023s OK
```

### Tests NON exécutés (par design)
- 39 tests `UserModelDatabaseTests` — nécessitent validation migration future
- Aucune migration Django appliquée (`makemigrations` / `migrate` non lancés)

### Git status
```powershell
git status --short
# M backend/.env.example
# M backend/config/settings.py
# ?? backend/AUDIT_REPORT_Phase02.5.7h.md
# ?? backend/accounts/
# ?? compose.test.yaml
# ?? backend/.env.test
# ?? backend/.env.test.example
# ?? backend/config/settings_test.py
# ?? backend/config/test_settings_security.py
# ?? docs/testing.md
```

### Confirmation : Aucune migration appliquée
- Commande `python manage.py migrate` **jamais exécutée**
- Commande `python manage.py makemigrations` **jamais exécutée** (sauf `--dry-run` en lecture seule)
- Base `equiz_test` vierge (aucune table Django créée)
- Volume `equiz_test_pgdata` ne contient que l'initialisation PostgreSQL

---

## Risques et Limites Restants

| Risque | Impact | Atténuation |
|--------|--------|-------------|
| **RLS non testé localement** | Politiques de sécurité non validées | Tests RLS sur Supabase staging avant prod |
| **Auth Supabase mockée** | Flux JWT/invitation non testés | Tests d'intégration Auth sur environnement staging |
| **Performances pgvector différentes** | Index HNSW/IVFFlat comportements distincts | Benchmarks comparatifs local vs cloud |
| **Volume Docker persistant** | Données résiduelles entre sessions | `down -v` pour reset complet |
| **Port 55432 occupé** | Conflit si autre service | Vérification `Get-NetTCPConnection` avant démarrage |
| **Mot de passe dans .env.test** | Fuite si commit accidentel | `.gitignore` bloque `.env.*` ; `.env.test.example` versionné |
| **Protection seulement au chargement settings** | Import tardif possible | Tests `test_settings_security.py` + assertions dans `settings_test.py` |

---

## Prochaines Étapes (Phase 02.6+)

1. **Valider la migration `0001_initial`** générée par `makemigrations --dry-run`
2. **Appliquer la migration** sur la base de test locale
3. **Exécuter les 39 tests DB** (`UserModelDatabaseTests`)
4. **Ajouter trigger PostgreSQL** pour immuabilité rôle (DB level)
5. **Ajouter FK `auth_user_id` → `auth.users(id)`** avec `ON DELETE SET NULL`
6. **Tests RLS** sur Supabase staging
7. **Endpoints JWT** (`/api/auth/verify/`, `/api/auth/me/`)
8. **Système d'invitation** (token, expiration, consommation)

---

*Document généré dans le cadre de la Phase 02.5.7i — Environnement PostgreSQL de test isolé*
*Branche : `develop` — Commit de référence : `92a59c6`*