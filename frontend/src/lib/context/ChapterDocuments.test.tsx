import { fireEvent, render, screen } from "@testing-library/react"
import { ChapterDocuments } from "./ChapterDocuments"
import { LanguageProvider } from "./LanguageProvider"
const id="12345678-1234-4234-8234-123456789abc"
const doc={id,nom:"cours.pdf",taille:4,extraction:"PRET"}
const mock=jest.fn()
const response=(body:unknown,status=200)=>Promise.resolve({ok:status>=200&&status<300,status,json:async()=>body})
function show(role:"TEACHER"|"STUDENT"){return render(<LanguageProvider><ChapterDocuments role={role} token="test-token" moduleId={id} chapterId={id}/></LanguageProvider>)}
beforeEach(()=>{localStorage.clear();mock.mockReset();global.fetch=mock})
test("student sees a PDF and cannot upload or delete",async()=>{
 mock.mockImplementation(()=>response({results:[doc],page:1,has_next:false}))
 show("STUDENT");fireEvent.click(screen.getByRole("button",{name:"Documents"}))
 await screen.findByText("cours.pdf")
 expect(screen.getByRole("button",{name:"Consulter"})).toBeEnabled()
 expect(screen.getByRole("button",{name:"Télécharger"})).toBeEnabled()
 expect(screen.queryByRole("button",{name:"Supprimer"})).not.toBeInTheDocument()
 expect(screen.queryByRole("button",{name:"Déposer le PDF"})).not.toBeInTheDocument()
})
test("teacher uploads a real multipart payload and reloads the list",async()=>{
 let posted=false
 mock.mockImplementation((_url:string,init:RequestInit)=>{if(init.method==="POST"){posted=true;return response(doc,201)}return response({results:posted?[doc]:[],page:1,has_next:false})})
 show("TEACHER");fireEvent.click(screen.getByRole("button",{name:"Documents"}))
 await screen.findByText("Aucun document dans ce chapitre.")
 expect(screen.queryByLabelText("Fichier PDF (20 Mio max.)")).not.toBeInTheDocument()
 fireEvent.click(screen.getByRole("button",{name:"Déposer un PDF"}))
 fireEvent.change(screen.getByLabelText("Fichier PDF (20 Mio max.)"),{target:{files:[new File(["%PDF"],"cours.pdf",{type:"application/pdf"})]}})
 fireEvent.click(screen.getByRole("button",{name:"Déposer le PDF"}))
 await screen.findByText("cours.pdf")
 expect(mock).toHaveBeenCalledWith(expect.stringContaining("/documents/"),expect.objectContaining({method:"POST",body:expect.any(FormData),headers:{Authorization:"Bearer test-token"}}))
})

test("only teachers see the external conversion link, without sending any file",async()=>{
 mock.mockImplementation(()=>response({results:[],page:1,has_next:false}))
 const teacher=show("TEACHER")
 fireEvent.click(screen.getByRole("button",{name:"Documents"}))
 await screen.findByText("Aucun document dans ce chapitre.")
 expect(screen.queryByRole("link",{name:/Convertir un document en PDF/})).not.toBeInTheDocument()
 fireEvent.click(screen.getByRole("button",{name:"Déposer un PDF"}))
 const link=screen.getByRole("link",{name:/Convertir un document en PDF/})
 expect(link).toHaveAttribute("href","https://www.ilovepdf.com/fr")
 expect(link).toHaveAttribute("target","_blank")
 expect(link).toHaveAttribute("rel","noopener noreferrer")
 expect(mock.mock.calls.every(([url])=>typeof url==="string"&&!url.includes("ilovepdf.com"))).toBe(true)
 teacher.unmount()
 show("STUDENT")
 fireEvent.click(screen.getByRole("button",{name:"Documents"}))
 await screen.findByText("Aucun document dans ce chapitre.")
 expect(screen.queryByRole("link",{name:/Convertir un document en PDF/})).not.toBeInTheDocument()
})

test("standalone documents open directly without a redundant toggle",async()=>{
 mock.mockImplementation(()=>response({results:[doc],page:1,has_next:false}))
 render(<LanguageProvider><ChapterDocuments role="STUDENT" token="test-token" moduleId={id} chapterId={id} standalone/></LanguageProvider>)
 await screen.findByText("cours.pdf")
 expect(screen.queryByRole("button",{name:"Documents"})).not.toBeInTheDocument()
 expect(screen.getByRole("button",{name:"Télécharger"})).toBeEnabled()
})

test("non PDF is rejected at selection and never posted",async()=>{
 mock.mockImplementation(()=>response({results:[],page:1,has_next:false}))
 show("TEACHER");fireEvent.click(screen.getByRole("button",{name:"Documents"}))
 await screen.findByText("Aucun document dans ce chapitre.")
 fireEvent.click(screen.getByRole("button",{name:"Déposer un PDF"}))
 const input=screen.getByLabelText("Fichier PDF (20 Mio max.)") as HTMLInputElement
 fireEvent.change(input,{target:{files:[new File(["word"],"cours.docx")]}})
 expect(screen.getByRole("alert")).toHaveTextContent("Convertissez ce document en PDF")
 expect(screen.getByRole("button",{name:"Déposer le PDF"})).toBeDisabled()
 expect(mock.mock.calls.every(([,init])=>init.method!=="POST")).toBe(true)
})

