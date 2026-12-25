import { act, renderHook } from "@testing-library/react"
import { cancelJob, getJob, startGeneration } from "./rag-api"
import { useGenerationJob } from "./useGenerationJob"

jest.mock("./rag-api", () => ({
  cancelJob: jest.fn(),
  getJob: jest.fn(),
  isJob: (value: unknown) => Boolean(value),
  startGeneration: jest.fn(),
}))

const startGenerationMock = jest.mocked(startGeneration)
const getJobMock = jest.mocked(getJob)
const cancelJobMock = jest.mocked(cancelJob)

beforeEach(() => {
  jest.useFakeTimers()
  jest.clearAllMocks()
})

afterEach(() => {
  jest.useRealTimers()
})

test("démarre un job puis le sonde après 1,5 seconde jusqu’à DONE", async () => {
  startGenerationMock.mockResolvedValue({ job_id: "job-1", status: "QUEUED", queue_position: 0 })
  getJobMock.mockResolvedValue({
    id: "job-1",
    status: "DONE",
    model: "qwen3.5:4b",
    progress: { requested: 1, done: 1, failed: 0 },
    drafts: [],
    warnings: [],
    error: null,
  })
  const { result } = renderHook(() => useGenerationJob("token"))
  let promise: Promise<void> | undefined

  await act(async () => {
    promise = result.current.start({
      module_id: "module-1",
      chapter_id: "chapter-1",
      count: 1,
      difficulty: "medium",
      orientation: "knowledge",
    })
    await Promise.resolve()
  })
  expect(startGenerationMock).toHaveBeenCalledWith("token", "module-1", "chapter-1", {
    count: 1,
    difficulty: "medium",
    orientation: "knowledge",
  }, expect.any(AbortSignal))

  await act(async () => {
    await jest.advanceTimersByTimeAsync(1500)
    await promise
  })
  expect(getJobMock).toHaveBeenCalledWith("token", "job-1", expect.any(AbortSignal))
  expect(result.current.job?.status).toBe("DONE")
  expect(result.current.busy).toBe(false)
})

test("annule le job courant et arrête le polling", async () => {
  startGenerationMock.mockResolvedValue({ job_id: "job-2", status: "QUEUED", queue_position: 0 })
  cancelJobMock.mockResolvedValue(undefined)
  const { result } = renderHook(() => useGenerationJob("token"))

  await act(async () => {
    void result.current.start({
      module_id: "module-1",
      chapter_id: "chapter-1",
      count: 2,
      difficulty: "easy",
      orientation: "analysis",
    })
    await Promise.resolve()
  })
  await act(async () => {
    await result.current.cancel()
  })
  expect(cancelJobMock).toHaveBeenCalledWith("token", "job-2", expect.any(AbortSignal))
  expect(result.current.busy).toBe(false)
})
