import {render} from "@testing-library/react"
import {QuizMathText,splitMath} from "./QuizMathText"

test("four common math delimiters are interpreted",()=>{
 const s=String.raw`$L^p$ \(\sigma=E\varepsilon\) $$\frac{1}{p}$$ \[\int_0^1 x\,dx\]`
 expect(splitMath(s).filter(p=>p.kind==="math"||p.kind==="display")).toHaveLength(4)
 const {container}=render(<QuizMathText text={s}/>)
 expect(container.querySelectorAll(".katex")).toHaveLength(4)
})
test("code, malformed formula and ordinary characters stay intact",()=>{
 const s="`$x$` texte " + String.raw`$\notACommand$`
 const {container}=render(<QuizMathText text={s}/>)
 expect(container.querySelector("code")?.textContent).toBe("$x$")
 expect(container.textContent).toContain(String.raw`$\notACommand$`)
 expect(container.querySelector("script")).toBeNull()
})
test("Arabic and math coexist",()=>{
 const {container}=render(<QuizMathText text={String.raw`احسب $\frac{120}{10}$`}/>)
 expect(container.textContent).toContain("احسب")
 expect(container.querySelector(".katex")).not.toBeNull()
})
