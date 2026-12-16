# Migrations et sauvegardes

Les migrations historiques restent dans `backend/academics/migrations/`. Depuis une installation vide sous PostgreSQL, l’historique exige l’extension pgvector.

| Migration | Effet |
|---|---|
| `0015_chapter_banks_and_access` | Affectations individuelles, collaborateurs, destinataires et banques de chapitre. Les modules historiques gardent le mode promotion. |
| `0016_assignment_snapshots` | Types d’activité, réserve figée au brouillon et ordre figé par étudiant. |
| `0017_bank_private_tables` | Protection PostgreSQL des nouvelles tables et de leurs séquences. SQLite saute cette étape spécifique à PostgreSQL. |

Aucune conversion automatique ne transforme l’ancienne réserve par document en banque officielle. Les documents, devoirs publiés, remises et tentatives existantes restent conservés. Les anciens brouillons sont consultables. Ils peuvent être recréés depuis une banque de chapitre.

## Local avec Docker Compose

```powershell
docker compose --env-file backend/.env -f compose.local.yaml exec -T postgres pg_dump -U equiz -d equiz -Fc -f /tmp/equiz-avant.dump
docker compose --env-file backend/.env -f compose.local.yaml cp postgres:/tmp/equiz-avant.dump ./equiz-avant.dump
.\.venv\Scripts\python.exe backend/manage.py showmigrations academics --settings=config.settings_local
.\.venv\Scripts\python.exe backend/manage.py migrate --plan --settings=config.settings_local
.\.venv\Scripts\python.exe backend/manage.py migrate --settings=config.settings_local
.\.venv\Scripts\python.exe backend/manage.py migrate --check --settings=config.settings_local
```

Adapter `-U` et `-d` si les noms locaux diffèrent des exemples. En production, journaliser la révision de code, les migrations précédentes et le contenu du plan. Vérifier la lisibilité de la sauvegarde avec `pg_restore --list` et tester sa restauration sur une base séparée.

Pour revenir en arrière, préférer la restauration de la sauvegarde sur une nouvelle base et une remise en service contrôlée de la version correspondante. Ne relancez pas l’ancienne application contre une base comportant des affectations sélectives actives. Les règles d’accès de l’ancienne version étaient différentes. Le retour arrière par Django n’est pas fourni pour le durcissement RLS afin d’éviter de réexposer les tables.
