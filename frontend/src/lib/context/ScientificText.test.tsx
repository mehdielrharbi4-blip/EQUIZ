import { render, screen } from "@testing-library/react"
import { ScientificText } from "./ScientificText"
test("renders delimited math as MathML and keeps text",()=>{
 const {container}=render(<ScientificText text={String.raw`Calcul : \(\frac{1}{2}\).`}/>)
 expect(container.querySelector("math")).not.toBeNull()
 expect(container.querySelector("mfrac")).not.toBeNull()
 expect(screen.getByText(/Calcul/)).toBeInTheDocument()
})
test("plain text remains text, not executable HTML",()=>{
 const {container}=render(<ScientificText text={'<img src=x onerror=alert(1)> texte'}/>)
 expect(container.querySelector("img")).toBeNull()
 expect(screen.getByText(/onerror/)).toBeInTheDocument()
})

// One renderer for every module; fixtures test display, not AI accuracy.
test.each([
 ["Mathématiques", String.raw`\(\int_0^1 x^2\,dx=\frac13\)`],
 ["Mécanique", String.raw`\(\sigma=E\varepsilon\)`],
 ["Physique", String.raw`\(\vec F=m\vec a\)`],
 ["Chimie", String.raw`\(2\mathrm{H_2}+\mathrm{O_2}\rightarrow2\mathrm{H_2O}\)`],
 ["Biomédical", String.raw`\(J=-D\nabla C\)`],
 ["Thermodynamique", String.raw`\(PV=nRT\)`],
 ["Électronique", String.raw`\(U=RI\)`],
 ["Statistiques", String.raw`\(\mathbb P(X\le x)\)`],
 ["Informatique", String.raw`\(O(n\log n)\)`],
 ["Arabe", String.raw`النتيجة \(x^2\)`],
])("renders scientific notation in %s",(_subject,text)=>{
 const {container}=render(<ScientificText text={text}/>)
 expect(container.querySelector("math")).not.toBeNull()
})
test("preserves code, language prose and currency without inventing math",()=>{
 const text="if x < 3:\n    print(x)\n$5 and $10"
 const {container}=render(<ScientificText text={text}/>)
 expect(container.textContent).toBe(text)
 expect(container.querySelector("math")).toBeNull()
})
test("invalid notation falls back to the original text",()=>{
 const text=String.raw`\(\notARealCommand{a}\)`
 const {container}=render(<ScientificText text={text}/>)
 expect(container.textContent).toBe(text)
})

test("renders explicit undelimited TeX atoms but not arbitrary identifiers",()=>{
 const {container}=render(<ScientificText text={String.raw`La mesure \mu_2 est absolument continue par rapport à \mu_1 sur \mathbb{C}.`}/>)
 expect(container.querySelectorAll("math")).toHaveLength(3)
 const code=render(<ScientificText text="variable_x_0"/>);expect(code.container.textContent).toBe("variable_x_0")
})
