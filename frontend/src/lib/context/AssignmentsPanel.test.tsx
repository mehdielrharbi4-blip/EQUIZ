import {render,screen,fireEvent,within,waitFor} from "@testing-library/react"
import {AssignmentsPanel} from "./AssignmentsPanel"
const mock=jest.fn()
const id="assignment-1"
const q={stem:"Quel est le résultat ?",choices:["D : Quatre","B : Deux","A : Un","C : Trois"],correct:["B"],explanations:["-","Justification exacte","-","-"]}
const a={id,title:"Devoir test",module:"Maths",due_at:"2027-01-01T00:00:00Z",published:false,publishable:true,count:2,format:"single",questions:[q,{...q,stem:"Deuxième énoncé"}]}
const response=(body:unknown)=>Promise.resolve({ok:true,json:async()=>body})
beforeEach(()=>{mock.mockReset();global.fetch=mock})
afterEach(()=>jest.restoreAllMocks())
test("teacher sees full-width separate question cards, four choices, and a guarded publish action",async()=>{
 mock.mockImplementation((url:string)=>response(url.includes("teacher/modules/")?{results:[],has_next:false}:url.endsWith(`${id}/`)?a:[a]))
 render(<AssignmentsPanel role="TEACHER" token="test"/>)
 expect(screen.getByRole("heading",{name:"Nouveau devoir"})).toBeInTheDocument()
 expect(screen.queryByRole("combobox",{name:/type d.activit/i})).not.toBeInTheDocument()
 fireEvent.click(await screen.findByRole("button",{name:"Ouvrir"}))
 const panel=await screen.findByRole("region",{name:"Devoir test"})
 expect(panel).toHaveClass("eq-assignment-workspace")
 expect(panel.querySelectorAll(".eq-assignment-question")).toHaveLength(2)
 expect(panel.querySelectorAll(".eq-user-form")).toHaveLength(0)
 expect(within(panel).queryByRole("radio")).not.toBeInTheDocument()
 expect(within(panel).getAllByText("Quatre")).toHaveLength(2)
 expect(within(panel).getByRole("button",{name:"Publier"})).toBeEnabled()
})
test("student sees one stacked card per question without the official answer",async()=>{
 const clean={...a,published:true,questions:a.questions.map(({stem,choices})=>({stem,choices}))}
 mock.mockImplementation((url:string)=>response(url.endsWith(`${id}/`)?clean:[clean]))
 render(<AssignmentsPanel role="STUDENT" token="test"/>)
 fireEvent.click(await screen.findByRole("button",{name:"Commencer"}))
 const panel=await screen.findByRole("region",{name:"Devoir test"})
 expect(panel.querySelectorAll(".eq-assignment-question")).toHaveLength(2)
 const radios=within(panel).getAllByRole("radio")
 expect(radios).toHaveLength(8)
 fireEvent.click(radios[0]);fireEvent.click(radios[1]);expect(radios[0]).not.toBeChecked();expect(radios[1]).toBeChecked()
 expect(within(panel).queryByText("Bonne réponse")).not.toBeInTheDocument()
 expect(within(panel).getByText("1/2 réponses renseignées")).toBeInTheDocument()
})
test("teacher confirms deletion before requesting it",async()=>{
 let deleted=false
 mock.mockImplementation((url:string,init:RequestInit)=>{if(init.method==="POST"){deleted=true;return response({ok:true})}return response(url.includes("teacher/modules/")?{results:[],has_next:false}:deleted?[]:[a])})
 const confirm=jest.spyOn(window,"confirm").mockReturnValue(false)
 render(<AssignmentsPanel role="TEACHER" token="test"/>)
 fireEvent.click(await screen.findByRole("button",{name:"Supprimer"}))
 expect(mock.mock.calls.some(([,init])=>init.method==="POST")).toBe(false)
 confirm.mockReturnValue(true)
 fireEvent.click(screen.getByRole("button",{name:"Supprimer"}))
 await screen.findByText("Aucun devoir pour le moment")
 await waitFor(()=>expect(mock).toHaveBeenCalledWith(expect.stringContaining(`${id}/`),expect.objectContaining({method:"POST",body:JSON.stringify({action:"delete"})})))
})
