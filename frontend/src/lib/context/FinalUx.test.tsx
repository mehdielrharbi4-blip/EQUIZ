import {fireEvent,render,screen,waitFor,within} from "@testing-library/react"
import {AssignmentsPanel} from "./AssignmentsPanel"
import {ModuleWorkspace} from "./ModuleWorkspace"
import {StudentTrainingShortcut} from "./StudentTrainingShortcut"
import {LanguageProvider} from "./LanguageProvider"

const fakeFetch=jest.fn()
const page=(results:unknown[])=>({page:1,has_next:false,results})
const response=(data:unknown)=>Promise.resolve({ok:true,json:async()=>data})
const promo={id:"12345678-1234-4234-8234-123456789abc",cursus:"EMINES",niveau:"CI1",annee_diplomation:2029}
const mod={id:"22345678-1234-4234-8234-123456789abc",titre:"Physique",code:"PHY",icone:"⚛️",promotion:promo,enseignant:{nom:"Dupont",prenom:"Jean"},nombre_etudiants:12,nombre_chapitres:1,orientations:["calculation","analysis"]}
const ch={id:"32345678-1234-4234-8234-123456789abc",titre:"Mécanique"}
const icons=["📐","⚛️","⚙️","🌡️","🫁","💻","🧪","⚡","📊","🇫🇷","🇬🇧","🇪🇸","🇨🇳","📖","📚"]
const catalog={version:2,choices_per_question:4,module_icons:icons.map(icon=>({icon,labels:{FR:icon,EN:icon,AR:icon}}))}
beforeEach(()=>{fakeFetch.mockReset();global.fetch=fakeFetch;localStorage.clear()})

test("assignment orientations are hidden until the selected module is known and assignments are sourced by chapter",async()=>{
 fakeFetch.mockImplementation((url:string)=>response(url.includes("assignments/")?[]:url.includes("/documents/")?page([{id:"d1",nom:"Cours.pdf",analysis:{state:"READY"}},{id:"d2",nom:"En cours.pdf",analysis:{state:"ANALYZING"}}]):url.includes("/chapters/")?page([ch]):page([mod])))
 render(<AssignmentsPanel role="TEACHER" token="token-test"/>)
 expect(screen.queryByRole("heading",{name:/Orientations pédagogiques/})).not.toBeInTheDocument()
 expect(screen.getByRole("button",{name:"Préparer le devoir"})).toBeDisabled()
 await screen.findByRole("option",{name:"Physique"})
 fireEvent.change(screen.getByLabelText("Module"),{target:{value:mod.id}})
 expect(await screen.findByRole("button",{name:"Calcul et résolution"})).toBeInTheDocument()
 expect(screen.queryByRole("button",{name:"Connaissances et concepts"})).not.toBeInTheDocument()
 await screen.findByRole("checkbox",{name:"Mécanique"})
 expect(screen.getByText("Mécanique")).toBeInTheDocument()
 expect(screen.queryByText("En cours.pdf")).not.toBeInTheDocument()
 fireEvent.change(screen.getByLabelText("Module"),{target:{value:""}})
 expect(screen.queryByRole("heading",{name:/Orientations pédagogiques/})).not.toBeInTheDocument()
 expect(screen.queryByText("Cours.pdf")).not.toBeInTheDocument()
})

test("teacher module has real metadata, separate settings and scoped chapter and document entries",async()=>{
 fakeFetch.mockImplementation((url:string)=>response(url.includes("catalog/")?catalog:url.includes("promotions/")?page([promo]):url.includes("chapters/")?page([ch]):page([mod])))
 const open=jest.fn()
 render(<LanguageProvider><ModuleWorkspace role="TEACHER" token="token-test" onOpenSection={open}/></LanguageProvider>)
 fireEvent.click(await screen.findByRole("button",{name:/Physique/}))
 expect(screen.getByRole("heading",{name:"Informations générales"})).toBeInTheDocument()
 expect(screen.getByText("12")).toBeInTheDocument()
 expect(await screen.findByText("Mécanique")).toBeInTheDocument()
 const settings=screen.getByRole("button",{name:"Paramètres"})
 expect(settings).toHaveAttribute("aria-expanded","false")
 expect(screen.queryByRole("button",{name:"Enregistrer les orientations"})).not.toBeInTheDocument()
 fireEvent.click(settings)
 expect(screen.getByRole("button",{name:"Enregistrer les orientations"})).toBeInTheDocument()
 expect(settings).toHaveAttribute("aria-expanded","true")
 fireEvent.click(screen.getByRole("button",{name:/Mes chapitres/}))
 expect(open).toHaveBeenCalledWith("chapters",mod.id)
 fireEvent.click(screen.getByRole("button",{name:/Mes documents PDF/}))
 expect(open).toHaveBeenCalledWith("documents",mod.id)
})

test("student shortcut shows latest completed quiz instead of a fake score",async()=>{
 fakeFetch.mockImplementation(()=>response({history:[{module:"Ancien module",date:"2026-12-01T12:00:00Z",score:11,correct:11,total:20},{module:"Physique",date:"2026-12-10T12:00:00Z",score:16,correct:8,total:10}]}))
 const start=jest.fn(),history=jest.fn()
 render(<StudentTrainingShortcut token="token-test" onStart={start} onHistory={history}/>)
 expect(await screen.findByText("Physique · 8/10 bonnes réponses")).toBeInTheDocument()
 const panel=screen.getByRole("region",{name:"Entraînement rapide"})
 expect(within(panel).getByText("16")).toBeInTheDocument()
 fireEvent.click(screen.getByRole("button",{name:"Commencer un entraînement"}))
 expect(start).toHaveBeenCalledTimes(1)
 fireEvent.click(screen.getByRole("button",{name:"Voir les résultats"}))
 expect(history).toHaveBeenCalledTimes(1)
})

test("student without completed quiz has a useful empty state",async()=>{
 fakeFetch.mockImplementation(()=>response({history:[]}))
 render(<StudentTrainingShortcut token="token-test" onStart={jest.fn()} onHistory={jest.fn()}/>)
 await screen.findByText(/Votre premier résultat apparaîtra ici/)
 expect(screen.queryByRole("button",{name:"Voir les résultats"})).not.toBeInTheDocument()
})

test("student statistics failure does not hide the training shortcut",async()=>{
 fakeFetch.mockRejectedValue(Error("offline"))
 render(<StudentTrainingShortcut token="token-test" onStart={jest.fn()} onHistory={jest.fn()}/>)
 await waitFor(()=>expect(screen.getByText("Résultat indisponible pour le moment.")).toBeInTheDocument())
 expect(screen.getByRole("button",{name:"Commencer un entraînement"})).toBeEnabled()
})
