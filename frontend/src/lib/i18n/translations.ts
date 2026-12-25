export type Locale = "fr" | "en" | "ar"

export const locales: Locale[] = ["fr"]
export const defaultLocale: Locale = "fr"

export const localeNames: Record<Locale, string> = {
  fr: "Français",
  en: "English",
  ar: "العربية",
}

export const localeDirections: Record<Locale, "ltr" | "rtl"> = {
  fr: "ltr",
  en: "ltr",
  ar: "rtl",
}

export type TranslationKey =
  // Auth
  | "auth.sign_in"
  | "auth.secure_sign_in"
  | "auth.email"
  | "auth.password"
  | "auth.signing_in"
  | "auth.invalid_credentials"
  | "auth.account_locked"
  | "auth.logout"
  | "auth.logging_out"
  | "auth.session_expired"
  | "auth.network_error"
  | "auth.server_error"
  // Roles
  | "role.student"
  | "role.teacher"
  | "role.admin"
  // Navigation
  | "nav.dashboard"
  | "nav.profile"
  | "nav.settings"
  | "nav.logout"
  // Common
  | "common.loading"
  | "common.error"
  | "common.success"
  | "common.cancel"
  | "common.confirm"
  | "common.save"
  | "common.delete"
  | "common.edit"
  | "common.back"
  | "common.next"
  | "common.previous"
  | "common.close"
  | "common.search"
  | "common.filter"
  | "common.clear"
  | "common.required"
  | "common.optional"
  | "common.retry"
  // Theme
  | "theme.light"
  | "theme.dark"
  | "theme.system"
  | "theme.toggle"
  // Language
  | "language.select"
  | "language.changed"
  // Errors
  | "error.unauthorized"
  | "error.forbidden"
  | "error.not_found"
  | "error.server_error"
  | "error.network_error"
  | "error.unknown"
  // Profile
  | "profile.title"
  | "profile.personal_info"
  | "profile.security"
  | "profile.preferences"
  | "profile.language"
  | "profile.theme"
  // Notifications
  | "notification.success"
  | "notification.error"
  | "notification.warning"
  | "notification.info"

  | "ui.role_select"
  | "ui.show_password"
  | "ui.hide_password"
  | "ui.login_footer"
  | "ui.pending"
  | "ui.not_ready"
  | "ui.session_changed"
  | "ui.recheck"
  | "ui.route_error"
  | "ui.home"
  | "ui.admin_title"
  | "ui.teacher_title"
  | "ui.student_title"
  | "ui.admin_users"
  | "ui.admin_promotions"
  | "ui.admin_modules"
  | "ui.admin_security"
  | "ui.teacher_modules"
  | "ui.teacher_documents"
  | "ui.teacher_chapters"
  | "ui.teacher_types"
  | "ui.teacher_progress"
  | "ui.student_courses"
  | "ui.statistics"
  | "ui.reports"
  | "ui.student_history"
  | "ui.student_configure_quiz"
  | "ui.student_generate"
  | "ui.student_corrections"
  | "ui.student_progress"
  | "ui.local_preferences"

