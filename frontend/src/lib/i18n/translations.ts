export type Locale = "fr" | "en" | "ar"

export const locales: Locale[] = ["fr", "en", "ar"]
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
  | "auth.remember_me"
  | "auth.forgot_password"
  | "auth.signing_in"
  | "auth.invalid_credentials"
  | "auth.account_locked"
  | "auth.mfa_required"
  | "auth.mfa_pending"
  | "auth.mfa_verify"
  | "auth.mfa_code"
  | "auth.mfa_submit"
  | "auth.mfa_backup_codes"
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
  // MFA
  | "mfa.enable"
  | "mfa.disable"
  | "mfa.setup"
  | "mfa.verify"
  | "mfa.backup_codes"
  | "mfa.backup_codes_saved"
  | "mfa.authenticator_app"
  | "mfa.sms"
  | "mfa.email"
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
  | "ui.student_generate"
  | "ui.student_corrections"
  | "ui.student_progress"
  | "ui.mfa_verified"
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
    "ui.student_courses": "Mes cours",
    "ui.student_generate": "Générer un quiz",
    "ui.student_corrections": "Mes corrections",
    "ui.student_progress": "Ma progression",
    "ui.mfa_verified": "MFA vérifié (AAL2)",
    "ui.local_preferences": "Préférences de ce navigateur",
    // Auth
    "auth.sign_in": "Connexion à E-QUIZ",
    "auth.secure_sign_in": "Se connecter →",
    "auth.email": "Email institutionnel",
    "auth.password": "Mot de passe",
    "auth.remember_me": "Se souvenir de moi",
    "auth.forgot_password": "Mot de passe oublié ?",
    "auth.signing_in": "Connexion en cours...",
    "auth.invalid_credentials": "Identifiants incorrects. Veuillez réessayer.",
    "auth.account_locked": "Compte temporairement verrouillé suite à plusieurs échecs. Veuillez réinitialiser votre mot de passe.",
    "auth.mfa_required": "Authentification à deux facteurs requise",
    "auth.mfa_pending": "En attente de validation MFA...",
    "auth.mfa_verify": "Vérification MFA",
    "auth.mfa_code": "Code de vérification",
    "auth.mfa_submit": "Valider",
    "auth.mfa_backup_codes": "Codes de secours",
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
    // MFA
    "mfa.enable": "Activer MFA",
    "mfa.disable": "Désactiver MFA",
    "mfa.setup": "Configurer MFA",
    "mfa.verify": "Vérifier MFA",
    "mfa.backup_codes": "Codes de secours",
    "mfa.backup_codes_saved": "Codes de secours enregistrés",
    "mfa.authenticator_app": "Application d'authentification",
    "mfa.sms": "SMS",
    "mfa.email": "Email",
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
    "ui.student_courses": "My courses",
    "ui.student_generate": "Generate a quiz",
    "ui.student_corrections": "My corrections",
    "ui.student_progress": "My progress",
    "ui.mfa_verified": "MFA verified (AAL2)",
    "ui.local_preferences": "Browser preferences",
    // Auth
    "auth.sign_in": "Sign in to E-QUIZ",
    "auth.secure_sign_in": "Secure Sign In →",
    "auth.email": "Institutional Email",
    "auth.password": "Password",
    "auth.remember_me": "Remember me",
    "auth.forgot_password": "Forgot password?",
    "auth.signing_in": "Signing in...",
    "auth.invalid_credentials": "Invalid credentials. Please try again.",
    "auth.account_locked": "Account temporarily locked due to multiple failed attempts. Please reset your password.",
    "auth.mfa_required": "Two-factor authentication required",
    "auth.mfa_pending": "Waiting for MFA validation...",
    "auth.mfa_verify": "MFA Verification",
    "auth.mfa_code": "Verification code",
    "auth.mfa_submit": "Verify",
    "auth.mfa_backup_codes": "Backup codes",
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
    // MFA
    "mfa.enable": "Enable MFA",
    "mfa.disable": "Disable MFA",
    "mfa.setup": "Setup MFA",
    "mfa.verify": "Verify MFA",
    "mfa.backup_codes": "Backup codes",
    "mfa.backup_codes_saved": "Backup codes saved",
    "mfa.authenticator_app": "Authenticator app",
    "mfa.sms": "SMS",
    "mfa.email": "Email",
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
    "ui.student_courses": "دروسي",
    "ui.student_generate": "إنشاء اختبار",
    "ui.student_corrections": "تصحيحاتي",
    "ui.student_progress": "تقدمي",
    "ui.mfa_verified": "تم التحقق من المصادقة (AAL2)",
    "ui.local_preferences": "تفضيلات هذا المتصفح",
    // Auth
    "auth.sign_in": "تسجيل الدخول إلى E-QUIZ",
    "auth.secure_sign_in": "دخول آمن →",
    "auth.email": "البريد الإلكتروني المؤسساتي",
    "auth.password": "كلمة المرور",
    "auth.remember_me": "تذكرني",
    "auth.forgot_password": "نسيت كلمة المرور؟",
    "auth.signing_in": "جاري تسجيل الدخول...",
    "auth.invalid_credentials": "بيانات اعتماد غير صحيحة. يرجى المحاولة مرة أخرى.",
    "auth.account_locked": "تم قفل الحساب مؤقتاً بسبب عدة محاولات فاشلة. يرجى إعادة تعيين كلمة المرور.",
    "auth.mfa_required": "مطلوب مصادقة ثنائية العوامل",
    "auth.mfa_pending": "في انتظار التحقق من MFA...",
    "auth.mfa_verify": "التحقق من MFA",
    "auth.mfa_code": "رمز التحقق",
    "auth.mfa_submit": "تحقق",
    "auth.mfa_backup_codes": "رموز احتياطية",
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
    // MFA
    "mfa.enable": "تفعيل MFA",
    "mfa.disable": "تعطيل MFA",
    "mfa.setup": "إعداد MFA",
    "mfa.verify": "التحقق من MFA",
    "mfa.backup_codes": "رموز احتياطية",
    "mfa.backup_codes_saved": "تم حفظ الرموز الاحتياطية",
    "mfa.authenticator_app": "تطبيق المصادقة",
    "mfa.sms": "رسائل نصية",
    "mfa.email": "بريد إلكتروني",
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
    ? translations[locale]?.[key] || translations[defaultLocale][key]
    : key
}

export function getDirection(locale: Locale): "ltr" | "rtl" {
  return localeDirections[locale]
}
