import {getJob, startGeneration, type Difficulty, type Draft} from "./rag-api"

type GenerateOneQuestionArgs = {
  token: string
  moduleId: string
  chapterId: string
  difficulty: Difficulty
  orientation: string
}

export async function generateOneQuestion(args: GenerateOneQuestionArgs): Promise<Draft> {
  const started = await startGeneration(
    args.token,
    args.moduleId,
    args.chapterId,
    {
      count: 1,
      difficulty: args.difficulty,
      orientation: args.orientation,
      language: "fr",
    },
  )

  const deadline = Date.now() + 6 * 60 * 1000
  while (Date.now() < deadline) {
    const job = await getJob(args.token, started.job_id)

    // Attendre la fin réelle du job avant d'en démarrer un autre :
    // le backend n'autorise qu'une génération active par enseignant.
    if (job.status === "DONE") {
      if (job.drafts.length > 0) return job.drafts[0]
      throw new Error(job.warnings[0] || job.error || "La génération s'est terminée sans question.")
    }

    if (job.status === "FAILED" || job.status === "CANCELLED") {
      throw new Error(job.error || job.warnings[0] || "La génération de cette question a échoué.")
    }

    await new Promise(resolve => setTimeout(resolve, 1200))
  }

  throw new Error("Délai dépassé pendant la génération. Vous pouvez relancer uniquement cette question.")
}