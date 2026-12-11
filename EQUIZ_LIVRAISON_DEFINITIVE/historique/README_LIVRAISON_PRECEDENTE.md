# E-QUIZ — Finitions fonctionnelles et visuelles

Archive indépendante issue de EQUIZ_FINAL_UNIQUE_NOTIFICATIONS. Elle conserve la configuration R4.2 (quatre choix, une bonne réponse, trois difficultés, huit orientations, réservoir persistant) et toutes les retouches administratives, notifications, extraction partielle et commandes de réserve validées. Aucune nouvelle migration ni modification de RLS. Les droits de suppression des devoirs et remises existent dans la migration 0013 et sont contrôlés avant déploiement. Le script SQL des promotions est conservé uniquement comme référence ; ne pas le rejouer si déjà exécuté avec succès.

## Installation Windows

Démarrer Docker Desktop et FreeLLMAPI Desktop. Extraire le ZIP dans un nouveau dossier. Exécuter `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\INSTALLER.ps1 -Deploy`. L'installateur vérifie les empreintes des sources, crée un dossier indépendant, exécute les tests moteur et Django sur PostgreSQL local port 55439, TypeScript, Jest et Next.js build. Après réussite, il demande d'arrêter l'ancien worker et de confirmer DEPLOYER. Il réutilise les services Railway et le projet Supabase existants. Lancer ensuite `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\DEMARRER_WORKER.ps1`. Aucune migration automatique.

## Modifications

- Promotions : boîte de dialogue centrée avec bouton D’accord et restauration du focus ; opérations précédentes préservées.
- Devoirs : éditeur professeur, consultation publiée et formulaire étudiant dans une colonne large ; chaque question est une carte verticale avec quatre choix et aperçu scientifique ; la publication est bloquée si des modifications ne sont pas enregistrées.
- Suppression : accessible au professeur propriétaire du module ; confirmation explicite ; supprime le devoir et ses remises dans une transaction. Les statistiques de devoirs sont recalculées depuis les données existantes ; les entraînements, autres devoirs, PDF et réservoir ne sont pas touchés. Cette suppression est irréversible.
- Notation : mêmes lettres de correction, préfixes anciens retirés seulement en cas de permutation complète et unique ; aucun changement d'ordre ni de réponse. Rendu KaTeX des expressions délimitées et de commandes explicites reconnues ; notation inconnue conservée sans invention. Prompt renforcé pour les nouvelles questions, doublons textuels après suppression des préfixes rejetés. Pas de garantie de justesse scientifique ou d'équivalence sémantique, aucune régénération automatique du stock historique.
- Signalements : liste encadrée et état vide avec icône ; pagination masquée quand inutile ; envoi, clôture et notifications inchangés.
- Tableau de bord enseignant : quatre compteurs réels sur tous ses modules visibles, chapitres actifs, documents actifs et devoirs publiés ; cinq derniers documents avec badges et progrès de la réserve. Les boutons ajouter/renouveler dans les modules restent inchangés.
- Login : message email institutionnel ou mot de passe incorrect ; pas de téléphone. Nouvelle icône E/Q, coche et couleurs E-QUIZ.

## Vérifications

41 tests moteur Python réussis, 104 fichiers TypeScript/TSX transpilés sans erreur de syntaxe, 182 fichiers Python analysés par AST, quatre assertions JavaScript autonomes sur préfixes et notation. Les tests PostgreSQL, Jest, le typecheck complet et la compilation Next.js doivent encore être exécutés sur Windows par l'installateur. Aucun déploiement de cette version ni test visuel en navigateur réel réalisé ici. Le rapport PDF joint décrit une version antérieure et reste historique. Les dépendances npm ne sont pas mises à niveau automatiquement. Aucun identifiant privé inclus.


## Micro-finitions — dernière livraison

Navigation Quiz alignée, retour agrandi, chargement dans une carte complète, badges PDF bleus et contraste conservé en thème sombre. Aucun changement du moteur, des données ou des migrations. L'installateur exécute les mêmes tests et deux contrôles UI supplémentaires. Le backend accepte explicitement l'ancienne et la nouvelle origine HTTPS pour la transition. Après déploiement validé, saisir ADRESSE pour renommer le domaine Railway en equiz-emines (si disponible), sinon garder l'ancien. Le déployeur vérifie CORS et HTTPS et écrit SITE_URL.txt. L'ancien lien cesse de fonctionner après renommage ; les sessions navigateur peuvent nécessiter une reconnexion. Le rapport final est inclus sans modification. Le nouveau lanceur vérifie le manifeste, les déploiements et l'adresse enregistrée. LANCER_EQUIZ_SOUTENANCE.cmd doit rester à côté de EQUIZ_SOUTENANCE_FINAL.ps1. Les tests Windows restent à exécuter.


## Livraison définitive — harmonisation des sections

Cette livraison remplace les précédentes. Le rapport de soutenance est strictement inchangé. Les titres reprennent la typographie de l’espace Quiz, les deux sous-pages partagent largeur, alignement, marges et séparateur, les statistiques et signalements reprennent les mêmes repères. La déconnexion devient un bouton pictogramme accessible à côté du profil, et les notifications un bouton rond avec fermeture extérieure / Échap. Le tableau des derniers PDF affiche séparément l’analyse documentaire et le remplissage de la réserve, sans répétition d’état. Aucun changement du backend, du moteur, du réservoir, des règles de scoring, de RLS ou des migrations.

Le domaine Railway est déjà configuré sur https://equiz-emines.up.railway.app. Le déployeur réutilise le backend de référence d279048e-1d01-4037-8780-ecfb1236afe9 s’il est toujours le dernier déploiement SUCCESS. Il déploie uniquement le frontend après réussite des tests. En cas de divergence, il s’arrête. Le mode `DEPLOYER.ps1 -Full` est réservé à une restauration volontaire après contrôle des versions. Le script FINALISER_ADRESSE.ps1 ne renomme plus le domaine : il contrôle les déploiements et HTTPS/CORS. Arrêter l’ancien worker avant de démarrer le lanceur de la nouvelle installation. Les scripts ne stockent pas les clés privées.

L’archive est la référence à conserver : sources, historique, rapport final, installateur, scripts et lanceur. La sauvegarde Git crée une branche dédiée et place un instantané dans un dossier distinct, sans écraser le dépôt ni forcer le push. Le dépôt doit être privé si les sources ou rapports ne sont pas destinés à publication. Supabase, les PDF utilisateurs, les secrets, le certificat local et les données de production ne sont pas inclus ; conserver les sauvegardes de base et les fichiers privés séparément dans un emplacement sécurisé.
