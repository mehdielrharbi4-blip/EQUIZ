import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { ModuleWorkspace } from "./ModuleWorkspace"
import { LanguageProvider } from "./LanguageProvider"

const cohort = {id:"12345678-1234-4234-8234-123456789abc",cursus:"EMINES",niveau:"1A",annee_diplomation:2029}
const item = {id:"22345678-1234-4234-8234-123456789abc",titre:"Informatique",code:"CS201",promotion:cohort,enseignant:{nom:"Example",prenom:"Test"},icone:"💻",types_autorises:["code"],nombre_chapitres:0}
const names = ["Connaissances et concepts","Calcul et résolution","Analyse et raisonnement","Application et interprétation","Algorithmique et programmation","Grammaire et syntaxe","Vocabulaire et traduction","Compréhension de texte"]
const ids = ["knowledge","calculation","analysis","application","code","grammar","vocabulary","reading_comprehension"]
const icons = ["📐","⚛️","⚙️","🌡️","🫁","💻","🧪","⚡","📊","🇫🇷","🇬🇧","🇪🇸","🇨🇳","📖","📚"]
const labels = (s:string) => ({FR:s,EN:s,AR:s})
const catalog = {version:2,choices_per_question:4,orientations:ids.map((id,i)=>({id,icon:"📘",labels:labels(names[i])})),module_icons:icons.map(icon=>({icon,labels:labels(icon)}))}
const fetchMock = jest.fn()
const response = (body: unknown, status = 200) => Promise.resolve({ok:status>=200&&status<300,status,json:async()=>body})
const page = (results: unknown[]) => response({results,page:1,has_next:false})
function show(role: "ADMIN"|"TEACHER"|"STUDENT") {return render(<LanguageProvider><ModuleWorkspace role={role} token="test-token" /></LanguageProvider>)}
beforeEach(()=>{localStorage.clear();fetchMock.mockReset();global.fetch=fetchMock})

test("teacher chooses orientations and sends exactly the validated module data", async()=>{
 fetchMock.mockImplementation((url:string, init:RequestInit)=>init.method==="POST"?response(item,201):url.includes("catalog/")?response(catalog):url.includes("promotions/")?page([cohort]):page([]))
 show("TEACHER")
 fireEvent.click(await screen.findByRole("button",{name:"+ Créer un module"}))
 fireEvent.change(screen.getByLabelText("Nom du module"),{target:{value:"Informatique"}})
 fireEvent.change(screen.getByLabelText("Code module"),{target:{value:"CS201"}})
 fireEvent.change(screen.getByLabelText("Icône"),{target:{value:"💻"}})
 fireEvent.click(screen.getByRole("button",{name:"Continuer →"}))
 expect(screen.getByRole("button",{name:"Continuer →"})).toBeDisabled()
 expect(screen.getAllByRole("checkbox")).toHaveLength(8)
 fireEvent.click(screen.getByRole("checkbox",{name:/Algorithmique et programmation/}))
 fireEvent.click(screen.getByRole("button",{name:"Continuer →"}))
 await screen.findByRole("heading",{name:"Module créé"})
 expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining("/api/teacher/modules/"),expect.objectContaining({method:"POST",body:JSON.stringify({titre:"Informatique",code:"CS201",promotion:cohort.id,icone:"💻",types_autorises:["code"]})}))
})
test("student only reads authorized modules and chapters",async()=>{
 fetchMock.mockImplementation((url:string)=>url.includes("catalog/")?response(catalog):url.includes("chapters/")?page([{id:cohort.id,titre:"Introduction"}]):page([item]))
 show("STUDENT")
 fireEvent.click(await screen.findByRole("button",{name:/Informatique/}))
 await screen.findByText("Introduction")
 expect(screen.queryByRole("button",{name:/Créer un module|Types de questions|Retirer du catalogue|Supprimer le chapitre/})).not.toBeInTheDocument()
 expect(fetchMock.mock.calls.every(([,init])=>init.method==="GET")).toBe(true)
})
test("admin sees administrative metadata and confirms archive",async()=>{
 let removed=false
 fetchMock.mockImplementation((_url:string,init:RequestInit)=>{if(init.method==="DELETE"){removed=true;return response(null,204)}return page(removed?[]:[item])})
 const confirm=jest.spyOn(window,"confirm").mockReturnValue(true)
 try {show("ADMIN");fireEvent.click(await screen.findByRole("button",{name:"Retirer du catalogue"}));await screen.findByText("Aucun module actif.");expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining(`/admin/modules/${item.id}/`),expect.objectContaining({method:"DELETE"}));expect(fetchMock.mock.calls.every(([url])=>!url.includes("catalog/"))).toBe(true)} finally {confirm.mockRestore()}
})
test("invalid catalog fails closed",async()=>{
 fetchMock.mockImplementation((url:string)=>url.includes("catalog/")?response({...catalog,version:1}):page([cohort]))
 show("TEACHER")
 await screen.findByRole("alert")
 expect(screen.queryByRole("button",{name:/Créer un module/})).not.toBeInTheDocument()
})
test("teacher saves changed orientations only",async()=>{
 fetchMock.mockImplementation((url:string,init:RequestInit)=>init.method==="PATCH"?response({...item,types_autorises:["code","analysis"]}):url.includes("catalog/")?response(catalog):url.includes("promotions/")?page([cohort]):url.includes("chapters/")?page([]):page([item]))
 show("TEACHER");fireEvent.click(await screen.findByRole("button",{name:/Informatique/}));fireEvent.click(screen.getByRole("button",{name:"Types de questions"}));fireEvent.click(screen.getByRole("checkbox",{name:/Analyse et raisonnement/}));fireEvent.click(screen.getByRole("button",{name:"Enregistrer"}));await waitFor(()=>expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining(`/teacher/modules/${item.id}/types/`),expect.objectContaining({method:"PATCH",body:JSON.stringify({types_autorises:["code","analysis"]})})))
})

test("teacher confirms chapter removal and refreshes the list",async()=>{
 let removed=false
 const child={id:cohort.id,titre:"Introduction"}
 fetchMock.mockImplementation((url:string,init:RequestInit)=>{
  if(init.method==="DELETE"){removed=true;return response(null,204)}
  return url.includes("catalog/")?response(catalog):url.includes("promotions/")?page([cohort]):url.includes("chapters/")?page(removed?[]:[child]):page([item])
 })
 const confirm=jest.spyOn(window,"confirm").mockReturnValue(false)
 try {
  show("TEACHER");fireEvent.click(await screen.findByRole("button",{name:/Informatique/}))
  const button=await screen.findByRole("button",{name:"Supprimer le chapitre : Introduction"})
  fireEvent.click(button);expect(removed).toBe(false)
  confirm.mockReturnValue(true);fireEvent.click(button)
  await screen.findByText("Aucun chapitre disponible.")
  expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining(`/teacher/modules/${item.id}/chapters/${child.id}/`),expect.objectContaining({method:"DELETE"}))
 } finally {confirm.mockRestore()}
})
