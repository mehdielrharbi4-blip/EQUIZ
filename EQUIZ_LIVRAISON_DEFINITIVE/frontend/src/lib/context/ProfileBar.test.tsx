import { fireEvent, render, screen } from "@testing-library/react"
import { ProfileBar } from "./ProfileBar"
import { LanguageProvider } from "./LanguageProvider"
import type { UserMeResponse } from "@/lib/api/auth-contract"

const user:UserMeResponse={id:"22222222-2222-4222-8222-222222222222",nom:"Example",prenom:"Test",email:"test@example.com",role:"STUDENT",statut:"ACTIF",langue_interface:"FR",theme_interface:"CLAIR",aal:"aal1"}
const mock=jest.fn()
const previousFetch=global.fetch
beforeEach(()=>{localStorage.clear();mock.mockReset();global.fetch=mock})
afterEach(()=>{global.fetch=previousFetch})
function show(profile=user){return render(<LanguageProvider initialLocale="fr"><ProfileBar user={profile} token="test-token"/></LanguageProvider>)}
test("shows confirmed profile and actual cohort, independent of login",async()=>{
  mock.mockResolvedValue({ok:true,json:async()=>({promotions:[{id:"p1",cursus:"EMINES",niveau:"1A",annee:2026,annee_diplomation:2029,archivee:false}]})})
  show()
  fireEvent.click(screen.getByText("Test Example"))
  expect(await screen.findByText("EMINES · 1A · 2026/2027")).toBeInTheDocument()
  expect(screen.getByText(user.email)).toBeInTheDocument()
  expect(screen.getByText(user.id)).toBeInTheDocument()
  expect(mock).toHaveBeenCalledWith(expect.stringContaining("/academics/me/promotions/"),expect.objectContaining({headers:{Authorization:"Bearer test-token"},cache:"no-store"}))
})
test("promotion failure preserves profile and permits retry",async()=>{
  mock.mockResolvedValueOnce({ok:false}).mockResolvedValueOnce({ok:true,json:async()=>({promotions:[]})})
  show()
  fireEvent.click(screen.getByText("Test Example"))
  await screen.findByText("Promotions indisponibles",{exact:false})
  expect(screen.getByText("Test Example")).toBeInTheDocument()
  fireEvent.click(screen.getByRole("button",{name:"Réessayer"}))
  expect(await screen.findByText("Aucune promotion attribuée")).toBeInTheDocument()
})
test("administrator does not request cohorts",()=>{
  show({...user,role:"ADMIN"})
  expect(screen.getByText("Test Example")).toBeInTheDocument()
  expect(mock).not.toHaveBeenCalled()
})
