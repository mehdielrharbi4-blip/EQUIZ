# Rapport final E-QUIZ

## Base de travail

L’archive de référence est `EQUIZ_RETOUCHE_SIGNALEMENTS.zip`. La livraison conserve son architecture Django REST, Next.js, PostgreSQL et Supabase, ainsi que les migrations historiques, les rôles, les supports PDF, les notifications, les signalements et l’historique des anciennes activités.

## Évolutions livrées

| Parcours | Résultat |
|---|---|
| Modules | Affectation à la promotion entière ou à des étudiants sélectionnés. Ajout et retrait des collaborateurs par le responsable. Recherche paginée et autorisations côté Django. |
| Banques | Une banque par chapitre. Import JSON atomique avec déclaration pédagogique. Ajout manuel, édition et retrait des questions. Modèle et convertisseur disponibles dans l’interface. |
| Activités | Constitution des devoirs et quiz depuis plusieurs banques. Filtres, stock contrôlé et sélection de destinataires. Les étudiants lancent leurs entraînements depuis les chapitres autorisés. |
| Correction | Les propositions et leurs explications restent associées. L’ordre est figé avant l’affichage d’une activité et la copie conserve les questions présentées. Le résultat des devoirs est accessible après l’échéance. |
| Supports | Dépôt, consultation et téléchargement des PDF. La validation vérifie le fichier, sa taille et son nombre de pages. |
| Interface | Logo blanc transparent issu de l’archive EMINES Quiz Groupe, avec le même bloc de marque que le visuel fourni. Profil et déconnexion regroupés dans la barre latérale. Espacement des chapitres sans séparateurs répétitifs. |

La livraison retire les routes de génération, de remplissage automatique et d’analyse, ainsi que les exécutables et dépendances du worker IA. Les migrations historiques et les données qu’elles ont créées sont conservées. Les questions issues de cette ancienne réserve ne sont pas transférées automatiquement.

## Vérifications locales

- Les 236 tests Django de l’archive ont réussi sur SQLite isolé, avec migrations appliquées. Ils couvrent entre autres l’authentification, les affectations, la révocation d’un collaborateur, la validation des PDF, l’import atomique, le stock, la remise unique et la correction.
- Les 245 tests frontend livrés ont réussi sur 27 suites. Ils couvrent la navigation des rôles, les documents, les devoirs, l’entraînement et le convertisseur.
- Next.js a compilé avec des valeurs Supabase factices. La construction a généré 13 pages. Les polices embarquées évitent une requête externe pendant la construction.
- Les cellules Python du notebook sont validées syntaxiquement. Le modèle distribué dans l’interface est identique à l’exemple séparé et passe l’import testé.

## Périmètre et limites

- Les nouveaux imports couvrent le QCM à réponse unique à quatre choix. Le convertisseur couvre Moodle XML et le HTML structuré décrit dans la documentation.
- Les anciens brouillons restent consultables. Recréer un brouillon depuis une banque actuelle pour le publier. Les corrections, supports et devoirs déjà publiés restent conservés.
- L’environnement disponible ne permettait pas d’exécuter PostgreSQL avec pgvector ni de se connecter à une préproduction Supabase. Les verrous PostgreSQL, les politiques RLS, la connexion Supabase et le déploiement Railway restent à valider dans cet environnement dédié.
- Les nouveaux écrans de banques, d’affectation et de configuration des entraînements sont en français. Les écrans historiques conservent leurs réglages de langue existants.
- Aucune migration ni opération de déploiement n’a été exécutée en production.

Les procédures de sauvegarde, de validation en préproduction et de déploiement contrôlé figurent dans le notebook et les documents livrés.
