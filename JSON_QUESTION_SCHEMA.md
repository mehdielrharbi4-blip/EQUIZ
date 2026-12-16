# Format JSON E-QUIZ v1

Un import vise **un chapitre**, une difficulté et une orientation. Dans l’interface professeur, choisir le module et le chapitre, saisir le nombre attendu, la difficulté, l’orientation et la description pédagogique, puis joindre le fichier.

| Champ | Règle |
|---|---|
| `version` | Entier `1`. |
| `questions` | Tableau de 1 à 500 questions. Le fichier ne dépasse pas 4 Mio. |
| `id` | De 1 à 64 caractères. Première position alphanumérique. Les autres positions acceptent aussi `_`, `.` et `-`. Unicité insensible à la casse dans un chapitre. |
| `stem` | Énoncé de 1 à 4 000 caractères. L’énoncé actif doit être distinct dans le chapitre. |
| `choices` | Quatre propositions textuelles distinctes et non vides dans l’ordre A, B, C, D. Jusqu’à 2 000 caractères par choix. |
| `correct` | Une seule lettre de A à D dans un tableau, par exemple `["B"]`. |
| `explanations` | Quatre textes non vides associés aux propositions et réordonnés avec elles. Jusqu’à 4 000 caractères par choix. Utiliser `"-"` lorsqu’aucune explication n’est fournie. |

Le type pris en charge pour les nouveaux imports est le QCM à réponse unique. Les orientations acceptées sont `knowledge`, `calculation`, `analysis`, `application`, `code`, `grammar`, `vocabulary` et `reading_comprehension`. Elles doivent être activées sur le module. Les difficultés sont `easy`, `medium` et `hard`.

Utiliser [exemple_banque_questions.json](exemple_banque_questions.json), également téléchargeable dans l’interface. Choisir par exemple difficulté intermédiaire et orientation connaissances. Les clés inconnues, les clés répétées, les identifiants en double et les réponses invalides font échouer le lot entier. Le serveur indique la position d’une question invalide, les deux nombres en cas d’écart ou les identifiants existants en cas de collision. Le retrait archive la question et conserve son identifiant.

## Conversion locale dans le navigateur

L’import direct accepte les fichiers `.json`. Le convertisseur intégré fournit un JSON pour les exports **Moodle XML** ayant quatre choix et une seule réponse à 100 %, ainsi que pour le **HTML structuré E-QUIZ**.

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

Le HTML libre, les feuilles Excel et les autres dialectes XML demandent une mise au format du modèle. Une conversion produit un fichier à vérifier avant import. Pour Moodle, les identifiants produits reprennent la position dans le fichier et peuvent être renommés dans le JSON avant un deuxième import dans le même chapitre.