const translations: Record<Locale, Record<TranslationKey, string>> = {
  fr: {
    "ui.role_select": "Choisir un espace",
    "ui.show_password": "Afficher le mot de passe",
    "ui.hide_password": "Masquer le mot de passe",
    "ui.login_footer": "E-QUIZ — Plateforme d’apprentissage",
    "ui.pending": "Fonctionnalités à venir",
    "ui.not_ready": "Non disponible à cette étape",
    "ui.session_changed": "Session non confirmée ou modifiée.",
    "ui.recheck": "Vérifier de nouveau",
    "ui.route_error": "Impossible de charger cette page.",
    "ui.home": "Accueil",
    "ui.admin_title": "Espace administrateur",
    "ui.teacher_title": "Espace enseignant",
    "ui.student_title": "Espace étudiant",
    "ui.admin_users": "Gestion des utilisateurs",
    "ui.admin_promotions": "Gestion des promotions",
    "ui.admin_modules": "Administration des modules",
    "ui.admin_security": "Sécurité et audit",
    "ui.teacher_modules": "Mes modules",
    "ui.teacher_documents": "Documents PDF",
    "ui.teacher_chapters": "Chapitres",
    "ui.teacher_types": "Types de questions autorisés",
    "ui.teacher_progress": "Suivi pédagogique",
    "ui.student_courses": "Mes modules",
    "ui.statistics": "Statistiques",
    "ui.reports": "Signalements",
    "ui.student_history": "Historique des quiz",
    "ui.student_configure_quiz": "Configurer un quiz",
    "ui.student_generate": "Générer un quiz",
    "ui.student_corrections": "Mes corrections",
    "ui.student_progress": "Ma progression",
    "ui.local_preferences": "Préférences de ce navigateur",
    // Auth
    "auth.sign_in": "Connexion à E-QUIZ",
    "auth.secure_sign_in": "Se connecter →",
    "auth.email": "Email institutionnel",
    "auth.password": "Mot de passe",
    "auth.signing_in": "Connexion en cours...",
    "auth.invalid_credentials": "Adresse e-mail institutionnelle ou mot de passe incorrect.",
    "auth.account_locked": "Compte temporairement verrouillé suite à plusieurs échecs. Veuillez réinitialiser votre mot de passe.",
    "auth.logout": "Déconnexion",
    "auth.logging_out": "Déconnexion en cours...",
    "auth.session_expired": "Votre session a expiré. Veuillez vous reconnecter.",
    "auth.network_error": "Erreur de connexion. Vérifiez votre connexion internet.",
    "auth.server_error": "Erreur serveur. Veuillez réessayer plus tard.",
    // Roles
    "role.student": "Étudiant",
    "role.teacher": "Enseignant",
    "role.admin": "Administrateur",
    // Navigation
    "nav.dashboard": "Tableau de bord",
    "nav.profile": "Profil",
    "nav.settings": "Paramètres",
    "nav.logout": "Déconnexion",
    // Common
    "common.loading": "Chargement...",
    "common.error": "Erreur",
    "common.success": "Succès",
    "common.cancel": "Annuler",
    "common.confirm": "Confirmer",
    "common.save": "Enregistrer",
    "common.delete": "Supprimer",
    "common.edit": "Modifier",
    "common.back": "Retour",
    "common.next": "Suivant",
    "common.previous": "Précédent",
    "common.close": "Fermer",
    "common.search": "Rechercher",
    "common.filter": "Filtrer",
    "common.clear": "Effacer",
    "common.required": "Requis",
    "common.optional": "Optionnel",
    "common.retry": "Réessayer",
    // Theme
    "theme.light": "Clair",
    "theme.dark": "Sombre",
    "theme.system": "Système",
    "theme.toggle": "Basculer le thème",
    // Language
    "language.select": "Sélectionner la langue",
    "language.changed": "Langue changée",
    // Errors
    "error.unauthorized": "Non autorisé",
    "error.forbidden": "Accès interdit",
    "error.not_found": "Non trouvé",
    "error.server_error": "Erreur serveur",
    "error.network_error": "Erreur réseau",
    "error.unknown": "Erreur inconnue",
    // Profile
    "profile.title": "Mon profil",
    "profile.personal_info": "Informations personnelles",
    "profile.security": "Sécurité",
    "profile.preferences": "Préférences",
    "profile.language": "Langue",
    "profile.theme": "Thème",
    // Notifications
    "notification.success": "Succès",
    "notification.error": "Erreur",
    "notification.warning": "Attention",
    "notification.info": "Information",
  },
  en: {
    "ui.role_select": "Choose an area",
    "ui.show_password": "Show password",
    "ui.hide_password": "Hide password",
    "ui.login_footer": "E-QUIZ — Learning platform",
    "ui.pending": "Features coming later",
    "ui.not_ready": "Not available at this stage",
    "ui.session_changed": "Session unconfirmed or changed.",
    "ui.recheck": "Check again",
    "ui.route_error": "Unable to load this page.",
    "ui.home": "Home",
    "ui.admin_title": "Administrator area",
    "ui.teacher_title": "Teacher area",
    "ui.student_title": "Student area",
    "ui.admin_users": "User management",
    "ui.admin_promotions": "Cohort management",
    "ui.admin_modules": "Module administration",
    "ui.admin_security": "Security and audit",
    "ui.teacher_modules": "My modules",
    "ui.teacher_documents": "PDF documents",
    "ui.teacher_chapters": "Chapters",
    "ui.teacher_types": "Allowed question types",
    "ui.teacher_progress": "Learning progress monitoring",
    "ui.student_courses": "My modules",
    "ui.statistics": "Statistics",
    "ui.reports": "Reports",
    "ui.student_history": "Quiz history",
    "ui.student_configure_quiz": "Configure a quiz",
    "ui.student_generate": "Generate a quiz",
    "ui.student_corrections": "My corrections",
    "ui.student_progress": "My progress",
    "ui.local_preferences": "Browser preferences",
    // Auth
    "auth.sign_in": "Sign in to E-QUIZ",
    "auth.secure_sign_in": "Secure Sign In →",
    "auth.email": "Institutional Email",
    "auth.password": "Password",
    "auth.signing_in": "Signing in...",
    "auth.invalid_credentials": "Incorrect institutional email or password.",
    "auth.account_locked": "Account temporarily locked due to multiple failed attempts. Please reset your password.",
    "auth.logout": "Logout",
    "auth.logging_out": "Logging out...",
    "auth.session_expired": "Your session has expired. Please sign in again.",
    "auth.network_error": "Connection error. Please check your internet connection.",
    "auth.server_error": "Server error. Please try again later.",
    // Roles
    "role.student": "Student",
    "role.teacher": "Teacher",
    "role.admin": "Administrator",
    // Navigation
    "nav.dashboard": "Dashboard",
    "nav.profile": "Profile",
    "nav.settings": "Settings",
    "nav.logout": "Logout",
    // Common
    "common.loading": "Loading...",
    "common.error": "Error",
    "common.success": "Success",
    "common.cancel": "Cancel",
    "common.confirm": "Confirm",
    "common.save": "Save",
    "common.delete": "Delete",
    "common.edit": "Edit",
    "common.back": "Back",
    "common.next": "Next",
    "common.previous": "Previous",
    "common.close": "Close",
    "common.search": "Search",
    "common.filter": "Filter",
    "common.clear": "Clear",
    "common.required": "Required",
    "common.optional": "Optional",
    "common.retry": "Retry",
    // Theme
    "theme.light": "Light",
    "theme.dark": "Dark",
    "theme.system": "System",
    "theme.toggle": "Toggle theme",
    // Language
    "language.select": "Select language",
    "language.changed": "Language changed",
    // Errors
    "error.unauthorized": "Unauthorized",
    "error.forbidden": "Forbidden",
    "error.not_found": "Not found",
    "error.server_error": "Server error",
    "error.network_error": "Network error",
    "error.unknown": "Unknown error",
    // Profile
    "profile.title": "My Profile",
    "profile.personal_info": "Personal Information",
    "profile.security": "Security",
    "profile.preferences": "Preferences",
    "profile.language": "Language",
    "profile.theme": "Theme",
    // Notifications
    "notification.success": "Success",
    "notification.error": "Error",
    "notification.warning": "Warning",
    "notification.info": "Info",
  },
  ar: {
    "ui.role_select": "اختر المساحة",
    "ui.show_password": "إظهار كلمة المرور",
    "ui.hide_password": "إخفاء كلمة المرور",
    "ui.login_footer": "E-QUIZ — منصة التعلم",
    "ui.pending": "ميزات قادمة",
    "ui.not_ready": "غير متاح في هذه المرحلة",
    "ui.session_changed": "الجلسة غير مؤكدة أو تغيرت.",
    "ui.recheck": "تحقق مجدداً",
    "ui.route_error": "تعذر تحميل هذه الصفحة.",
    "ui.home": "الرئيسية",
    "ui.admin_title": "مساحة الإدارة",
    "ui.teacher_title": "مساحة الأستاذ",
    "ui.student_title": "مساحة الطالب",
    "ui.admin_users": "إدارة المستخدمين",
    "ui.admin_promotions": "إدارة الأفواج",
    "ui.admin_modules": "إدارة الوحدات",
    "ui.admin_security": "الأمان والتدقيق",
    "ui.teacher_modules": "وحداتي",
    "ui.teacher_documents": "ملفات PDF",
    "ui.teacher_chapters": "الفصول",
    "ui.teacher_types": "أنواع الأسئلة المسموح بها",
    "ui.teacher_progress": "المتابعة التربوية",
    "ui.student_courses": "وحداتي",
    "ui.statistics": "الإحصائيات",
    "ui.reports": "البلاغات",
    "ui.student_history": "سجل الاختبارات",
    "ui.student_configure_quiz": "إعداد اختبار",
    "ui.student_generate": "إنشاء اختبار",
    "ui.student_corrections": "تصحيحاتي",
    "ui.student_progress": "تقدمي",
    "ui.local_preferences": "تفضيلات هذا المتصفح",
    // Auth
    "auth.sign_in": "تسجيل الدخول إلى E-QUIZ",
    "auth.secure_sign_in": "دخول آمن →",
    "auth.email": "البريد الإلكتروني المؤسساتي",
    "auth.password": "كلمة المرور",
    "auth.signing_in": "جاري تسجيل الدخول...",
    "auth.invalid_credentials": "البريد الإلكتروني المؤسسي أو كلمة المرور غير صحيحة.",
    "auth.account_locked": "تم قفل الحساب مؤقتاً بسبب عدة محاولات فاشلة. يرجى إعادة تعيين كلمة المرور.",
    "auth.logout": "تسجيل الخروج",
    "auth.logging_out": "جاري تسجيل الخروج...",
    "auth.session_expired": "انتهت صلاحية جلستك. يرجى تسجيل الدخول مرة أخرى.",
    "auth.network_error": "خطأ في الاتصال. يرجى التحقق من اتصالك بالإنترنت.",
    "auth.server_error": "خطأ في الخادم. يرجى المحاولة مرة أخرى لاحقاً.",
    // Roles
    "role.student": "طالب",
    "role.teacher": "أستاذ",
    "role.admin": "إدارة",
    // Navigation
    "nav.dashboard": "لوحة التحكم",
    "nav.profile": "الملف الشخصي",
    "nav.settings": "الإعدادات",
    "nav.logout": "تسجيل الخروج",
    // Common
    "common.loading": "جاري التحميل...",
    "common.error": "خطأ",
    "common.success": "نجاح",
    "common.cancel": "إلغاء",
    "common.confirm": "تأكيد",
    "common.save": "حفظ",
    "common.delete": "حذف",
    "common.edit": "تعديل",
    "common.back": "رجوع",
    "common.next": "التالي",
    "common.previous": "السابق",
    "common.close": "إغلاق",
    "common.search": "بحث",
    "common.filter": "تصفية",
    "common.clear": "مسح",
    "common.required": "مطلوب",
    "common.optional": "اختياري",
    "common.retry": "إعادة المحاولة",
    // Theme
    "theme.light": "فاتح",
    "theme.dark": "داكن",
    "theme.system": "النظام",
    "theme.toggle": "تبديل المظهر",
    // Language
    "language.select": "اختر اللغة",
    "language.changed": "تم تغيير اللغة",
    // Errors
    "error.unauthorized": "غير مصرح",
    "error.forbidden": "ممنوع",
    "error.not_found": "غير موجود",
    "error.server_error": "خطأ في الخادم",
    "error.network_error": "خطأ في الشبكة",
    "error.unknown": "خطأ غير معروف",
    // Profile
    "profile.title": "ملفي الشخصي",
    "profile.personal_info": "معلومات شخصية",
    "profile.security": "الأمان",
    "profile.preferences": "التفضيلات",
    "profile.language": "اللغة",
    "profile.theme": "المظهر",
    // Notifications
    "notification.success": "نجاح",
    "notification.error": "خطأ",
    "notification.warning": "تحذير",
    "notification.info": "معلومة",
  },
}

