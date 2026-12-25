# Format JSON E-QUIZ v1

Ce format sert à créer un devoir à partir d’un fichier : choisir la source « Fichier JSON », les chapitres et la difficulté, puis joindre le fichier.

| Champ | Règle |
|---|---|
| `version` | Entier `1`. |
| `questions` | Tableau de 1 à 30 questions. |
| `stem` | Énoncé de 1 à 4 000 caractères. |
| `choices` | Quatre propositions distinctes et non vides, dans l’ordre A, B, C, D. |
| `correct` | Une seule lettre de A à D, par exemple `["B"]`. |
| `explanations` | Facultatif. Un texte par proposition. |

Exemple : [exemple_questions.json](exemple_questions.json). Schéma : [questions.schema.json](questions.schema.json).

## Conversion locale dans le navigateur

La saisie accepte les fichiers `.json`. Le convertisseur intégré fournit un JSON pour les exports **Moodle XML** ayant quatre choix et une seule réponse à 100 %, ainsi que pour le **HTML structuré E-QUIZ**.

```html
<article data-question-id="addition-01">
  <p data-stem>Combien vaut 7 + 8 ?</p>
  <ul>
    <li data-choice>13</li>
    <li data-choice data-correct data-explanation="7 + 8 = 15.">15</li>
    <li data-choice>16</li>
    <li data-choice>17</li>
  </ul>
</article>
```

Le HTML libre, les feuilles Excel et les autres dialectes XML demandent une mise au format du modèle. Une conversion produit un fichier à vérifier avant utilisation. Pour Moodle, les identifiants produits reprennent la position dans le fichier et peuvent être renommés dans le JSON avant réutilisation.
