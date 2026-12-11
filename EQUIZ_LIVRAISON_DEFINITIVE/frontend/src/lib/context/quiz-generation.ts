import type { AttemptTicket } from "./QuizAttempts"

export const generationCopy = {
  fr: {
    reserveBuilding: "Les questions demandées sont encore en préparation. Les questions déjà créées sont conservées ; réessayez dans un instant.",
    quotaMinute: "Limite par minute atteinte malgré la régulation. Réessayez après le délai indiqué.",
    quotaDaily: "Quota journalier IA épuisé. Réessayez après son renouvellement.",
    quotaSize: "Une requête dépasse le budget autorisé par le service IA. Le moteur doit réduire sa taille.",
    busyOther: "Une génération de votre compte est déjà en cours. Réessayez après sa fin.",
    capacity: "Le moteur IA est occupé par plusieurs étudiants. Réessayez après le délai indiqué.",
    elapsed: "Temps écoulé",
    waitQuota: "Les questions de votre configuration sont préparées en priorité. Cela peut prendre quelques minutes.",
    seconds: "secondes",

    title: "Génération du quiz",
    review: "Une justification valide manque dans les questions produites.",
    missing: "Ouvrez un nouveau quiz depuis sa configuration. Une tentative interrompue ne peut pas être reprise.",
    auth: "Votre session a expiré. Reconnectez-vous à E-QUIZ.",
    selection: "La sélection a changé ou un document est encore en cours de traitement. Revenez à la configuration.",
    retry: "Réessayer",
    history: "Voir mon historique",
    close: "Retour à la configuration",
    dashboard: "Retour au tableau de bord",
    opened: "Ouverture du quiz…",
    blocked: "Impossible d’ouvrir la page du quiz. Vérifiez que le stockage de session est disponible.",
    language: "La langue du quiz ne correspondait pas à celle sélectionnée. Réessayez.",
    cardinality: "Le nombre de bonnes réponses proposé ne correspondait pas au format choisi.",
    duplicate: "Une question répétait une question déjà proposée. Essayez une autre sélection de passages.",
    choices: "Deux choix proposés étaient identiques.",
    reference: "Une question renvoyait à un passage introuvable.",
    length: "Le moteur a renvoyé un nombre incomplet de questions ou de vérifications.",
    wait: "L’IA prépare les questions à partir des passages du cours.",

    start: "Générer mon quiz", busy: "Génération de votre quiz…",
    provider: "Le service IA a refusé la requête ou retourné un format incomplet. Réessayez.",
    grounding: "Certaines réponses n’ont pas pu être confirmées dans le cours. Essayez d’autres pages.",
    source: "Les passages sélectionnés ne permettent pas de justifier toutes les réponses. Choisissez d’autres sources.",
    unavailable: "Le moteur IA est indisponible. Réessayez une fois le modèle accessible.",
    quota: "Quota IA temporairement atteint. Réessayez plus tard. Aucune tentative n’a été créée.",
    invalid: "Les questions proposées n’ont pas passé les contrôles. Vous pouvez relancer la génération.",
    uncertain: "La réponse du serveur n’est pas arrivée. Vérifiez l’historique avant de relancer.",
  },
  en: {
    reserveBuilding: "Your quiz is taking longer to prepare than expected. Please try again shortly.",
    quotaMinute: "The per-minute limit was reached despite pacing. Retry after the indicated delay.",
    quotaDaily: "AI daily quota exhausted. Try again after it resets.",
    quotaSize: "A request exceeds the permitted AI budget. The request must be shortened.",
    busyOther: "Your account already has a generation in progress. Try again when it finishes.",
    capacity: "The AI engine is serving several students. Retry after the indicated delay.",
    elapsed: "Elapsed time",
    waitQuota: "The AI engine prepares ten questions. This may take several minutes.",
    seconds: "seconds",

    title: "Quiz generation",
    review: "A valid explanation is missing from the generated questions.",
    missing: "Start a new quiz from the configuration page. Interrupted attempts cannot be resumed.",
    auth: "Your session expired. Sign in to E-QUIZ again.",
    selection: "The selection changed or a document is still being processed. Return to configuration.",
    retry: "Try again",
    history: "Open my history",
    close: "Back to configuration",
    dashboard: "Back to dashboard",
    opened: "Opening your quiz…",
    blocked: "Could not open the quiz page. Check that session storage is available.",
    language: "The quiz did not match the selected language. Try again.",
    cardinality: "The number of correct answers did not match the requested format.",
    duplicate: "An item repeated a previous question. Try other passages.",
    choices: "Two answer choices were identical.",
    reference: "The cited passage could not be found.",
    length: "The AI returned an incomplete set of questions or reviews.",
    wait: "The AI prepares questions from the selected course passages.",

    start: "Generate my quiz", busy: "Generating your quiz…",
    provider: "The AI service rejected the request or returned an incomplete format. Try again.",
    grounding: "Some answers could not be confirmed from the course. Try other pages.",
    source: "The passages do not support every answer. Choose other sources.",
    unavailable: "The AI service is unavailable. Try again when the model is available.",
    quota: "AI quota temporarily reached. Try again later. No attempt was created.",
    invalid: "The questions did not pass validation. You can generate a new set.",
    uncertain: "No reply arrived. Check your history before trying again.",
  },
  ar: {
    reserveBuilding: "يستغرق إعداد الاختبار وقتًا أطول من المتوقع. يرجى المحاولة مجددًا بعد قليل.",
    quotaMinute: "تم بلوغ الحد في الدقيقة رغم تنظيم الطلبات. أعد المحاولة بعد المدة المبينة.",
    quotaDaily: "نفدت الحصة اليومية لخدمة الذكاء الاصطناعي. أعد المحاولة بعد تجديدها.",
    quotaSize: "يتجاوز طلب واحد الحد المسموح به. يجب تقليل حجمه.",
    busyOther: "هناك عملية توليد جارية في حسابك. حاول بعد انتهائها.",
    capacity: "المحرك مشغول بطلبات عدة طلاب. حاول بعد المدة المحددة.",
    elapsed: "الوقت المنقضي",
    waitQuota: "يُعدّ المحرك عشرة أسئلة. قد يستغرق ذلك عدة دقائق.",
    seconds: "ثانية",

    title: "توليد الاختبار",
    review: "لم تُقدّم بعض الأسئلة تعليلًا صالحًا للإجابات الصحيحة.",
    missing: "افتح اختبارًا جديدًا من صفحة الإعداد. لا يمكن استئناف محاولة انقطعت.",
    auth: "انتهت صلاحية الجلسة. سجّل الدخول مجددًا إلى المنصة.",
    selection: "تغيّر الاختيار أو لا تزال وثيقة قيد المعالجة. ارجع إلى الإعداد.",
    retry: "إعادة المحاولة",
    history: "عرض السجل",
    close: "العودة إلى الإعداد",
    dashboard: "العودة إلى لوحة التحكم",
    opened: "جار فتح الاختبار…",
    blocked: "تعذر فتح صفحة الاختبار. تحقق من إتاحة تخزين الجلسة.",
    language: "لغة الاختبار لا تطابق اللغة المختارة. حاول مجددًا.",
    cardinality: "عدد الإجابات الصحيحة لا يطابق الصيغة المطلوبة.",
    duplicate: "تكرر سؤال سابق. جرّب مقاطع أخرى.",
    choices: "تطابق خياران من الأجوبة.",
    reference: "تعذّر العثور على المقطع المشار إليه.",
    length: "لم يُرجع النموذج كل الأسئلة أو المراجعات المطلوبة.",
    wait: "يُعدّ الذكاء الاصطناعي الأسئلة اعتمادًا على مقاطع الدرس.",

    start: "توليد اختباري", busy: "جار توليد اختبارك…",
    provider: "رفضت خدمة الذكاء الاصطناعي الطلب أو أعادت صيغة غير مكتملة. حاول مرة أخرى.",
    grounding: "تعذر تأكيد بعض الإجابات من الدرس. جرّب صفحات.",
    source: "المقاطع المختارة لا تكفي لتبرير جميع الإجابات. غيّر المصادر.",
    unavailable: "خدمة الذكاء الاصطناعي غير متاحة. حاول مجددًا عند توفر النموذج.",
    quota: "تم بلوغ حد استخدام الذكاء الاصطناعي مؤقتًا. حاول لاحقًا. لم تُنشأ أي محاولة.",
    invalid: "لم تجتز الأسئلة التحقق. يمكنك إعادة التوليد.",
    uncertain: "لم يصل رد الخادم. راجع السجل قبل المحاولة مجددًا.",
  },
} as const

