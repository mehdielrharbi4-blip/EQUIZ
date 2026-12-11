# E-QUIZ SIMPLE FINAL — livraison source du 11 décembre 2026

Base exacte : EQUIZ_SOURCE_20261211_020320.zip.

## Nouveau parcours actif
- Professeur : création de module en une seule étape ; aucune orientation à choisir ni à modifier.
- Étudiant : module, chapitres/PDF prêts, génération de 10 QCM à trois propositions ; aucune orientation, aucune répartition imposée. Langue de l'interface conservée comme langue du quiz.
- Django : retrait des orientations des réponses de catalogue, modules, options, validation, nouvelles tentatives et corrections ; ancienne entrée `orientations` ignorée pour les brouillons/clients anciens. Endpoint de modification des orientations retiré.
- Supabase : aucune migration, aucune suppression de données. Les anciens champs et tables restent pour la compatibilité historique et les outils expérimentaux non utilisés par le parcours normal.
- Groq : analyse des cours conservée telle quelle, sans réanalyse ; les connaissances existantes restent exploitables.
- FreeLLMAPI : moteur combiné existant conservé, routage `auto`, lots de deux, réparation ciblée et conservation des QCM valides. Toutes les connaissances citées sont désormais admissibles ; préférence pour notions et passages diversifiés, historique pris en compte. Pas d'échec arbitraire si les passages distincts sont moins de dix : plusieurs questions différentes peuvent être tirées d'un passage.
- Correction 413 : fractionnement des lots, requête allégée, puis choix d'une source entière plus courte ; pas de découpe aveugle de formule. Si aucune source plus courte ne permet l'appel, erreur explicite.
- Notations : prompts autonomes, symboles, hypothèses, unités, échappement JSON/LaTeX ; comparaison de formes numériques LaTeX simples sans altérer les réponses affichées ; rendu KaTeX commun prenant en charge les délimiteurs et le code.
- Contrôles : trois choix distincts, ancrage à un extrait authentique, contrôle des équivalences démontrables et des calculs/exécutions proposés ; aucune seconde IA obligatoire. Les vérifications ne prouvent pas la validité sémantique de toute question.

## Installation sur l'installation existante
1. Fermer Django et Next.js et attendre la fin des générations en cours. Ne pas remplacer les fichiers pendant une génération. L'application FreeLLMAPI peut rester ouverte.
2. Extraire EQUIZ_SIMPLE_FINAL_INSTALL.zip dans un dossier indépendant.
3. Depuis PowerShell, exécuter `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\INSTALLER.ps1` depuis ce dossier. Le script vérifie les fichiers du paquet et leur correspondance avec la source fournie, sauvegarde les originaux dans un dossier voisin et ne copie que les fichiers modifiés. En cas de différence locale, le script refuse de modifier les fichiers pour éviter d'écraser un travail ultérieur.
4. Redémarrer les serveurs avec la procédure déjà utilisée. Aucune migration, aucune réinstallation des dépendances, aucun changement de .env requis.
5. Retour arrière : arrêter les serveurs puis recopier le contenu du dossier EQUIZ_BACKUP_SIMPLE_... sur la racine EQUIZ. Les données et les secrets ne sont pas modifiés par l'installateur.

## Limites
Aucun test unitaire, build, démarrage de serveur ou appel API n'a été exécuté à la demande de l'utilisateur. Les anciens tests liés aux orientations et au catalogue doivent être adaptés si la suite est réutilisée. Il est impossible de garantir l'absence de régression ou une durée de génération sans validation réelle. Le moteur reste synchrone et peut attendre les quotas ; le délai réseau par tentative est ajusté de 35 à 55 s, pas une promesse de performance. Pas de persistance des QCM partiels au-delà du processus ; aucun service supplémentaire introduit. Les quotas et l'éligibilité gratuite effectifs dépendent de FreeLLMAPI. Les anciennes expérimentations de génération et le prototype historique sont conservés pour ne pas supprimer le travail existant ; ils ne sont pas le parcours actif.

## Fichiers modifiés
- `backend/academics/attempt_service.py`
- `backend/academics/module_views.py`
- `backend/academics/quiz_views.py`
- `backend/academics/urls.py`
- `backend/academics/v42_contract.py`
- `backend/academics/v42_gateway.py`
- `backend/equiz_logic_api/combined_engine.py`
- `backend/equiz_logic_api/direct_engine.py`
- `backend/equiz_logic_api/engine/scientific.py`
- `backend/equiz_logic_api/hybrid_quality.py`
- `backend/equiz_logic_api/simple.py`
- `frontend/src/lib/context/ModuleWorkspace.tsx`
- `frontend/src/lib/context/QuizAttempts.tsx`
- `frontend/src/lib/context/QuizWorkspace.tsx`
- `frontend/src/lib/context/ScientificText.tsx`
- `frontend/src/lib/context/quiz-generation.ts`
- `frontend/src/lib/context/quiz-launch.ts`
