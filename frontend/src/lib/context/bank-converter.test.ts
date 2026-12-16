import { convertBank } from "./bank-converter"

test("converts a Moodle single-answer question and its feedback locally", () => {
  const xml = `<quiz><question type="multichoice"><single>true</single>
    <questiontext><text><![CDATA[<p>2 + 2</p>]]></text></questiontext>
    <answer fraction="0"><text>3</text></answer>
    <answer fraction="100"><text>4</text><feedback><text>Exact</text></feedback></answer>
    <answer fraction="0"><text>5</text></answer><answer fraction="0"><text>6</text></answer>
  </question></quiz>`
  expect(convertBank("test.xml", xml)).toEqual([{
    id: "moodle-1", stem: "2 + 2", choices: ["3", "4", "5", "6"],
    correct: ["B"], explanations: ["-", "Exact", "-", "-"],
  }])
})

test("converts structured HTML without inserting its content into the page", () => {
  const html = `<article data-question-id="one"><p data-stem>2 + 2</p>
    <span data-choice>3</span><span data-choice>5</span><span data-choice>6</span>
    <span data-choice data-correct data-explanation="Exact">4</span></article>`
  expect(convertBank("test.html", html)[0].correct).toEqual(["D"])
  expect(document.querySelector("[data-question-id]")).toBeNull()
  expect(() => convertBank("test.html", html + html)).toThrow(/identifiant uniques?/)
  expect(() => convertBank("test.xml", "<!DOCTYPE quiz><quiz/>")).toThrow(/DTD/)
})
