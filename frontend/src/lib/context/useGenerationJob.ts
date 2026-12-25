"use client"

import { useCallback, useEffect, useRef, useState } from "react"
import {
  cancelJob,
  getJob,
  isJob,
  startGeneration,
  type GenerateRequest,
  type Job,
} from "./rag-api"

function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === "AbortError"
    || error instanceof Error && error.name === "AbortError"
}

function wait(delay: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    const timer = window.setTimeout(() => {
      signal.removeEventListener("abort", abort)
      resolve()
    }, delay)
    const abort = () => {
      window.clearTimeout(timer)
      reject(new DOMException("La requête a été annulée.", "AbortError"))
    }
    if (signal.aborted) {
      abort()
      return
    }
    signal.addEventListener("abort", abort, { once: true })
  })
}

export function useGenerationJob(token: string): {
  job: Job | null
  busy: boolean
  error: string | null
  start(req: GenerateRequest): Promise<void>
  cancel(): Promise<void>
  reset(): void
} {
  const [job, setJob] = useState<Job | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const controllerRef = useRef<AbortController | null>(null)
  const jobIdRef = useRef<string | null>(null)
  const mountedRef = useRef(true)

  useEffect(() => {
    mountedRef.current = true
    return () => {
      mountedRef.current = false
      controllerRef.current?.abort()
      controllerRef.current = null
    }
  }, [])

  const reset = useCallback(() => {
    controllerRef.current?.abort()
    controllerRef.current = null
    jobIdRef.current = null
    if (mountedRef.current) {
      setJob(null)
      setBusy(false)
      setError(null)
    }
  }, [])

  const start = useCallback(async (request: GenerateRequest) => {
    controllerRef.current?.abort()
    const controller = new AbortController()
    controllerRef.current = controller
    jobIdRef.current = null
    if (mountedRef.current) {
      setBusy(true)
      setError(null)
      setJob(null)
    }

    const { module_id: moduleId, chapter_id: chapterId, ...body } = request
    try {
      const started = await startGeneration(token, moduleId, chapterId, body, controller.signal)
      jobIdRef.current = started.job_id
      let delay = 1500

      while (!controller.signal.aborted) {
        await wait(delay, controller.signal)
        const current = await getJob(token, started.job_id, controller.signal)
        if (!isJob(current)) throw Error("Réponse serveur invalide (job de génération).")
        if (mountedRef.current) setJob(current)
        if (current.status === "DONE" || current.status === "FAILED" || current.status === "CANCELLED") break
        delay = 3000
      }
    } catch (caught) {
      if (!isAbortError(caught) && mountedRef.current) {
        setError(caught instanceof Error ? caught.message : "Impossible de suivre la génération.")
      }
    } finally {
      if (mountedRef.current && controllerRef.current === controller) {
        controllerRef.current = null
        setBusy(false)
      }
    }
  }, [token])

  const cancel = useCallback(async () => {
    const id = jobIdRef.current
    if (!id) {
      controllerRef.current?.abort()
      if (mountedRef.current) setBusy(false)
      return
    }
    const cancelController = new AbortController()
    try {
      await cancelJob(token, id, cancelController.signal)
      controllerRef.current?.abort()
      if (mountedRef.current && job) setJob({ ...job, status: "CANCELLED" })
    } catch (caught) {
      if (mountedRef.current) setError(caught instanceof Error ? caught.message : "Impossible d’annuler la génération.")
    } finally {
      if (mountedRef.current) setBusy(false)
      jobIdRef.current = null
      controllerRef.current = null
    }
  }, [job, token])

  return { job, busy, error, start, cancel, reset }
}
