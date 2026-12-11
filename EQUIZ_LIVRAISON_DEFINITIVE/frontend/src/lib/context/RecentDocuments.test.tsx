import { render,screen } from "@testing-library/react"
import { RecentDocuments } from "./RecentDocuments"
import { LanguageProvider } from "./LanguageProvider"
const row={id:"12345678-1234-4234-8234-123456789abc",nom:"MMC.pdf",taille:42,extraction:"PRET",analysis:{state:"READY",saved_passages:0},module:"MMC",chapter:"Séance 1",created_at:"2026-12-07T13:00:00Z"}
const mock=jest.fn()
beforeEach(()=>{localStorage.clear();mock.mockReset();global.fetch=mock})
function show(){return render(<LanguageProvider><RecentDocuments token="test-token"/></LanguageProvider>)}
test("recent history displays real location and three states",async()=>{
 mock.mockResolvedValue({ok:true,json:async()=>({results:[row]})})
 show();await screen.findByText("MMC.pdf")
 for(const text of ["Déposé","Complète","Analyse terminée","Séance 1"])expect(screen.getByText(text)).toBeInTheDocument()
 expect(mock).toHaveBeenCalledWith(expect.stringContaining("/teacher/documents/recent/"),expect.objectContaining({headers:{Authorization:"Bearer test-token"}}))
})
test("empty history is not a fake list",async()=>{
 mock.mockResolvedValue({ok:true,json:async()=>({results:[]})});show();await screen.findByText("Aucun dépôt récent.")
})
test("invalid results are not presented as a successful upload",async()=>{
 mock.mockResolvedValue({ok:true,json:async()=>({results:[{...row,analysis:undefined}]})});show();await screen.findByRole("alert");expect(screen.queryByText("MMC.pdf")).not.toBeInTheDocument()
})


test("recent teacher documents show only the reserve summary",async()=>{
 mock.mockResolvedValue({ok:true,json:async()=>({results:[{...row,reserve:{state:"QUOTA_WAIT",validated_count:3,ready:false,replenishment_pending:true,retry_at:"2026-12-12T09:00:00Z"}}]})})
 show();await screen.findByText("Attente de quota");expect(screen.getByText("3")).toBeInTheDocument()
})

test("dashboard uses API summary, not five-row sample",async()=>{
 mock.mockResolvedValue({ok:true,json:async()=>({results:[row],summary:{modules:2,chapters:6,documents:17,published_assignments:3}})})
 show();await screen.findByText("Modules actifs");expect(screen.getByText("17")).toBeInTheDocument();expect(screen.getByText("Devoirs publiés")).toBeInTheDocument()
})


test("initial loading and empty state share the same complete recent-documents card",async()=>{
 let resolve!:(value:unknown)=>void;
 mock.mockImplementation(()=>new Promise(r=>{resolve=r}));
 show();
 const header=screen.getByRole("heading",{name:"Derniers documents déposés"});
 const card=header.closest(".eq-recent-card");
 expect(card).toContainElement(screen.getByRole("status"));
 resolve({ok:true,json:async()=>({results:[]})});
 expect(card).toContainElement(await screen.findByText("Aucun dépôt récent."));
})
