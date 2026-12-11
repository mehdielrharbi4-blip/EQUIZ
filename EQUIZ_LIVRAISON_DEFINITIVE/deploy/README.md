# E-QUIZ — Déploiement de démonstration (Linux VM)

Base : SIMPLE FINAL + STATISTICS FINAL + UX FINAL + FLUID FINAL + FINAL CLEAN, contrôlés par empreinte. Les cinq SVG de démarrage Next.js non référencés sont omis de cette copie. Aucun fichier source existant modifié. Les tests, migrations, anciens moteurs et prototype V8 sont conservés. Le projet local n'est pas modifié.

## Conditions avant ouverture
- Ce paquet est une préparation non exécutée, pas une mise en production. FreeLLMAPI public indique un usage d'expérimentation personnelle; ne pas ouvrir la génération à d'autres utilisateurs tant que l'usage et les données de cours ne sont pas autorisés par les fournisseurs, l'établissement et la configuration choisie. Pour un vrai service multiutilisateur, une passerelle/solution d'inférence autorisée sera nécessaire; aucun contournement de quota. Ne pas activer des fournisseurs payants. Le flag EQUIZ_FREE_ONLY_FREELLMAPI est un contrôle applicatif et non une garantie de facturation chez les fournisseurs.
- VM Linux avec Docker Engine et Compose v2. Oracle Always Free A1 (si éligible et disponible) ou VM étudiante équivalente; vérifier le prix effectif, disque, IP, trafic. Pas de GPU nécessaire pour l'inférence distante. Pas de garantie d'uptime ou de coût permanent.
- DNS public pointant vers l'IP de la VM. N'ouvrir que 80/443 et SSH restreint à votre IP si possible. Ne pas publier 3000, 8000, 31415. Caddy sert HTTPS. Le frontend et Django partagent le même domaine; aucun CORS global.
- Supabase existant, migration 0009 appliquée. Ne pas relancer des migrations avec le rôle restreint; ne pas utiliser postgres comme rôle d'application. Garder le CA existant et la connexion session (5432), pas le transaction pooler pour le worker qui utilise un verrou de session.

## 1. Transfert
Décompresser EQUIZ_DEPLOY_READY.zip dans un dossier indépendant sur la VM, par exemple ~/equiz. Copier les secrets uniquement via un canal SSH privé depuis votre installation locale; ne jamais les mettre dans Git ni dans le ZIP. Le fichier `backend/.env` d'origine doit être repris (DB, Supabase, Groq, Django); conserver le rôle applicatif. `chmod 600 backend/.env`.

## 2. Configuration
Depuis la racine :
```
cp .env.deploy.example .env.deploy
chmod 600 .env.deploy
openssl rand -hex 32
nano .env.deploy
```
Indiquer le nom DNS, l'URL Supabase et la clé PUBLIABLE du frontend (jamais la clé secrète), une image FreeLLMAPI officielle épinglée (tag/digest compatible à vérifier), et la clé de chiffrement générée. Garder cette dernière avec le volume SQLite; ne pas la changer au redémarrage. Les variables NEXT_PUBLIC sont figées au build; si changement, reconstruire frontend.

Le fichier backend/.env est lu par Compose au démarrage, pas copié dans l'image. Vérifier que les valeurs avec caractères spéciaux sont correctement citées selon le format dotenv Compose. Ne jamais afficher `docker compose config` sans --quiet car il peut dévoiler des secrets.

## 3. Passerelle privée
```
docker compose --env-file .env.deploy -f compose.deploy.yaml up -d freellmapi
```
Sur Windows, dans un terminal SSH séparé, établir `ssh -N -L 31416:127.0.0.1:31415 ubuntu@IP_VM` (remplacer utilisateur/IP). Ouvrir http://127.0.0.1:31416 et configurer le compte de la passerelle et uniquement les clés fournisseurs autorisées. Ne pas copier la clé unifiée Desktop en supposant qu'elle fonctionne : récupérer celle de la nouvelle instance et l'inscrire dans backend/.env avec EQUIZ_FREELLMAPI_KEY. Conserver les flags existants seulement si l'autorisation de traitement est établie. Aucun besoin de modifier le moteur. Avant de lancer le worker distant, arrêter le worker local de la même base; éviter deux serveurs étudiants simultanés sur la même base pendant la bascule.

## 4. Construire puis démarrer
```
docker compose --env-file .env.deploy -f compose.deploy.yaml config --quiet
docker compose --env-file .env.deploy -f compose.deploy.yaml build backend frontend
```
Le fichier requirements-deploy ajoute httpx, SymPy, Pint (importés par le code) et Gunicorn, avec plages de versions à confirmer sur Linux. Les dépendances historiques restent épinglées. Si un paquet échoue sur ARM, ne pas changer le moteur: identifier le paquet, vérifier une roue ARM ou choisir une VM x86 compatible. Next utilise Google Fonts au build. Aucun build réalisé ici.

Lorsque le périmètre d'utilisation est autorisé et le DNS configuré :
```
docker compose --env-file .env.deploy -f compose.deploy.yaml up -d --no-build
bash deploy/check-local.sh
```
Le script vérifie santé HTTP, configuration du moteur, connexion DB et catalogue des modèles sans générer de quiz. Vérifier aussi `https://VOTRE_DOMAINE/api/health/`, puis connexion et un quiz de démonstration. Vérifier les URL de redirection Auth dans Supabase si nécessaire, sans changer RLS ni mécanismes d'authentification. Un processus Gunicorn avec 8 threads maintient le sémaphore de génération du moteur dans le même processus. Le timeout Gunicorn 600 s n'est pas une deadline de génération; le navigateur/routeur peut avoir ses propres limites.

## 5. Maintenance
`docker compose --env-file .env.deploy -f compose.deploy.yaml ps` ; `docker compose --env-file .env.deploy -f compose.deploy.yaml logs --tail=80 backend worker frontend` (ne pas partager de secrets). Pour arrêter : `docker compose --env-file .env.deploy -f compose.deploy.yaml down` (sans -v). Les volumes de FreeLLMAPI et Caddy restent. Ne jamais supprimer le volume du routeur ou perdre sa clé. Supabase est externe et n'est ni copié ni effacé. Le mode local Windows reste disponible indépendamment.

## Références
https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm
https://learn.microsoft.com/en-us/azure/education-hub/about-azure-for-students
https://github.com/tashfeenahmed/freellmapi/blob/main/docs/en/deployment/01-docker.md
https://github.com/tashfeenahmed/freellmapi
https://docs.docker.com/engine/network/drivers/host/
https://nextjs.org/docs/app/guides/environment-variables
https://caddyserver.com/docs/automatic-https
