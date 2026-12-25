# Déploiement Railway

Préparer d’abord un environnement de préproduction avec Supabase et des utilisateurs de test. L’application utilise deux services Railway. La base PostgreSQL, les sessions Supabase Auth et le bucket privé restent sur Supabase.

| Service | Répertoire racine | Réglages |
|---|---|---|
| API Django | `/backend` | Dockerfile fourni, démarrage via `railway_start.py`, contrôle `/api/health/` |
| Interface Next.js | `/frontend` | Dockerfile fourni, port 3000, contrôle `/login` |

Le backend utilise `config.settings_railway`. Reprendre les variables de `backend/.env.example` en utilisant les valeurs production enregistrées dans Railway. Renseigner `EQUIZ_FRONTEND_ORIGINS` avec les origines HTTPS autorisées séparées par des virgules. Configurez `DB_SSL_ROOT_CERT` avec le chemin CA de l’environnement ou `system` quand la chaîne de certificats est reconnue par libpq. Vérifiez la connexion en SSL avec vérification d’hôte. Gardez la clé de stockage côté backend.

Les trois variables `NEXT_PUBLIC_*` de `frontend/.env.local.example` sont nécessaires à la **construction**. Remplacer l’URL API de l’exemple par l’origine HTTPS du backend. Ne fournir que la clé Supabase publiable au frontend.

## Préparation et déploiement supervisé

1. Sauvegarder la base Supabase et vérifier la restauration sur une base séparée. Le dump PostgreSQL ne contient pas les octets des PDF entreposés dans Storage.
2. Vérifier le plan sur la connexion de migration `python manage.py migrate --plan --settings=config.settings_railway`. Ce rôle doit être propriétaire des tables modifiées et pouvoir définir les protections. Le rôle Django de service garde ses droits d’exécution limités.
3. Après autorisation, sur la connexion de migration, exécuter `python manage.py migrate --noinput --settings=config.settings_railway`, puis `python manage.py migrate --check --settings=config.settings_railway`. Le démarrage normal ne migre pas automatiquement.
4. Déployer les deux services compatiblement et vérifier les logs. Conserver le numéro de révision et la sauvegarde qui permettent un retour arrière.
5. Contrôler `/api/health/`, `/login`, le modèle JSON téléchargeable, le dépôt d’un PDF de test, l’affectation ciblée et le refus d’accès d’un étudiant hors sélection. Vérifier les protections des nouvelles tables sur le projet Supabase de préproduction.

Railway peut exécuter une commande avant le déploiement. N’activez ce mécanisme qu’avec un rôle de migration injecté pour cette étape et une procédure de validation approuvée. Aucun service IA ni worker d’analyse de PDF n’est requis.

Sources Railway officielles [Dockerfiles](https://docs.railway.com/builds/dockerfiles) et [commandes avant déploiement](https://docs.railway.com/deployments/pre-deploy-command).
