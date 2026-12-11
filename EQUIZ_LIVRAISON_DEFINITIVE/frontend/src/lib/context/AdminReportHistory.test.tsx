import {fireEvent,render,screen,waitFor} from "@testing-library/react"
import {ReportsPanel} from "./StatisticsReports"
import {LanguageProvider} from "./LanguageProvider"
const fetchMock=jest.fn()
beforeEach(()=>{localStorage.clear();fetchMock.mockReset();global.fetch=fetchMock})
test("closed reports are retained in history and are read-only",async()=>{
  const base={id:"r1",reason:"TECHNICAL",comment:"Connexion lente",admin_comment:"Corrigé",created_at:"2026-12-11T12:00:00Z",module:null,question_index:null}
  fetchMock.mockImplementation((url:string)=>Promise.resolve({ok:true,json:async()=>({has_next:false,counts:{NEW:1,RESOLVED:1},results:url.includes("HISTORY")?[{...base,status:"RESOLVED",resolved_at:"2026-12-11T13:00:00Z"}]:[{...base,id:"r2",status:"NEW",comment:"Problème actif",resolved_at:null}]})}))
  render(<LanguageProvider><ReportsPanel token="test-token" role="ADMIN"/></LanguageProvider>)
  await screen.findByText("Problème actif")
  expect(screen.getByRole("button",{name:"Enregistrer"})).toBeInTheDocument()
  fireEvent.click(screen.getByRole("button",{name:"Historique"}))
  await screen.findByText("Connexion lente")
  expect(screen.getByText("Signalement clôturé — lecture seule")).toBeInTheDocument()
  expect(screen.queryByRole("button",{name:"Enregistrer"})).not.toBeInTheDocument()
  expect(screen.queryByText("Problème actif")).not.toBeInTheDocument()
  await waitFor(()=>expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining("status=HISTORY"),expect.anything()))
})
