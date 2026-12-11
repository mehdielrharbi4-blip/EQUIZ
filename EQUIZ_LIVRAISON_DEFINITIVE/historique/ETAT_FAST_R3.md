# E-QUIZ FAST R3 — copie intégrée, candidate non qualifiée

11 décembre 2026. Les sources assainies de la version stable (275 entrées ZIP) ont été combinées avec les 45 fichiers du manifeste R2 après vérification des empreintes SHA-256 d'origine et de remplacement. Aucun accès en écriture à la production, aucun appel fournisseur réel ni déploiement.

## Évolutions R3
- Historique individuel complet de toutes les tentatives du module, y compris annulées (une question affichée est considérée vue). À l'émission, sous verrou existant, aucun doublon exact normalisé avec une tentative antérieure n'est accepté (ancien seuil : 2).
- Indicateur de réserve par document dans les deux vues professeur (liste du chapitre et documents récents). Le serveur renvoie uniquement le compteur et les états synthétiques, sans contenu, et uniquement sur les routes professeur autorisées. L'interface élève ne l'affiche pas. Réutilisation du rafraîchissement périodique existant.
- La délivrance backend ne dépend plus de la présence de la clé fournisseur : seuls les deux flags FAST restent nécessaires. Le worker garde la clé unifiée. Le backend doit naturellement avoir accès à la banque et aux sources courantes.
- Les passages avec caractères de contrôle ou caractère de remplacement sont exclus du choix des candidats FAST, sans réécriture ni correction arbitraire des formules. Le contrôle ne détecte pas toutes les erreurs d'extraction.
- Analyse hors ligne du benchmark autorisé : 1 document, 622 entrées, 424 passages distincts après normalisation, 106 contextes de pages, 0 passage absent du contexte de page, 135 entrées signalées par le filtre de notation. Aucune conclusion scientifique ni comparaison avec le PDF original absent.
- Script TEST_FAST_LOCAL.ps1 et fast_local_trial.py : essai local borné, deux questions acceptées au maximum par invocation, cumul privé des questions acceptées, délai quota conservé, rapport partageable de compteurs uniquement. Confirmation locale des routes gratuites requise avant toute inférence. Le flag d'environnement ne suffit pas à lui seul à garantir l'absence de coûts.

## Vérifications et limites
- 26 tests unitaires ciblés exécutés (20 moteur/transport/sonde/essai local + 6 politique de renouvellement), tous réussis. Réseau simulé, pas de génération réelle.
- Vérification de syntaxe Python et TypeScript (pas de compilation Next.js complète).
- Tests ajoutés mais non exécutés pour l'historique complet, les endpoints professeur/élève et les deux vues React : Django et PostgreSQL absents ; restauration pip des versions verrouillées impossible ; cache npm incomplet.
- Archive = sources intégrées, pas un déploiement prêt à fonctionner. Le rapport d'extraction indique 9 fichiers manquants, notamment Dockerfile.deploy des deux services, Caddyfile, exemple d'environnement et certificat Supabase. Ne pas inventer ces fichiers ni réutiliser la configuration de production. Les Dockerfile ordinaires sont présents. Les références au cloud stable dans les anciens documents sont historiques et ne constituent pas des instructions de déploiement FAST.
- Aucune donnée du benchmark ni secret dans ce paquet. Ne pas publier questions.private.json ni les fichiers d'environnement. L'essai local ne crée ni base ni tentative réelle Django. La banque de test locale ne doit pas être importée dans une base de production. La validation humaine des 50 QCM, les parcours multiutilisateurs PostgreSQL, la concurrence, l'annulation, la panne/reprise PC et la liaison Tailscale restent à qualifier.
- Les précédents rapports R2 ne valent pas preuve des tests R3. Les performances 60–90 s ne sont pas garanties.

## Lancer le premier lot réel
Sur Windows, extraire cette archive dans un nouveau dossier. Exécuter TEST_FAST_LOCAL.ps1 avec les trois chemins requis. Le script n'installe que les dépendances minimales d'un venv local, lance la validation de structure et la sonde catalogue, puis demande confirmation locale des routes gratuites. Il ne touche jamais Railway ni la source stable.

Ne partager que rapport_partageable.json ou son contenu technique. Le fichier questions.private.json conserve les résultats, sources et traces nécessaires à une revue scientifique privée. Si le lot est interrompu brutalement, vérifier qu'aucun processus n'est actif avant de retirer un éventuel trial.lock résiduel. Une réponse de quota est enregistrée et aucun nouvel appel ne sera effectué avant le délai autorisé.
