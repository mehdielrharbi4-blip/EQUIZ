# E-QUIZ — Livraison définitive

Version de référence : harmonisation finale des espaces, 11 décembre 2026. Le rapport de soutenance est conservé à l’identique. Le domaine public configuré sur Railway est https://equiz-emines.up.railway.app.

## Installation

Extraire EQUIZ_LIVRAISON_DEFINITIVE.zip dans un dossier indépendant nommé EQUIZ_DEFINITIF_<date> sous le profil Windows. Docker Desktop, Python 3.13, Node/npm et Railway CLI authentifié sont nécessaires. Depuis le dossier extrait :

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\INSTALLER.ps1 -Deploy
```

L’installateur vérifie le manifeste, crée une copie indépendante avec le certificat CA Supabase déjà disponible localement, lance les tests moteur, PostgreSQL local isolé, TypeScript, Jest et Next.js build. Le déployeur demande DEPLOYER, conserve le backend de référence si son déploiement exact est toujours SUCCESS, et ne redéploie que le frontend. Il vérifie les ID de déploiement, HTTPS et CORS ; aucun renommage du domaine n’est nécessaire. En cas de divergence, il s’arrête. Ne pas redéployer à l’aveugle. Le mode DEPLOYER.ps1 -Full est réservé à une restauration volontaire après vérification des sources et du backend. Aucune migration automatique ni modification SQL. Si la seule vérification de domaine échoue, exécuter FINALISER_ADRESSE.ps1 après contrôle de Railway ; ne pas réinstaller.

## Soutenance

Ouvrir FreeLLMAPI Desktop, arrêter l’ancien worker local s’il existe (Ctrl+C dans son terminal) et conserver la connexion Internet. Double-cliquer sur LANCER_EQUIZ_SOUTENANCE.cmd dans le dossier installé. Le fichier EQUIZ_SOUTENANCE_FINAL.ps1 vérifie les empreintes de la version testée, Railway, Supabase, le catalogue FreeLLMAPI et le worker ; l’option -TesterIA demande confirmation pour des appels synthétiques aux deux fournisseurs. Il ouvre le site si les contrôles passent. Le PC doit rester allumé pour la génération locale. Le fichier privé FreeLLMAPI et le certificat CA ne sont pas inclus ; conserver ces éléments séparément et ne jamais les envoyer sur Git. Si un worker ancien est détecté, le lanceur s’arrête afin d’éviter les doublons.

## Modifications finales

Les titres des modules, chapitres, statistiques, signalements et interfaces administratives utilisent une hiérarchie de titres commune basée sur la typographie Inter du Quiz. Mes devoirs et Configurer un quiz partagent le même axe, une largeur maximale de 1000 px sur desktop, et le même séparateur. Le profil comporte une icône de déconnexion accessible, à côté du compte ; le panneau des notifications est animé discrètement et se ferme au clic extérieur ou avec Échap. Les statistiques reçoivent une transition courte respectant les préférences de mouvement réduit. Les cartes conservent leurs positions pendant le chargement ; le tableau des derniers PDF distingue analyse documentaire et progression réelle de réserve, sans répéter le libellé du nombre de questions. Les titres Chapitres ne répètent plus l’emoji ni le nom du module. Le tableau de bord étudiant et le lecteur de quiz restent inchangés dans leurs fonctionnalités ; les éléments de la barre supérieure sont partagés.

## Fonctionnalités conservées

Quatre propositions, une bonne réponse, trois difficultés, huit orientations, réservoir persistant, priorité étudiante, traitement des PDF partiels à partir des pages lisibles, devoirs, statistiques, signalements, notifications, enrichissement de réserve, historique, authentification, RLS et données de production. Aucune modification des sources backend ni du moteur. Le rapport décrit la conception et les limites du projet, pas ces retouches graphiques. Les rapports et notes antérieurs se trouvent dans historique/.

## Git

Exécuter SAUVEGARDER_GIT.ps1 depuis le dossier installé avec l’archive ZIP originale dans Téléchargements. Le script vérifie les empreintes de l’archive propre, clone le dépôt existant dans un dossier indépendant, crée une branche equiz-final-<date>, ajoute la livraison dans un sous-dossier distinct, commit puis propose de pousser cette branche. Aucun force-push et aucun écrasement de l’historique. Un dépôt privé est recommandé. Git sauvegarde le code et les documents, pas les données Supabase, les PDF déposés, la configuration Railway ou les clés. Sauvegarder ces éléments séparément de manière sécurisée.

## Validation

41 tests unitaires moteur réussis. Transpilation syntaxique de 105 fichiers TS/TSX réussie. Maquettes CSS isolées sous Chromium : cinq sections contrôlées en 1638 px clair, 1440 px sombre et 390 px clair. Alignement des deux sous-pages Quiz, largeur et taille des titres communs, absence de débordement horizontal dans les maquettes. Ces contrôles ne constituent pas un test complet de l’application réelle. Les tests PostgreSQL, Jest, typecheck, compilation Next.js et validation visuelle après déploiement restent à effectuer par l’installateur sur Windows. Les dépendances ne sont pas changées. Aucun secret ni sauvegarde de production inclus dans l’archive.
