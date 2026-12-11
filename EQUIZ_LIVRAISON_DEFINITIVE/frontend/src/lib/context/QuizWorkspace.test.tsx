import { StrictMode } from 'react'
import { render,screen,fireEvent,waitFor,cleanup,act } from '@testing-library/react'
import { LanguageProvider } from './LanguageProvider'
import { QuizWorkspace } from './QuizWorkspace'
import { Generation } from './QuizSession'
import { openQuiz,type QuizConfig } from './quiz-launch'
import { displayChoices } from './QuizAttempts'
const mockPush=jest.fn(),mockReplace=jest.fn(),mockFetch=jest.fn()
jest.mock('next/navigation',()=>({useRouter:()=>({push:mockPush,replace:mockReplace})}))
const m='12345678-1234-4234-8234-123456789abc',c='22345678-1234-4234-8234-123456789abc',d='32345678-1234-4234-8234-123456789abc'
const config:QuizConfig={response_format:'single',module:m,chapters:[c],documents:[d],difficulty:'medium',count:10,language:'fr'}
const options={module:m,chapters:[{id:c,titre:'Intégration',documents:[{id:d,nom:'cours.pdf',extraction:'PRET',analysis_ready:true,analysis_state:'READY'}]}]}
const ticket={id:m,lease:'L'.repeat(43),heartbeat_seconds:20,state:'ACTIVE',response_format:'single',questions:Array.from({length:10},(_,i)=>({stem:`Question serveur ${i}`,choices:['Un','Deux','Trois','Quatre'],difficulty:'medium'}))}
const response=(body:unknown,status=200)=>Promise.resolve({ok:status<400,status,json:async()=>body})
let serial=0
beforeEach(()=>{localStorage.clear();sessionStorage.clear();mockFetch.mockReset();mockPush.mockReset();mockReplace.mockReset();global.fetch=mockFetch;serial++})
afterEach(()=>{cleanup();jest.useRealTimers();jest.restoreAllMocks()})
function launch(){let url='';openQuiz(`student-${serial}`,config,p=>{url=p});return url.split('=')[1]}

test('configuration retains pedagogical orientations and difficulty',async()=>{
 mockFetch.mockImplementation((url:string)=>url.includes('/options/')?response(options):response({results:[{id:m,titre:'Mathématiques',code:'MATH',icone:''}],page:1,has_next:false}))
 localStorage.setItem('equiz_lang','ar')
 render(<LanguageProvider><QuizWorkspace owner='student' token='test-token'/></LanguageProvider>)
 fireEvent.click(await screen.findByRole('button',{name:/Mathématiques/}))
 expect(screen.queryByText('MATH')).not.toBeInTheDocument()
 fireEvent.click(await screen.findByRole('checkbox',{name:/cours.pdf/}))
 expect(screen.getByRole('button',{name:/Connaissances et concepts/})).toHaveAttribute('aria-pressed','true')
 expect(screen.queryByRole('button',{name:/Réponses multiples/})).not.toBeInTheDocument()
 expect(screen.getByRole('checkbox',{name:/cours.pdf/})).toBeChecked()
 expect(screen.getByRole('button',{name:/Intermédiaire/})).toHaveAttribute('aria-pressed','true')
 fireEvent.click(screen.getByRole('button',{name:'Générer mon quiz'}))
 await waitFor(()=>expect(mockPush).toHaveBeenCalledTimes(1))
 expect(JSON.parse(sessionStorage.getItem('equiz.pending-quiz.v1')!).config).toEqual({...config,orientations:['knowledge']})
})

test('ready result is claimed once in Strict Mode and renders four options',async()=>{
 const id=launch()
 mockFetch.mockImplementation((url:string)=>url.endsWith('/claim/')?response(ticket,201):url.includes('/generation/')?response({state:'ready'},202):response({state:'CANCELLED'}))
 render(<StrictMode><LanguageProvider><Generation owner={`student-${serial}`} token='test-token' launch={id}/></LanguageProvider></StrictMode>)
 await screen.findByText('Question serveur 0')
 expect(screen.getAllByRole('radio')).toHaveLength(4)
 expect(screen.getByRole('progressbar')).toHaveAttribute('aria-valuemax','10')
 expect(mockFetch.mock.calls.filter(([url])=>url.endsWith('/claim/'))).toHaveLength(1)
})

test('direct URL cannot create an attempt without saved selection',async()=>{
 render(<LanguageProvider><Generation owner={`student-${serial}`} token='test-token' launch={'a'.repeat(32)}/></LanguageProvider>)
 await screen.findByText(/Ouvrez un nouveau quiz/)
 expect(mockFetch).not.toHaveBeenCalled()
})

test('cancellation stops the running job without claiming it',async()=>{
 jest.useFakeTimers();jest.spyOn(window,'confirm').mockReturnValue(true)
 const id=launch()
 mockFetch.mockImplementation((url:string)=>url.endsWith('/cancel/')?response({state:'cancelled'}):response({state:'running'},202))
 render(<LanguageProvider><Generation owner={`student-${serial}`} token='test-token' launch={id}/></LanguageProvider>)
 await act(async()=>{await jest.advanceTimersByTimeAsync(10)})
 fireEvent.click(screen.getByRole('button',{name:'Arrêter la génération'}))
 await act(async()=>{await jest.advanceTimersByTimeAsync(5000)})
 expect(screen.getByText('Génération arrêtée')).toBeInTheDocument()
 expect(mockFetch.mock.calls.some(([url])=>url.endsWith('/claim/'))).toBe(false)
})

test('foreign quiz languages are refused before navigation',()=>{
 expect(openQuiz('s',{...config,language:'en'},jest.fn())).toBe(false)
 expect(openQuiz('s',{...config,language:'ar'},jest.fn())).toBe(false)
})

test('legacy option labels are removed only for a complete sequence',()=>{
 expect(displayChoices(['A. Un','B. Deux','C. Trois'])).toEqual(['Un','Deux','Trois'])
 expect(displayChoices(['A vector','B field','C constant'])).toEqual(['A vector','B field','C constant'])
})

test('shuffled old prefixes do not change choice positions',()=>{
 expect(displayChoices(['D : Quatre','B : Deux','A : Un','C : Trois'])).toEqual(['Quatre','Deux','Un','Trois'])
 expect(displayChoices(['A. Un','B. Deux','B. Trois','D. Quatre'])).toEqual(['A. Un','B. Deux','B. Trois','D. Quatre'])
})
