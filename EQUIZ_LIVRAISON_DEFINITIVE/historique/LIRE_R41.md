# R4.1 — Correctif de transport JSON

Le retour utilisateur R4 indique invalid_json, 13,57 s, 0 question. Le code R4 ne distinguait pas une réponse vide, un JSON tronqué, une enveloppe inattendue ou une erreur de syntaxe. La cause exacte reste inconnue.

R4.1 conserve model=auto, un appel par lot, les quatre propositions et le réservoir R4. Le prompt utilise au maximum 18 passages / 8000 caractères de texte source et des références numériques remappées vers les identifiants originaux. Le parseur accepte un objet ou tableau JSON, un bloc Markdown unique et une enveloppe think initiale fermée. Il ne reconstitue pas du JSON invalide. Le rapport contient des métadonnées techniques uniquement, sans texte de réponse, raisonnement, cours ni clé.

17 tests ciblés réussis (8 précédents + 9 nouveaux), HTTP simulé. Aucune inférence réelle exécutée dans cet environnement. Aucune validation pédagogique, migration, compilation frontend ou modification de Railway réalisée ici. Les limites fournisseurs et le budget de sortie 4096 restent inchangés. Si finish_reason=length, envisager un lot plus court, sur la base du diagnostic.

Utiliser TEST_R4_LOCAL.ps1 comme auparavant, depuis le nouveau dossier extrait. Les autres documents historiques de l'archive décrivent R4 ou les versions précédentes.
