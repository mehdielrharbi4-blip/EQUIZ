# FAST — reprise candidate R2, 11 décembre 2026

**Non qualifiée, non déployée.** Correctifs à appliquer uniquement à une nouvelle copie de la source stable exacte via `INSTALL_FAST.ps1`. Ne pas appliquer sur la production ni sur une base partagée. Aucun accès au PC Windows, à la clé locale ou au support de cours dans cette session.

## Vérifications de cette reprise

- Archive d'origine : 37 entrées du manifeste SHA-256 vérifiées, toutes conformes. Le ZIP est un patch, pas l'application entière.
- Lecture Railway : projet EQUIZ, production stable ; frontend, backend, worker et freellmapi en ligne, une réplique chacun, aucun changement en attente. Aucun service modifié ou créé. Solde réel non exposé par les outils utilisés : contrôler le tableau de bord avant toute dépense.
- 15 nouveaux tests isolés réussis : 5 configuration transport (dont HTTPX 0.28.1), 4 sonde sur doubles HTTP, 6 politique de réapprovisionnement. Ils ne constituent ni une connexion Tailscale, ni un appel fournisseur, ni une validation scientifique.
- Tentative de relancer `test_bank_cli` bloquée : `adaptive.py` absent du ZIP. Django n'est pas installé dans cet environnement et les modules stables `accounts`, `course_knowledge`, `v42_contract`, etc. sont absents. Aucune suite Django/PostgreSQL ou Next.js complète relancée.

## Correctifs R2

- `fast_transport.py` : configuration explicite, refus de l'adresse Railway historique et de toute URL publique arbitraire. URL locale exacte HTTP/31415/v1 ou URL HTTPS du PC Tailscale épinglée par nom exact. Le proxy HTTP userspace est fixé à localhost:1055, TLS vérifié, pas de redirection ni de proxy d'environnement implicite. Le nom exact et l'accès effectif restent à vérifier.
- `fast_probe.py` : catalogue puis deux appels réels facultatifs sur une question technique synthétique. Ne lit aucun support de cours ; ne logue aucune réponse, clé, en-tête brut, URL privée ni erreur fournisseur. S'arrête au premier HTTP non réussi, notamment 429. Ceci teste le transport et la présence/distinction des routes, pas leur exactitude scientifique. Activer l'inférence uniquement après vérification des routes gratuites autorisées dans FreeLLMAPI.
- `fast_bank.py`, `fast_refill_policy.py`, `fast_selection.py` : demande stockée comme cible minimale, et non compteur d'appels. Réapprovisionnement si moins de 10 inédites avant ou après sélection. La cible est fusionnée sous verrou par maximum ; préchauffage de 60 par document conservé. Suppression du plafond historique de 200 et de la rotation destructive pour les supports actifs. Le stockage peut croître : mesurer son coût et prévoir une politique d'archivage distincte après validation. L'historique complet de chaque élève doit être vérifié au niveau de la vue d'émission, absente du patch, ainsi que la concurrence des émissions du même élève. Pas de garantie d'unicité sémantique universelle (dédoublonnage canonique et contrôle de similarité sur l'historique candidat disponible).
- La revue efface les métadonnées de validation d'un slot avant un nouvel essai ; le pipeline FAST seul refuse désormais le relâchement des répétitions de son historique candidat. Les contrôles scientifiques précédents sont conservés. Les délais positifs finis de quota au-delà de 24 h ne sont plus ignorés. Les lots restent bornés en temps, les demandes durables.
- `fast_teacher_status.py` : helper backend de synthèse réservé aux professeurs actifs, uniquement leurs documents actifs. Compte et état, reprise prévue, aucun texte de la banque. **Pas encore relié à la route ni à l'interface** : les fichiers complets `document_views.py`, `course_status.py`, les routes et composants de gestion de documents sont nécessaires. Le statut est global au document, pas une promesse de dix inédites pour chaque élève.
- Deux tests d'intégration supplémentaires sont écrits dans `test_fast_bank.py` (deux historiques simulés et synthèse professeur). Ils n'ont pas été exécutés, et ne remplacent pas les parcours réels avec deux comptes.

## Sonde locale sans modification de la version stable

Extraire ce ZIP n'importe où dans un nouveau dossier. Depuis sa racine (avec Python et HTTPX 0.28 disponibles) :

