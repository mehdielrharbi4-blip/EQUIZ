export const QUESTION_BANK_TEMPLATE = {
  version: 1,
  questions: [
    {
      id: "q1",
      stem: "Énoncé de la question ici ?",
      choices: [
        "Première proposition",
        "Deuxième proposition",
        "Troisième proposition",
        "Quatrième proposition",
      ],
      correct: ["A"],
      explanations: [
        "Explication pour le choix A (bonne réponse).",
        "Explication pour le choix B.",
        "Explication pour le choix C.",
        "Explication pour le choix D.",
      ],
    },
  ],
}

export const AI_JSON_PROMPT = `Transforme les questions suivantes (ou ce cours) en un fichier JSON STRICTEMENT valide pour EQUIZ.

RÈGLES OBLIGATOIRES :
1. L'objet racine contient UNIQUEMENT deux clés : "version" (l'entier 1) et "questions" (tableau de 1 à 500 objets).
2. Chaque question contient UNIQUEMENT ces 5 clés : "id", "stem", "choices", "correct", "explanations".
3. "id" : chaîne de caractères unique (ex: "ch1-1", "ch1-2"), lettres/chiffres/_/-/. uniquement.
4. "stem" : énoncé de la question (non vide, 4000 caractères max, sans doublon).
5. "choices" : tableau de EXACTEMENT 4 textes différents et non vides.
6. "correct" : tableau contenant UNE seule lettre entre "A", "B", "C" ou "D" (ex: ["A"]).
7. "explanations" : tableau de EXACTEMENT 4 textes non vides (une explication pédagogique pour chacun des 4 choix).
8. Réponds UNIQUEMENT avec le JSON brut, sans texte avant ni après, sans balise markdown.`

export function downloadJsonTemplate() {
  const content = JSON.stringify(QUESTION_BANK_TEMPLATE, null, 2)
  const blob = new Blob([content], { type: "application/json;charset=utf-8" })
  const url = URL.createObjectURL(blob)
  const a = document.createElement("a")
  a.href = url
  a.download = "modele_banque_questions_equiz.json"
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
}