export function getTranslation(locale: Locale, key: TranslationKey): string {
  return Object.prototype.hasOwnProperty.call(translations[defaultLocale], key)
    ? translations.fr[key]
    : key
}

export function getDirection(locale: Locale): "ltr" | "rtl" {
  return "ltr"
}

export const isRtl = (locale: Locale): boolean => locale === "ar"

export const ragTranslations = {
  fr: {
    "rag.title": "Questions du chapitre",
    "rag.subtitle": "Vérifiez chaque question et sa source avant de l’ajouter à un devoir.",
    "rag.draftLabel": "Question générée",
    "rag.correctAnswer": "Bonne réponse",
    "rag.explanations.show": "Voir les explications",
    "rag.explanations.hide": "Masquer les explications",
    "rag.explanations.none": "Aucune explication fournie.",
    "rag.actions.accept": "Accepter",
    "rag.actions.reject": "Rejeter",
    "rag.actions.regenerate": "Régénérer",
    "rag.actions.edit": "Modifier",
    "rag.actions.save": "Enregistrer",
    "rag.actions.cancel": "Annuler",
    "rag.actions.reset": "Réinitialiser",
    "rag.edit.stem": "Énoncé",
    "rag.edit.choice": "Proposition",
    "rag.edit.explanation": "Explication",
    "rag.edit.correct": "Bonne réponse",
    "rag.difficulty.easy": "Facile",
    "rag.difficulty.medium": "Intermédiaire",
    "rag.difficulty.hard": "Difficile",
    "rag.orientation.knowledge": "Connaissances et concepts",
    "rag.orientation.calculation": "Calcul et résolution",
    "rag.orientation.analysis": "Analyse et raisonnement",
    "rag.orientation.application": "Application et interprétation",
    "rag.orientation.code": "Algorithmique et programmation",
    "rag.orientation.grammar": "Grammaire et syntaxe",
    "rag.orientation.vocabulary": "Vocabulaire et traduction",
    "rag.orientation.reading_comprehension": "Compréhension de texte",
    "rag.flags.LOW_SUPPORT": "Appui source faible",
    "rag.flags.LOW_SUPPORT.hint": "La phrase retrouvée dans le PDF justifie partiellement cette réponse. Vérifiez-la avant validation.",
    "rag.flags.NEAR_DUPLICATE": "Doublon potentiel",
    "rag.flags.NEAR_DUPLICATE.hint": "Une question très proche existe déjà dans ce chapitre ou cette série.",
    "rag.source.title": "Source du cours",
    "rag.source.page": "Page",
    "rag.source.pages": "Pages",
    "rag.source.supportLabel": "Fiabilité de l’appui",
    "rag.source.supportStrong": "Très solide",
    "rag.source.supportMedium": "Correct",
    "rag.source.supportWeak": "À vérifier",
    "rag.source.excerptAria": "Extrait du document source",
    "rag.source.highlightAria": "Phrase d’appui",
    "rag.state.loading": "Chargement des brouillons…",
    "rag.state.queued": "Génération mise en file…",
    "rag.state.generating": "Génération en cours…",
    "rag.state.progress": "{done} sur {requested} question(s) générée(s)",
    "rag.state.failedCount": "{failed} échec(s)",
    "rag.state.empty.title": "Aucune question en attente de relecture",
    "rag.state.empty.description": "Lancez une génération à partir des PDF indexés de ce chapitre pour voir apparaître les brouillons ici.",
    "rag.error.LLM_UNAVAILABLE.title": "Service de génération indisponible",
    "rag.error.LLM_UNAVAILABLE.description": "Le modèle local ne répond pas ou est absent. Vérifiez qu’il est démarré puis réessayez.",
    "rag.error.NO_INDEXED_DOCUMENT.title": "Aucun document indexé",
    "rag.error.NO_INDEXED_DOCUMENT.description": "Ce chapitre ne contient aucun PDF prêt pour la génération.",
    "rag.error.GENERIC.title": "Une erreur est survenue",
    "rag.error.GENERIC.description": "Impossible de terminer l’opération. Veuillez réessayer.",
    "rag.error.retry": "Réessayer",
    "rag.index.title": "État de l’index",
    "rag.index.reindex": "Réindexer",
    "rag.index.reindexed": "Réindexation lancée.",
    "rag.index.empty": "Aucun document dans ce chapitre.",
    "rag.form.title": "Générer des questions",
    "rag.form.orientation": "Orientation pédagogique",
    "rag.form.difficulty": "Difficulté",
    "rag.form.count": "Nombre de questions",
    "rag.form.documents": "Documents sources",
    "rag.form.instructions": "Instructions facultatives",
    "rag.form.generate": "Générer les questions",
    "rag.drafts.title": "Brouillons à relire",
    "rag.drafts.selected": "question(s) acceptée(s)",
    "rag.drafts.accepted": "Question retenue pour le devoir.",
    "rag.assignment.button": "Créer un devoir avec ces questions",
    "rag.assignment.prefilled": "Questions prêtes pour la création du devoir.",
  },
  en: {
    "rag.title": "Chapter questions",
    "rag.subtitle": "Review each question and its source before adding it to an assignment.",
    "rag.draftLabel": "Generated question",
    "rag.correctAnswer": "Correct answer",
    "rag.explanations.show": "Show explanations",
    "rag.explanations.hide": "Hide explanations",
    "rag.explanations.none": "No explanation provided.",
    "rag.actions.accept": "Accept",
    "rag.actions.reject": "Reject",
    "rag.actions.regenerate": "Regenerate",
    "rag.actions.edit": "Edit",
    "rag.actions.save": "Save",
    "rag.actions.cancel": "Cancel",
    "rag.actions.reset": "Reset",
    "rag.edit.stem": "Question stem",
    "rag.edit.choice": "Choice",
    "rag.edit.explanation": "Explanation",
    "rag.edit.correct": "Correct answer",
    "rag.difficulty.easy": "Easy",
    "rag.difficulty.medium": "Medium",
    "rag.difficulty.hard": "Hard",
    "rag.orientation.knowledge": "Knowledge and concepts",
    "rag.orientation.calculation": "Calculation and problem-solving",
    "rag.orientation.analysis": "Analysis and reasoning",
    "rag.orientation.application": "Application and interpretation",
    "rag.orientation.code": "Algorithms and programming",
    "rag.orientation.grammar": "Grammar and syntax",
    "rag.orientation.vocabulary": "Vocabulary and translation",
    "rag.orientation.reading_comprehension": "Reading comprehension",
    "rag.flags.LOW_SUPPORT": "Weak source support",
    "rag.flags.LOW_SUPPORT.hint": "The excerpt only partially supports this answer. Please verify it before accepting.",
    "rag.flags.NEAR_DUPLICATE": "Possible duplicate",
    "rag.flags.NEAR_DUPLICATE.hint": "A very similar question already exists in this chapter or batch.",
    "rag.source.title": "Course source",
    "rag.source.page": "Page",
    "rag.source.pages": "Pages",
    "rag.source.supportLabel": "Source support",
    "rag.source.supportStrong": "Very strong",
    "rag.source.supportMedium": "Fair",
    "rag.source.supportWeak": "Needs review",
    "rag.source.excerptAria": "Source document excerpt",
    "rag.source.highlightAria": "Supporting sentence",
    "rag.state.loading": "Loading drafts…",
    "rag.state.queued": "Generation queued…",
    "rag.state.generating": "Generating questions…",
    "rag.state.progress": "{done} of {requested} question(s) generated",
    "rag.state.failedCount": "{failed} failed",
    "rag.state.empty.title": "No questions awaiting review",
    "rag.state.empty.description": "Start a generation from this chapter’s indexed PDFs to review drafts here.",
    "rag.error.LLM_UNAVAILABLE.title": "Generation service unavailable",
    "rag.error.LLM_UNAVAILABLE.description": "The local model is unreachable or missing. Make sure it is running and try again.",
    "rag.error.NO_INDEXED_DOCUMENT.title": "No indexed document",
    "rag.error.NO_INDEXED_DOCUMENT.description": "This chapter has no PDF ready for generation.",
    "rag.error.GENERIC.title": "Something went wrong",
    "rag.error.GENERIC.description": "The operation could not be completed. Please try again.",
    "rag.error.retry": "Try again",
    "rag.index.title": "Index status",
    "rag.index.reindex": "Reindex",
    "rag.index.reindexed": "Reindexing started.",
    "rag.index.empty": "No documents in this chapter.",
    "rag.form.title": "Generate questions",
    "rag.form.orientation": "Teaching orientation",
    "rag.form.difficulty": "Difficulty",
    "rag.form.count": "Number of questions",
    "rag.form.documents": "Source documents",
    "rag.form.instructions": "Optional instructions",
    "rag.form.generate": "Generate questions",
    "rag.drafts.title": "Drafts to review",
    "rag.drafts.selected": "accepted question(s)",
    "rag.drafts.accepted": "Question selected for the assignment.",
    "rag.assignment.button": "Create an assignment with these questions",
    "rag.assignment.prefilled": "Questions are ready for assignment creation.",
  },
  ar: {
    "rag.title": "أسئلة الفصل",
    "rag.subtitle": "راجع كل سؤال ومصدره قبل إضافته إلى واجب.",
    "rag.draftLabel": "سؤال مولّد",
    "rag.correctAnswer": "الإجابة الصحيحة",
    "rag.explanations.show": "عرض التفسيرات",
    "rag.explanations.hide": "إخفاء التفسيرات",
    "rag.explanations.none": "لا يوجد تفسير مرفق.",
    "rag.actions.accept": "قبول",
    "rag.actions.reject": "رفض",
    "rag.actions.regenerate": "إعادة التوليد",
    "rag.actions.edit": "تعديل",
    "rag.actions.save": "حفظ",
    "rag.actions.cancel": "إلغاء",
    "rag.actions.reset": "إعادة ضبط",
    "rag.edit.stem": "نص السؤال",
    "rag.edit.choice": "الخيار",
    "rag.edit.explanation": "التفسير",
    "rag.edit.correct": "الإجابة الصحيحة",
    "rag.difficulty.easy": "سهل",
    "rag.difficulty.medium": "متوسط",
    "rag.difficulty.hard": "صعب",
    "rag.orientation.knowledge": "المعارف والمفاهيم",
    "rag.orientation.calculation": "الحساب وحل المسائل",
    "rag.orientation.analysis": "التحليل والاستدلال",
    "rag.orientation.application": "التطبيق والتفسير",
    "rag.orientation.code": "الخوارزميات والبرمجة",
    "rag.orientation.grammar": "القواعد والتركيب",
    "rag.orientation.vocabulary": "المفردات والترجمة",
    "rag.orientation.reading_comprehension": "فهم النصوص",
    "rag.flags.LOW_SUPPORT": "دعم مرجعي ضعيف",
    "rag.flags.LOW_SUPPORT.hint": "المقطع المستخرج يدعم هذه الإجابة جزئياً فقط. يرجى التحقق قبل القبول.",
    "rag.flags.NEAR_DUPLICATE": "احتمال تكرار",
    "rag.flags.NEAR_DUPLICATE.hint": "يوجد سؤال مشابه جداً في هذا الفصل أو في هذه الدفعة.",
    "rag.source.title": "مصدر الدرس",
    "rag.source.page": "الصفحة",
    "rag.source.pages": "الصفحات",
    "rag.source.supportLabel": "قوة الاستناد",
    "rag.source.supportStrong": "قوي جداً",
    "rag.source.supportMedium": "مقبول",
    "rag.source.supportWeak": "يحتاج مراجعة",
    "rag.source.excerptAria": "مقطع من المستند المصدر",
    "rag.source.highlightAria": "الجملة الداعمة",
    "rag.state.loading": "جارٍ تحميل المسودات…",
    "rag.state.queued": "تم وضع التوليد في قائمة الانتظار…",
    "rag.state.generating": "جارٍ توليد الأسئلة…",
    "rag.state.progress": "تم توليد {done} من أصل {requested} سؤال",
    "rag.state.failedCount": "{failed} إخفاق",
    "rag.state.empty.title": "لا توجد أسئلة بانتظار المراجعة",
    "rag.state.empty.description": "ابدأ التوليد من ملفات PDF المفهرسة لهذا الفصل لمراجعة المسودات.",
    "rag.error.LLM_UNAVAILABLE.title": "خدمة التوليد غير متاحة",
    "rag.error.LLM_UNAVAILABLE.description": "النموذج المحلي لا يستجيب أو غير موجود. تأكد من تشغيله ثم أعد المحاولة.",
    "rag.error.NO_INDEXED_DOCUMENT.title": "لا يوجد مستند مفهرس",
    "rag.error.NO_INDEXED_DOCUMENT.description": "لا يحتوي هذا الفصل على ملف PDF جاهز للتوليد.",
    "rag.error.GENERIC.title": "حدث خطأ ما",
    "rag.error.GENERIC.description": "تعذّر إكمال العملية. يرجى المحاولة مرة أخرى.",
    "rag.error.retry": "إعادة المحاولة",
    "rag.index.title": "حالة الفهرس",
    "rag.index.reindex": "إعادة الفهرسة",
    "rag.index.reindexed": "بدأت إعادة الفهرسة.",
    "rag.index.empty": "لا توجد مستندات في هذا الفصل.",
    "rag.form.title": "توليد الأسئلة",
    "rag.form.orientation": "التوجه التربوي",
    "rag.form.difficulty": "الصعوبة",
    "rag.form.count": "عدد الأسئلة",
    "rag.form.documents": "المستندات المصدر",
    "rag.form.instructions": "تعليمات اختيارية",
    "rag.form.generate": "توليد الأسئلة",
    "rag.drafts.title": "مسودات للمراجعة",
    "rag.drafts.selected": "سؤال مقبول",
    "rag.drafts.accepted": "تم اختيار السؤال للواجب.",
    "rag.assignment.button": "إنشاء واجب بهذه الأسئلة",
    "rag.assignment.prefilled": "الأسئلة جاهزة لإنشاء الواجب.",
  },
} as const

export type RagTranslationKey = keyof (typeof ragTranslations)["fr"]

export function tRag(locale: Locale, key: RagTranslationKey, vars?: Record<string, string | number>): string {
  const dictionary = ragTranslations[locale] ?? ragTranslations.fr
  let value: string = dictionary[key] ?? ragTranslations.fr[key] ?? key
  Object.entries(vars ?? {}).forEach(([name, replacement]) => {
    value = value.replace(`{${name}}`, String(replacement))
  })
  return value
}
