// Labels embedded by older generators are cosmetic, not answer identifiers.
// Strip only a complete, unique A–C/A–D permutation; never reorder options.
export function displayChoices(choices:string[]):string[]{
 const matches=choices.map(text=>/^\s*(?:\(([A-D])\)|([A-D])\s*[.):])\s+(\S[\s\S]*)$/.exec(text))
 const labels=matches.map(m=>m&&(m[1]||m[2]))
 if((choices.length===3||choices.length===4)&&labels.every(l=>l&&"ABCD".slice(0,choices.length).includes(l))&&new Set(labels).size===choices.length)return matches.map(m=>m![3])
 return choices
}
