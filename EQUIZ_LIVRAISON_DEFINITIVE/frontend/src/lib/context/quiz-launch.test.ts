import { openQuiz, consumeLaunch, type QuizConfig } from "./quiz-launch"
const config: QuizConfig = {response_format:"single",module:"m",chapters:["c"],documents:["d"],difficulty:"medium",count:10,language:"fr"}
beforeEach(()=>sessionStorage.clear())
test("two consecutive quizzes have distinct launch IDs; old page cannot consume the new request",()=>{
 const navigate=jest.fn()
 expect(openQuiz("student",config,navigate)).toBe(true)
 const first=navigate.mock.calls[0][0].split("=")[1]
 expect(consumeLaunch("student",first)).toEqual(config)
 expect(consumeLaunch("student",first)).toBeNull()
 expect(openQuiz("student",config,navigate)).toBe(true)
 const second=navigate.mock.calls[1][0].split("=")[1]
 expect(second).not.toBe(first)
 expect(consumeLaunch("student",first)).toBeNull()
 expect(consumeLaunch("student",second)).toEqual(config)
 expect(consumeLaunch("student",second)).toBeNull()
})

test.each([7,30])("rejects obsolete count %i before navigating",count=>{
 const navigate=jest.fn()
 expect(openQuiz("student",{...config,count},navigate)).toBe(false)
 expect(navigate).not.toHaveBeenCalled()
})

test("rejects obsolete multiple answers and preserves mixed orientations",()=>{
 const navigate=jest.fn()
 expect(openQuiz("student",{...config,response_format:"multiple"} as unknown as QuizConfig,navigate)).toBe(false)
 expect(navigate).not.toHaveBeenCalled()
 const mixed={...config,difficulty:"hard",orientations:["analysis","calculation"]}
 expect(openQuiz("student",mixed,navigate)).toBe(true)
 expect(consumeLaunch("student",navigate.mock.calls[0][0].split("=")[1])).toEqual(mixed)
 expect(navigate).toHaveBeenCalledTimes(1)
})
