export const choiceLetters = ["A", "B", "C", "D"]
export type QuestionInput = { id: string; stem: string; choices: string[]; correct: string[]; explanations: string[] }

export function convertQuestions(name: string, source: string): QuestionInput[] {
  const isXml = name.toLowerCase().endsWith(".xml")
  const isHtml = /\.html?$/i.test(name)
  if (!isXml && !isHtml) throw Error("Le convertisseur accepte les fichiers XML Moodle et HTML E-QUIZ.")
  const plain = (content: string) => {
    const template = document.createElement("template")
    template.innerHTML = content
    template.content.querySelectorAll("script,style").forEach(node => node.remove())
    return template.content.textContent?.trim() ?? ""
  }
  let rows: QuestionInput[]
  if (isXml) {
    if (/<!DOCTYPE|<!ENTITY/i.test(source)) throw Error("Les déclarations DTD et ENTITIES sont interdites.")
    const root = new DOMParser().parseFromString(source, "application/xml")
    if (root.querySelector("parsererror") || root.documentElement.tagName !== "quiz") throw Error("XML Moodle illisible. La racine attendue est quiz.")
    rows = Array.from(root.querySelectorAll("quiz > question")).filter(row => row.getAttribute("type") !== "category").map((row, index) => {
      if (row.getAttribute("type") !== "multichoice" || row.querySelector("single")?.textContent?.trim() === "false") {
        throw Error(`Question ${index + 1} : seuls les QCM Moodle à réponse unique sont convertibles.`)
      }
      const choices = Array.from(row.querySelectorAll(":scope > answer"))
      return {
        id: `moodle-${index + 1}`,
        stem: plain(row.querySelector("questiontext > text")?.textContent ?? ""),
        choices: choices.map(choice => plain(choice.querySelector("text")?.textContent ?? "")),
        correct: choices.flatMap((choice, i) => choice.getAttribute("fraction") === "100" ? [choiceLetters[i]] : []),
        explanations: choices.map(choice => plain(choice.querySelector("feedback > text")?.textContent ?? "") || "-"),
      }
    })
  } else {
    const template = document.createElement("template")
    template.innerHTML = source
    rows = Array.from(template.content.querySelectorAll("[data-question-id]")).map(row => {
      const choices = Array.from(row.querySelectorAll("[data-choice]"))
      return {
        id: row.getAttribute("data-question-id") ?? "",
        stem: row.querySelector("[data-stem]")?.textContent?.trim() ?? "",
        choices: choices.map(choice => choice.textContent?.trim() ?? ""),
        correct: choices.flatMap((choice, i) => choice.hasAttribute("data-correct") ? [choiceLetters[i]] : []),
        explanations: choices.map(choice => choice.getAttribute("data-explanation")?.trim() || "-"),
      }
    })
  }
  if (!rows.length || rows.length > 500) throw Error("Le fichier doit contenir entre 1 et 500 questions prises en charge.")
  const ids = new Set<string>()
  const stems = new Set<string>()
  const key = (text: string) => text.normalize("NFKC").trim().replace(/\s+/g, " ").toLowerCase()
  rows.forEach((row, i) => {
    const stem = key(row.stem)
    if (!/^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}$/.test(row.id) || ids.has(row.id.toLowerCase()) || stems.has(stem) ||
      !stem || row.stem.length > 4000 || row.choices.length !== 4 || row.choices.some(choice => !choice || choice.length > 2000) ||
      new Set(row.choices.map(key)).size !== 4 || row.correct.length !== 1 || row.explanations.some(explanation => explanation.length > 4000)) {
      throw Error(`Question ${i + 1} : énoncé et identifiant uniques, quatre choix distincts et une bonne réponse sont requis.`)
    }
    ids.add(row.id.toLowerCase()); stems.add(stem)
  })
  return rows
}
