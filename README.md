# E-QUIZ

E-QUIZ est une plateforme de quiz et de devoirs. Les professeurs organisent les modules et les chapitres, déposent des supports et créent des devoirs (saisie manuelle, fichier JSON ou génération IA à partir des chapitres). Les étudiants voient les activités des modules auxquels ils sont affectés.

| Composant | Rôle |
|---|---|
| `frontend/` | Interface Next.js et session Supabase |
| `backend/` | API Django REST, contrôle des accès, correction et historique |
| PostgreSQL | Comptes applicatifs, affectations, devoirs et copies |
| Supabase | Authentification et bucket privé des PDF |

Les nouveaux modules permettent d’affecter toute la promotion ou des étudiants sélectionnés. Le responsable peut ajouter des collaborateurs habilités à gérer les chapitres, les supports et les devoirs. Les réglages d’accès, les orientations du module et son archivage relèvent du responsable.

Un devoir publié a une échéance et une seule remise par destinataire. Les étudiants s’entraînent librement : ils choisissent un module, des chapitres, des orientations, une difficulté et un nombre de questions, puis le modèle local rédige le quiz à partir des cours analysés. Les supports PDF restent disponibles dans les chapitres.

- [Installation locale](INSTALLATION.md)
- [Migrations et restauration](MIGRATIONS.md)
- [Production Railway](DEPLOIEMENT.md)
- [Format JSON des questions](JSON_QUESTION_SCHEMA.md)
- [Notebook d’installation et de validation](EQUIZ_INSTALLATION_MIGRATIONS_TESTS_DEPLOIEMENT.ipynb)

## Modèles locaux (Ollama)

```powershell
ollama pull qwen3.5:4b
ollama pull qwen3-embedding:0.6b
```

Les questions sont générées à partir de passages extraits des PDF, avec la source citée. La recherche sémantique des passages (`backend/academics/rag/retrieval.py`) est écrite mais pas encore branchée à la génération.
