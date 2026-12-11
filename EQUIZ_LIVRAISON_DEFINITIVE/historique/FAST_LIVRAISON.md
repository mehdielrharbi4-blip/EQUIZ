# E-QUIZ FAST — réserve privée et français strict

**Historique R2 : voir ETAT_FAST_R3.md pour les changements R3 et les vérifications actuelles.**

## État de livraison

Version candidate R2. Lire aussi FAST_REPRISE_11DEC.md à la racine du paquet pour les modifications et résultats de cette reprise. Les vérifications ci-dessous concernent principalement la livraison précédente, pas une qualification de R2. La version stable située dans C:\Users\USER\EQUIZ_RAILWAY_20261211_044047 et les services de production n'ont pas été modifiés. Aucun déploiement FAST effectué.

La validation fournisseur de bout en bout reste ouverte : SSH Railway expire depuis cette session et la clé du gateway cloud est refusée par l'instance desktop. Le desktop affiche 458,4 millions de tokens restants sur 590 millions ; cela ne démontre pas que le gateway Railway dispose des mêmes fournisseurs et clés. Aucun secret n'est fourni dans ce paquet.

## Fonctionnement

Le serveur sélectionne dix questions déjà validées, puis mélange les propositions et la bonne réponse ensemble. Les questions récentes de l'étudiant sont exclues. Les documents, notions et passages peu exploités sont privilégiés. Une modification d'empreinte ou une archive rend les anciens éléments inéligibles. La vérification d'accès et la revalidation des sources restent effectuées lors de l'émission de la tentative.

Le worker existant `analyser_cours --watch` prépare la réserve lorsqu'il n'a plus d'extraction ou d'analyse à traiter. Il travaille par petits lots de deux candidats. La réserve initiale vise soixante questions par document. R2 augmente la cible lorsque moins de dix questions inédites restent pour un historique donné ; les demandes sont mutualisées par maximum. Les questions actives ne sont plus supprimées pour l'ensemble des élèves et aucun plafond de 200 n'est appliqué. L'historique exhaustif et la concurrence restent à vérifier avec les sources complètes. Un échec fournisseur ne vide jamais la réserve.

Le contenu de la banque reste privé. R2 ajoute un helper de synthèse professeur autorisé, non encore intégré à l'interface ; aucune donnée de réserve ne doit être visible côté élève. Le délai de quota est enregistré en base et partagé entre les documents, y compris après redémarrage du worker. Les baux empêchent deux traitements simultanés de la même demande. Aucun service cloud supplémentaire n'est requis par ce code.

Tous les appels de génération et de revue passent par FreeLLMAPI. Un modèle auteur produit le candidat ; un modèle distinct résout indépendamment les trois options sans voir l'explication de l'auteur. Une seconde passe contrôle ensuite l'explication. L'identité réelle des routes doit être fournie par le gateway et distincte. Une revue manquante, ambiguë, négative ou de même modèle entraîne le rejet. Cette procédure n'est pas une preuve mathématique universelle : une revue scientifique réelle des générations reste obligatoire avant qualification.

Les citations utilisent l'identifiant du passage. Le serveur associe le texte original sans le reconstruire. Les contrôles de notation existants ne sont pas affaiblis et ne réparent jamais arbitrairement une formule corrompue.

Les nouvelles demandes non françaises sont refusées côté API et navigateur, y compris les anciens brouillons/récupérations en anglais/arabe. Les préférences du navigateur ne peuvent plus activer une autre langue. Les données historiques et l'authentification ne sont pas migrées. Les tables de traduction historiques sont conservées pour compatibilité du code, mais le rendu actif reste français et gauche-à-droite.

## Installation indépendante

1. Extraire le ZIP de correctifs dans un dossier vide.
2. Lancer INSTALL_FAST.ps1 avec le chemin de la source stable et une destination NOUVELLE. Le script vérifie les empreintes, lit la source stable, puis travaille uniquement dans la destination.
3. Installer les dépendances avec les fichiers requirements-deploy.txt et package-lock.json existants.
4. Configurer un environnement FAST et une base PostgreSQL indépendants. Ne pas utiliser la base Supabase de production pour cette étape.
5. Consulter deploy/FAST_ENV.example et FAST_REPRISE_11DEC.md. L’adresse locale ne fonctionne pas depuis le cloud. Le transport cloud proposé requiert un nom Tailscale exact et le proxy privé du worker, non configurés à ce stade. Le contrôle configured() historique demande encore une clé côté backend et doit être vérifié avant déploiement. Les clés fournisseurs restent gérées par FreeLLMAPI.
6. Sur cette base indépendante seulement, lancer les migrations Django. Les deux nouvelles migrations créent trois tables privées et leurs protections PostgreSQL ; elles ne modifient pas les tentatives/statistiques existantes.
7. Démarrer le backend et le worker existant avec la procédure habituelle. Les sources doivent être analysées et la réserve préchauffée avant la mesure de latence. `python manage.py fast_status` fournit un diagnostic opérateur sans support ni secret.

Le premier quiz peut attendre la préparation en arrière-plan jusqu'à 90 secondes, avec annulation possible. Si dix questions inédites et valides ne sont pas disponibles, aucune tentative partielle n'est émise.

## Vérifications effectuées

- Compilation de production Next.js : réussie avec la configuration publique du frontend existant, sans écriture Railway.
- Suite complète frontend : 21 suites, 232 tests réussis. Les anciennes attentes multilingues et orientations ont été mises à jour ; les anciens tests synchrones du quiz ont été remplacés par des tests du protocole asynchrone actuel, avec copie de référence conservée.
- PostgreSQL local indépendant (pgvector/pg17, port local 55439) : 49 tests réussis, dont 14 sur la réserve ; migrations réelles, confidentialité, archivage pendant génération, quota durable et conservation des questions lors d'un échec.
- Sept tests ciblés du pipeline FreeLLMAPI : revue sans l'explication de l'auteur, refus de plusieurs bonnes réponses, explication erronée, route non indépendante, français strict, résolution des références et conservation du traitement des requêtes trop volumineuses. L'ordre des options présenté au réviseur est aléatoire et aucune position de réponse officielle ne lui est transmise.
- Contrôle Django et cohérence des migrations : réussis.
- Rendu local de la connexion : vérifié. Des aperçus issus des composants réels, clairement marqués comme fictifs, ont été inspectés pour le quiz et l'espace professeur en thèmes clair/sombre ; les mesures DOM à 390 et 1280 px ne montrent pas de débordement horizontal. Cela ne remplace pas la vérification complète des parcours avec une session locale authentifiée.
- Cinq quiz consécutifs avec renouvellement : test de politique avec données synthétiques réussi, pas un benchmark de qualité fournisseur.

## Conditions avant déploiement

Accès effectif au bon gateway FreeLLMAPI, catalogue/modèles disponibles vérifiés, cinq quiz réels consécutifs de dix QCM sur supports autorisés, revue scientifique de chaque réponse et de l'unicité, distracteurs/explications, mesures séparées à froid et à chaud, et vérification visuelle authentifiée ordinateur/téléphone. Les anciennes mesures Groq ne qualifient pas cette banque FreeLLMAPI. Le montant de crédit Railway restant n'a pas été vérifié dans cette livraison.

Le rollback consiste à arrêter la copie FAST et conserver la source stable ; le paquet n'installe rien sur cette dernière. Ne pas déployer cette candidate comme version scientifiquement validée tant que les conditions ci-dessus ne sont pas remplies.
