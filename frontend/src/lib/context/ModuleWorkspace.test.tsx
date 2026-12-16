import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { ModuleWorkspace, type WorkspaceMode } from "./ModuleWorkspace"
import { LanguageProvider } from "./LanguageProvider"

const cohort = {id:"12345678-1234-4234-8234-123456789abc",cursus:"EMINES",niveau:"1A",annee_diplomation:2029}
const item = {id:"22345678-1234-4234-8234-123456789abc",titre:"Informatique",code:"CS201",promotion:cohort,enseignant:{nom:"Example",prenom:"Test"},icone:"💻",types_autorises:["code"],nombre_chapitres:0}
const names = ["Connaissances et concepts","Calcul et résolution","Analyse et raisonnement","Application et interprétation","Algorithmique et programmation","Grammaire et syntaxe","Vocabulaire et traduction","Compréhension de texte"]
const ids = ["knowledge","calculation","analysis","application","code","grammar","vocabulary","reading_comprehension"]
const icons = ["📐","⚛️","⚙️","🌡️","🫁","💻","🧪","⚡","📊","🇫🇷","🇬🇧","🇪🇸","🇨🇳","📖","📚"]
const labels = (s:string) => ({FR:s,EN:s,AR:s})
const catalog = {version:2,choices_per_question:4,module_icons:icons.map(icon=>({icon,labels:labels(icon)}))}
const fetchMock = jest.fn()
const response = (body: unknown, status = 200) => Promise.resolve({ok:status>=200&&status<300,status,json:async()=>body})
const page = (results: unknown[]) => response({results,page:1,has_next:false})
function show(role: "ADMIN"|"TEACHER"|"STUDENT", mode: WorkspaceMode = "modules") {return render(<LanguageProvider><ModuleWorkspace role={role} token="test-token" mode={mode} /></LanguageProvider>)}
beforeEach(()=>{localStorage.clear();fetchMock.mockReset();global.fetch=fetchMock})

test("teacher creates the module with promotion enrollment", async()=>{
 fetchMock.mockImplementation((url:string, init:RequestInit)=>init.method==="POST"?response(item,201):url.includes("catalog/")?response(catalog):url.includes("promotions/")?page([cohort]):page([]))
 show("TEACHER")
 fireEvent.click(await screen.findByRole("button",{name:"+ Créer un module"}))
 fireEvent.change(screen.getByLabelText("Nom du module"),{target:{value:"Informatique"}})
 fireEvent.change(screen.getByLabelText("Code module"),{target:{value:"CS201"}})
 fireEvent.change(screen.getByLabelText("Icône"),{target:{value:"💻"}})
 expect(screen.getByLabelText("Affectation des étudiants")).toHaveValue("promotion")
 fireEvent.click(screen.getByRole("button",{name:"Enregistrer"}))
 await screen.findByRole("heading",{name:"Module créé"})
 expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining("/api/teacher/modules/"),expect.objectContaining({method:"POST",body:expect.any(String)}))
 const [, request] = fetchMock.mock.calls.find(([, init]) => init.method === "POST")!
 expect(JSON.parse(request.body)).toMatchObject({titre:"Informatique",code:"CS201",promotion:cohort.id,icone:"💻",enrollment_mode:"promotion",students:[],collaborators:[]})
})
test("student only reads authorized modules and chapters",async()=>{
 fetchMock.mockImplementation((url:string)=>url.includes("catalog/")?response(catalog):url.includes("chapters/")?page([{id:cohort.id,titre:"Introduction"}]):page([item]))
 show("STUDENT", "chapters")
 const select = await screen.findByLabelText("Module")
 expect(screen.getByRole("option",{name:/💻.*Informatique/})).toBeInTheDocument()
 fireEvent.change(select,{target:{value:item.id}})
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
test("teacher details expose no orientation editor or question bank",async()=>{
 fetchMock.mockImplementation((url:string,init:RequestInit)=>init.method==="PATCH"?response({...item,types_autorises:["code","analysis"]}):url.includes("catalog/")?response(catalog):url.includes("promotions/")?page([cohort]):url.includes("chapters/")?page([]):page([item]))
 show("TEACHER");fireEvent.click(await screen.findByRole("button",{name:/Informatique/}));
 expect(screen.queryByRole("button",{name:"Types de questions"})).not.toBeInTheDocument()
 expect(screen.queryByText(/banque de questions/i)).not.toBeInTheDocument()
 expect(fetchMock.mock.calls.every(([,init])=>init.method==="GET")).toBe(true)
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
  show("TEACHER", "chapters");fireEvent.change(await screen.findByLabelText("Module"),{target:{value:item.id}})
  const button=await screen.findByRole("button",{name:"Supprimer le chapitre : Introduction"})
  fireEvent.click(button);expect(removed).toBe(false)
  confirm.mockReturnValue(true);fireEvent.click(button)
  await screen.findByText("Aucun chapitre disponible.")
  expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining(`/teacher/modules/${item.id}/chapters/${child.id}/`),expect.objectContaining({method:"DELETE"}))
 } finally {confirm.mockRestore()}
})


