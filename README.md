# E-QUIZ

E-QUIZ est une plateforme de quiz et de devoirs. Les professeurs organisent les modules et les chapitres, déposent des supports et alimentent les banques de questions. Les étudiants voient les activités des modules auxquels ils sont affectés.

| Composant | Rôle |
|---|---|
| `frontend/` | Interface Next.js et session Supabase |
| `backend/` | API Django REST, contrôle des accès, correction et historique |
| PostgreSQL | Comptes applicatifs, affectations, banques et copies |
| Supabase | Authentification et bucket privé des PDF |

Les nouveaux modules permettent d’affecter toute la promotion ou des étudiants sélectionnés. Le responsable peut ajouter des collaborateurs habilités à gérer les chapitres, les supports, les banques et les activités. Les réglages d’accès, les orientations du module et son archivage relèvent du responsable.

Un devoir ou un quiz publié a une échéance et une seule remise par destinataire. L’entraînement est lancé par l’étudiant depuis les chapitres autorisés. Les deux parcours utilisent les banques. Les supports PDF restent disponibles dans les chapitres.

- [Installation locale](INSTALLATION.md)
- [Migrations et restauration](MIGRATIONS.md)
- [Production Railway](DEPLOIEMENT.md)
- [Format de la banque JSON](JSON_QUESTION_SCHEMA.md)
- [Notebook d’installation et de validation](EQUIZ_INSTALLATION_MIGRATIONS_TESTS_DEPLOIEMENT.ipynb)