export function generationError(code: unknown, reason?: unknown) {
  if (code === "GENERATOR_INVALID_OUTPUT") {
    switch (reason) {
      case "REVIEW_EXPLANATIONS": return "review"
      case "ANSWER_CARDINALITY": return "cardinality"
      case "DUPLICATE_CHOICES": return "choices"
      case "DUPLICATE_STEM": return "duplicate"
      case "SOURCE_REFERENCE": return "reference"
      case "REVIEW_COUNT":
      case "QUESTION_COUNT": return "length"
    }
  }
  switch (code) {
    case "GENERATOR_RESERVE_BUILDING": return "reserveBuilding"
    case "LANGUAGE_MISMATCH": return "language"
    case "ORIENTATION_MISMATCH": return "invalid"
    case "GENERATION_DUPLICATE": return "duplicate"
    case "DOCUMENT_ANALYSIS_NOT_READY": return "selection"
    case "SOURCES_INSUFFICIENT":
    case "SOURCES_CHANGED":
    return "source"
    case "GROUNDING_UNCONFIRMED": return "grounding"
    case "GENERATOR_PROVIDER_REJECTED":
    case "GENERATOR_TRUNCATED": return "provider"
    case "GENERATOR_UNCONFIGURED":
    case "INDEX_UNAVAILABLE":
    case "GENERATOR_UNAVAILABLE": return "unavailable"
    case "GENERATOR_BUSY": return "busyOther"
    case "GENERATOR_CAPACITY": return "capacity"
    case "GENERATOR_RATE_LIMITED":
      if (reason === "QUOTA_DAILY_REQUESTS" || reason === "QUOTA_DAILY_TOKENS") return "quotaDaily"
      if (reason === "QUOTA_REQUEST_TOO_LARGE") return "quotaSize"
      if (reason === "QUOTA_MINUTE_TOKENS" || reason === "QUOTA_MINUTE_REQUESTS") return "quotaMinute"
      return "quota"
    case "GENERATOR_INVALID_OUTPUT": return "invalid"
    default: return "uncertain"
  }
}

export function isTicket(value: unknown, count: number, format: string): value is AttemptTicket {
  if (!value || typeof value !== "object") return false
  const v = value as Record<string, unknown>
  return typeof v.id === "string" && /^[\da-f-]{36}$/i.test(v.id) &&
    typeof v.lease === "string" && /^[A-Za-z0-9_-]{43}$/.test(v.lease) &&
    typeof v.heartbeat_seconds === "number" && v.heartbeat_seconds > 0 &&
    v.state === "ACTIVE" && v.response_format === format && Array.isArray(v.questions) &&
    [5,10,15,20].includes(count) && ["single","multiple"].includes(format) && v.questions.length === count && v.questions.every(q => q && typeof q === "object" &&
      typeof q.stem === "string" && typeof q.difficulty === "string" &&
      Array.isArray(q.choices) && q.choices.length === 4 && q.choices.every((s: unknown) => typeof s === "string" && s.trim().length > 0) && new Set(q.choices.map((s: string) => s.trim().toLowerCase())).size === 4 &&
      !("correct" in q || "explanations" in q || "source" in q))
}