test("teacher creates a real chapter through the authorized API",async()=>{
 let created=false
 const child={id:cohort.id,titre:"Introduction"}
 fetchMock.mockImplementation((url:string,init:RequestInit)=>{
  if(init.method==="POST"){created=true;return response(child,201)}
  return url.includes("catalog/")?response(catalog):url.includes("promotions/")?page([cohort]):url.includes("chapters/")?page(created?[child]:[]):page([item])
 })
 show("TEACHER", "chapters");fireEvent.change(await screen.findByLabelText("Module"),{target:{value:item.id}})
 expect(screen.queryByLabelText("Titre du chapitre")).not.toBeInTheDocument()
 fireEvent.click(screen.getByRole("button",{name:"+ Créer un chapitre"}))
 fireEvent.change(screen.getByLabelText("Titre du chapitre"),{target:{value:"Introduction"}})
 fireEvent.click(screen.getByRole("button",{name:"Créer un chapitre"}))
 await screen.findByText("Introduction")
 expect(screen.queryByLabelText("Titre du chapitre")).not.toBeInTheDocument()
 expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining(`/teacher/modules/${item.id}/chapters/`),expect.objectContaining({method:"POST",body:JSON.stringify({titre:"Introduction"})}))
})

test("teacher must confirm removal of own module",async()=>{
 let removed=false
 fetchMock.mockImplementation((url:string,init:RequestInit)=>{
  if(init.method==="DELETE"){removed=true;return response(null,204)}
  return url.includes("catalog/")?response(catalog):url.includes("promotions/")?page([cohort]):url.includes("chapters/")?page([]):page(removed?[]:[item])
 })
 const confirm=jest.spyOn(window,"confirm").mockReturnValue(false)
 try {
  show("TEACHER");fireEvent.click(await screen.findByRole("button",{name:/Informatique/}))
  const button=screen.getByRole("button",{name:"Supprimer le module"})
  fireEvent.click(button);expect(removed).toBe(false)
  confirm.mockReturnValue(true);fireEvent.click(button)
  await screen.findByText("Aucun module actif.")
  expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining(`/teacher/modules/${item.id}/`),expect.objectContaining({method:"DELETE"}))
 } finally {confirm.mockRestore()}
})

test("module details show general information and settings, not chapter or file operations",async()=>{
 fetchMock.mockImplementation((url:string)=>url.includes("catalog/")?response(catalog):url.includes("promotions/")?page([cohort]):page([item]))
 show("TEACHER");fireEvent.click(await screen.findByRole("button",{name:/Informatique/}))
 expect(screen.getByRole("heading",{name:"Informations générales"})).toBeInTheDocument()
 expect(screen.queryByRole("button",{name:"Types de questions"})).not.toBeInTheDocument()
 expect(screen.queryByRole("button",{name:/Créer un chapitre|Déposer le PDF/})).not.toBeInTheDocument()
 expect(fetchMock.mock.calls.every(([url])=>!url.includes("/documents/"))).toBe(true)
})
test("documents section selects a real chapter and only exposes document actions",async()=>{
 const child={id:cohort.id,titre:"Introduction"}
 fetchMock.mockImplementation((url:string)=>url.includes("/documents/")?page([]):url.includes("/chapters/")?page([child]):page([item]))
 show("TEACHER","documents");fireEvent.change(await screen.findByLabelText("Module"),{target:{value:item.id}})
 const picker=await screen.findByLabelText("Chapitre")
 expect(screen.getByRole("option",{name:"📁 Introduction"})).toBeInTheDocument()
 fireEvent.change(picker,{target:{value:child.id}})
 await screen.findByText("Aucun document dans ce chapitre.")
 expect(screen.queryByRole("button",{name:"Déposer le PDF"})).not.toBeInTheDocument()
 expect(screen.queryByLabelText("Fichier PDF (20 Mio max.)")).not.toBeInTheDocument()
 fireEvent.click(screen.getByRole("button",{name:"+ Déposer un PDF"}))
 expect(screen.getByRole("button",{name:"Déposer le PDF"})).toBeInTheDocument()
 expect(screen.queryByText("Aucun document dans ce chapitre.")).not.toBeInTheDocument()
 fireEvent.click(screen.getByRole("button",{name:"Retour aux documents"}))
 await screen.findByText("Aucun document dans ce chapitre.")
 expect(screen.queryByRole("button",{name:"Déposer le PDF"})).not.toBeInTheDocument()
 expect(screen.queryByRole("button",{name:/Créer un chapitre|Supprimer le module|Types de questions/})).not.toBeInTheDocument()
 expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining(`/teacher/modules/${item.id}/chapters/${child.id}/documents/`),expect.anything())
})

test("opening documents from a module retains the authorized module selection",async()=>{
 fetchMock.mockImplementation((url:string)=>url.includes("/chapters/")?page([{id:cohort.id,titre:"Introduction"}]):page([item]))
 render(<LanguageProvider><ModuleWorkspace role="STUDENT" token="test-token" mode="documents" initialModuleId={item.id}/></LanguageProvider>)
 await screen.findByLabelText("Chapitre")
 expect(screen.getAllByRole("heading",{name:"Documents pédagogiques"}).length).toBeGreaterThan(0)
 expect(screen.queryByRole("button",{name:/Créer un chapitre|Supprimer le module/})).not.toBeInTheDocument()
})