```powershell
python .\changes\backend\equiz_logic_api\fast_probe.py --local --env-file "$env:USERPROFILE\OneDrive\Documents\ChatGPT\Projet info\EQUIZ_FAST\.env.freellmapi.private"
```

Après vérification dans FreeLLMAPI que les modèles sont routés exclusivement vers les fournisseurs gratuits autorisés, ajouter `--inference` à la même commande. Le script ne transmet jamais le fichier dotenv ; seule la clé unifiée est utilisée pour authentifier la requête vers l'URL locale. Il attend un fichier dotenv simple `NOM=valeur` ; si format différent, adapter localement sans afficher le secret. La sortie JSON peut être communiquée après contrôle, pas le fichier dotenv. Si HTTPX manque, utiliser un environnement Python indépendant de la version stable.

## Proposition de liaison privée : Tailscale Serve (à valider, non installée)

Documentation officielle consultée :
- https://tailscale.com/docs/account/manage-plans/free-plans-discounts
- https://tailscale.com/docs/features/tailscale-serve
- https://tailscale.com/docs/concepts/userspace-networking
- https://tailscale.com/docs/features/access-control/grants
- https://docs.railway.com/pricing/free-trial

Plan Personal pour usage académique non commercial : gratuit, jusqu'à six utilisateurs selon la documentation consultée. Railway Limited Trial restreint les connexions sortantes ; ne pas supposer que les relais/control plane Tailscale sont joignables. Vérifier le budget Railway et la connectivité dans un environnement FAST indépendant, sans contourner les restrictions.

Cible : le PC garde FreeLLMAPI sur 127.0.0.1:31415. Tailscale Serve HTTPS, privé au tailnet (jamais Funnel), transmet vers le loopback. Le worker cloud exécute `tailscaled --tun=userspace-networking --outbound-http-proxy-listen=127.0.0.1:1055` dans son propre conteneur, authentifié comme nœud dédié. Le worker seul accède à `https://<pc>.<tailnet>.ts.net/v1` via le proxy local. Restreindre la politique du tailnet au flux worker vers PC TCP 443 ; utiliser des tags dédiés et retirer toute règle large qui l'autoriserait autrement. Ne pas modifier un tailnet partagé à l'aveugle. Vérifier HTTPS, identité du nœud, clé unifiée, absence d'accès depuis un nœud non autorisé, reconnexion après coupure et redémarrage. Ne jamais ouvrir 31415 sur Internet. Ne pas placer les clés Tailscale ou FreeLLMAPI dans les fichiers de code ou les journaux.

Aucune nouvelle instance FreeLLMAPI cloud. Aucun proxy ou service Railway supplémentaire prévu : le démon Tailscale doit être intégré au worker FAST existant, avec une procédure d'authentification et de reprise testée. Les Dockerfiles et commandes de démarrage exacts sont absents. Les exemples de nom `.ts.net` ne sont pas une adresse réelle. Les coûts de l'exécution du démon/stockage et la connectivité Railway restent des conditions de décision.

## Informations nécessaires à la suite

- Copie assainie de la source stable exacte (`C:\Users\USER\EQUIZ_RAILWAY_20261211_044047`) : backend/frontend, fichiers de dépendances, Dockerfiles/configuration de déploiement, sans secrets, données personnelles, bases, médias non autorisés, `.env*`, caches, dépendances générées ni historique Git. Vérifier les empreintes du manifeste. Ne pas écraser la source stable.
- Support de benchmark autorisé (JSON extrait ou PDF original) uniquement si partage autorisé ; sinon les vrais lots doivent être exécutés localement et seuls des résultats anonymisés partagés. Aucune clé dans le chat. Ne pas réinventer des formules illisibles.
- Le worker existant exige encore une clé Groq pour l'analyse documentaire ; distinguer cette étape du générateur FreeLLMAPI et vérifier cette dépendance avant la soutenance. Le `configured()` historique exige aussi la clé dans le backend : découpler correctement pour réserver les secrets d'inférence au worker.
- Rejouer toutes les suites, vérifier l'historique exhaustif et l'émission concurrente, intégrer l'indicateur professeur, mesurer cinq vrais quiz de dix questions et les contrôles scientifiques individuels. Vérifier quotas, reprise, annulation, aucune réponse exposée, parcours authentifiés, et temps froid/chaud. Pas de déploiement de qualification avant succès.
