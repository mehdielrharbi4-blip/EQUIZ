import {fireEvent,render,screen,waitFor} from "@testing-library/react"
import {StudentReportForm} from "./StatisticsReports"
import {LanguageProvider} from "./LanguageProvider"
const fetchMock=jest.fn()
beforeEach(()=>{fetchMock.mockReset();global.fetch=fetchMock;fetchMock.mockImplementation((url:string)=>Promise.resolve({ok:true,json:async()=>url.includes("student/modules/")?{results:[{id:"m1",titre:"Maths"}],has_next:false}:{id:"r1"}}))})
test("general pedagogical report requires a module and sends it to the backend",async()=>{
 const saved=jest.fn();render(<LanguageProvider initialLocale="fr"><StudentReportForm token="test" onSaved={saved}/></LanguageProvider>)
 fireEvent.change(screen.getByLabelText("Type de problème"),{target:{value:"PEDAGOGICAL"}})
 await screen.findByRole("option",{name:"Maths"});fireEvent.change(screen.getByLabelText("Description"),{target:{value:"Questions répétitives"}})
 expect(screen.getByRole("button",{name:"Envoyer"})).toBeDisabled()
 fireEvent.change(screen.getByLabelText("Module"),{target:{value:"m1"}});fireEvent.click(screen.getByRole("button",{name:"Envoyer"}))
 await waitFor(()=>expect(saved).toHaveBeenCalledTimes(1));const call=fetchMock.mock.calls.find(([,init])=>init.method==="POST");expect(JSON.parse(call[1].body)).toEqual({reason:"PEDAGOGICAL",module_id:"m1",comment:"Questions répétitives"})
})
test("technical report needs no module",async()=>{
 const saved=jest.fn();render(<LanguageProvider initialLocale="fr"><StudentReportForm token="test" onSaved={saved}/></LanguageProvider>)
 fireEvent.change(screen.getByLabelText("Description"),{target:{value:"Erreur"}});fireEvent.click(screen.getByRole("button",{name:"Envoyer"}));await waitFor(()=>expect(saved).toHaveBeenCalledTimes(1));expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({reason:"TECHNICAL",comment:"Erreur"})
})
