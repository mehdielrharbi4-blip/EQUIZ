import type { ReactNode } from "react"
import katex from "katex"
import { splitMath } from "./QuizMathText"

// Shared delimiter parser: preserve code, literal currency and original notation.
export function ScientificText({text}:{text:string}) {
  const parts: ReactNode[] = splitMath(text).map((part,index) => {
    if (part.kind === "text") return part.value
    if (part.kind === "code") return <code key={index} dir="ltr" className="whitespace-pre-wrap break-words">{part.value}</code>
    const display = part.kind === "display"
    try {
      if (part.value.length > 1500) throw Error("Formula too long")
      const html = katex.renderToString(part.value,{output:"htmlAndMathml",displayMode:display,throwOnError:true,trust:false,maxExpand:200,maxSize:10,strict:"ignore"})
      return <span key={index} dir="ltr" className={display?"block max-w-full overflow-x-auto py-2 text-center":"inline-block max-w-full align-middle"} dangerouslySetInnerHTML={{__html:html}} />
    } catch { return part.original }
  })
  return <span className="whitespace-pre-wrap break-words font-normal leading-relaxed">{parts}</span>
}
