"use client"
import { EmptyState } from "./EmptyState"
import { EqSelect } from "@/components/ui/EqSelect"

import { useEffect, useRef, useState } from "react"
import type { FormEvent } from "react"
import { useLanguage } from "./LanguageProvider"
import { WorkspaceLoading } from "./WorkspaceLoading"
import {Popup} from "./Popup"
import { createPortal } from "react-dom"

const labels = {
  fr: {
    shortReset: "Mot de passe", shortDelete: "Supprimer", protected: "Compte protégé", actions: "Actions", delete: "Supprimer le compte", deleted: "Compte supprimé. Historique conservé.", removed: "Supprimé", confirmDelete: "Supprimer définitivement l’accès de ce compte ? Les données pédagogiques restent conservées.", rename: "Modifier", disable: "Désactiver", enable: "Réactiver", reset: "Modifier le mot de passe", apply: "Confirmer", cancel: "Annuler", updated: "Compte mis à jour.", actionFailed: "Opération non confirmée. Vérifiez le compte avant de réessayer.", confirmDisable: "Bloquer les accès à E-QUIZ sans supprimer les données ?", confirmEnable: "Rétablir les accès à E-QUIZ ?",
    title: "Gestion des utilisateurs", search: "Nom, prénom ou email", filter: "Rechercher", all: "Tous", role: "Rôle", status: "Statut", name: "Nom", first: "Prénom", email: "Email institutionnel", add: "Créer le compte", password: "Mot de passe", confirm: "Confirmer le mot de passe", passwordHint: "12 caractères minimum, 72 octets maximum.", mismatch: "Les mots de passe doivent correspondre et respecter la longueur.", loading: "Chargement…", error: "Impossible de charger les utilisateurs.", empty: "Aucun utilisateur trouvé.", prev: "Précédent", next: "Suivant", page: "Page", disabled: "Création indisponible : configuration serveur requise.", sent: "Compte créé. Connexion immédiatement disponible.", conflict: "Adresse déjà utilisée ou compte en conflit.", review: "Création non confirmée. Le compte reste bloqué pour vérification. Ne renvoyez pas la demande.", failed: "Création non confirmée. Consultez la liste avant de réessayer.", invalid: "Vérifiez les informations saisies.", linked: "Identité associée", unlinked: "Identité non associée", ADMIN: "Administrateur", TEACHER: "Professeur", STUDENT: "Étudiant", INVITE: "Création à vérifier", ACTIF: "Actif", DESACTIVE: "Désactivé",
  },
  en: {
    shortReset: "Password", shortDelete: "Delete", protected: "Protected account", actions: "Actions", delete: "Delete account", deleted: "Account deleted. History retained.", removed: "Deleted", confirmDelete: "Permanently remove this account’s access? Academic history is retained.", rename: "Edit", disable: "Disable", enable: "Reactivate", reset: "Change password", apply: "Confirm", cancel: "Cancel", updated: "Account updated.", actionFailed: "Operation unconfirmed. Check the account before retrying.", confirmDisable: "Block E-QUIZ access without deleting data?", confirmEnable: "Restore E-QUIZ access?",
    title: "User management", search: "Name or email", filter: "Search", all: "All", role: "Role", status: "Status", name: "Last name", first: "First name", email: "Institutional email", add: "Create account", password: "Password", confirm: "Confirm password", passwordHint: "At least 12 characters, at most 72 bytes.", mismatch: "Passwords must match and meet the length requirements.", loading: "Loading…", error: "Unable to load users.", empty: "No users found.", prev: "Previous", next: "Next", page: "Page", disabled: "Creation unavailable: server configuration required.", sent: "Account created. Sign-in is available immediately.", conflict: "Email already used or account conflict.", review: "Creation unconfirmed. Account blocked for review. Do not resend.", failed: "Creation unconfirmed. Check the list before retrying.", invalid: "Check the information entered.", linked: "Identity linked", unlinked: "Identity not linked", ADMIN: "Administrator", TEACHER: "Teacher", STUDENT: "Student", INVITE: "Creation pending review", ACTIF: "Active", DESACTIVE: "Disabled",
  },
  ar: {
    shortReset: "كلمة المرور", shortDelete: "حذف", protected: "حساب محمي", actions: "الإجراءات", delete: "حذف الحساب", deleted: "تم حذف الحساب مع حفظ السجل.", removed: "محذوف", confirmDelete: "حذف الوصول نهائيًا؟ سيتم الاحتفاظ بالسجل الأكاديمي.", rename: "تعديل", disable: "تعطيل", enable: "إعادة تفعيل", reset: "تغيير كلمة المرور", apply: "تأكيد", cancel: "إلغاء", updated: "تم تحديث الحساب.", actionFailed: "لم يتم تأكيد العملية. تحقق من الحساب قبل المحاولة مجددًا.", confirmDisable: "منع الوصول دون حذف البيانات؟", confirmEnable: "استعادة الوصول؟",
    title: "إدارة المستخدمين", search: "الاسم أو البريد الإلكتروني", filter: "بحث", all: "الكل", role: "الدور", status: "الحالة", name: "الاسم العائلي", first: "الاسم الشخصي", email: "البريد الإلكتروني المؤسسي", add: "إنشاء الحساب", password: "كلمة المرور", confirm: "تأكيد كلمة المرور", passwordHint: "12 حرفًا على الأقل و72 بايت على الأكثر.", mismatch: "يجب تطابق كلمتي المرور واحترام الطول المطلوب.", loading: "جار التحميل…", error: "تعذر تحميل المستخدمين.", empty: "لم يتم العثور على مستخدمين.", prev: "السابق", next: "التالي", page: "صفحة", disabled: "إنشاء الحساب غير متاح حتى إعداد الخادم.", sent: "تم إنشاء الحساب. يمكن تسجيل الدخول فورًا.", conflict: "البريد مستخدم أو يوجد تعارض في الحساب.", review: "لم يتم تأكيد الإنشاء. الحساب معطل حتى المراجعة. لا تعِد إرسال الطلب.", failed: "لم يتم تأكيد الإنشاء. تحقق من القائمة قبل إعادة المحاولة.", invalid: "تحقق من المعلومات المدخلة.", linked: "الهوية مرتبطة", unlinked: "الهوية غير مرتبطة", ADMIN: "مسؤول", TEACHER: "أستاذ", STUDENT: "طالب", INVITE: "إنشاء قيد المراجعة", ACTIF: "نشط", DESACTIVE: "معطل",
  },
} as const

type Role = "ADMIN" | "TEACHER" | "STUDENT"
type Status = "INVITE" | "ACTIF" | "DESACTIVE"
type Entry = { id: string; nom: string; prenom: string; email: string; role: Role; statut: Status; date_creation: string; identity_linked: boolean }
type Directory = { results: Entry[]; page: number; has_next: boolean; creation_enabled: boolean }
type Action = "rename" | "disable" | "enable" | "password" | "delete"
type Notice = "deleted" | "updated" | "actionFailed" | "sent" | "conflict" | "review" | "failed" | "invalid" | "mismatch"
const roles = ["ADMIN", "TEACHER", "STUDENT"] as const
const statuses = ["INVITE", "ACTIF", "DESACTIVE"] as const
const endpoint = `${(process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(/\/+$/, "")}/api/admin/users/`
const isRecord = (value: unknown): value is Record<string, unknown> => !!value && typeof value === "object" && !Array.isArray(value)
function isEntry(value: unknown): value is Entry {
  return isRecord(value) && ["id", "nom", "prenom", "email", "date_creation"].every(k => typeof value[k] === "string") &&
    roles.includes(value.role as Role) && statuses.includes(value.statut as Status) && typeof value.identity_linked === "boolean"
}
function isDirectory(value: unknown): value is Directory {
  return isRecord(value) && Array.isArray(value.results) && value.results.length <= 25 && value.results.every(isEntry) &&
    typeof value.page === "number" && Number.isInteger(value.page) && value.page > 0 &&
    typeof value.has_next === "boolean" && typeof value.creation_enabled === "boolean"
}

export function AdminUsers({ token }: { token: string }) {
  const { locale } = useLanguage()
  const text = labels[locale]
  const [q, setQ] = useState("")
  const [role, setRole] = useState("")
  const [status, setStatus] = useState("")
  const [query, setQuery] = useState({ q: "", role: "", statut: "", page: 1, revision: 0 })
  const [loaded, setLoaded] = useState<{ query: typeof query; value: Directory | null } | null>(null)
  const [nom, setNom] = useState("")
  const [prenom, setPrenom] = useState("")
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [confirm, setConfirm] = useState("")
  const [newRole, setNewRole] = useState<"TEACHER" | "STUDENT">("TEACHER")
  const [pending, setPending] = useState(false)
  const [notice, setNotice] = useState<Notice | null>(null)
  const [selected, setSelected] = useState<{ entry: Entry; action: Action } | null>(null)
  const [editNom, setEditNom] = useState("")
  const [editPrenom, setEditPrenom] = useState("")
  const [editPassword, setEditPassword] = useState("")
  const [editConfirm, setEditConfirm] = useState("")
  const operation = useRef<AbortController | null>(null)
  const [creating, setCreating] = useState(false)
  useEffect(() => {
    const timer = window.setTimeout(() => setQuery(old => old.q === q.trim() && old.role === role && old.statut === status ? old : { q: q.trim(), role, statut: status, page: 1, revision: old.revision + 1 }), 300)
    return () => window.clearTimeout(timer)
  }, [q, role, status])
  const current = loaded?.query === query ? loaded : null
  const data = current?.value

  useEffect(() => {
    const controller = new AbortController()
    const params = new URLSearchParams({ page: String(query.page) })
    if (query.q) params.set("q", query.q)
    if (query.role) params.set("role", query.role)
    if (query.statut) params.set("statut", query.statut)
    async function load() {
      let value: Directory | null = null
      try {
        const result = await fetch(`${endpoint}?${params}`, { headers: { Authorization: `Bearer ${token}` }, cache: "no-store", redirect: "error", signal: controller.signal })
        if (result.ok) {
          const body: unknown = await result.json()
          if (isDirectory(body) && body.page === query.page) value = {
            ...body,
            results: body.results.filter(row => !(row.role !== "ADMIN" && row.statut === "DESACTIVE" && !row.identity_linked)),
          }
        }
      } catch { /* no stale or unverified directory */ }
      if (!controller.signal.aborted) setLoaded({ query, value })
    }
    void load()
    return () => controller.abort()
  }, [token, query])

  useEffect(() => () => operation.current?.abort(), [])

  function search(event: FormEvent) {
    event.preventDefault()
    setQuery(old => ({ q: q.trim(), role, statut: status, page: 1, revision: old.revision + 1 }))
  }
  function page(delta: number) {
    setQuery(old => ({ ...old, page: old.page + delta }))
  }
  async function create(event: FormEvent) {
    event.preventDefault()
    if (!data?.creation_enabled || operation.current) return
    if (password !== confirm || password.length < 12 || new TextEncoder().encode(password).length > 72 || !password.trim()) {
      setNotice("mismatch")
      return
    }
    const controller = new AbortController()
    operation.current = controller
    setPending(true)
    setPassword("")
    setConfirm("")
    setNotice(null)
    try {
      const response = await fetch(endpoint, { method: "POST", headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" }, body: JSON.stringify({ nom: nom.trim(), prenom: prenom.trim(), email: email.trim(), role: newRole, password }), cache: "no-store", redirect: "error", signal: controller.signal })
      const body: unknown = await response.json()
      if (controller.signal.aborted) return
      if (response.status === 201 && isEntry(body) && body.statut === "ACTIF" && body.identity_linked) {
        setNotice("sent"); setNom(""); setPrenom(""); setEmail(""); setCreating(false)
      } else if (response.status === 409) setNotice("conflict")
      else if (response.status === 400) setNotice("invalid")
      else if (isRecord(body) && body.code === "CREATION_REVIEW_REQUIRED") setNotice("review")
      else setNotice("failed")
    } catch {
      if (!controller.signal.aborted) setNotice("failed")
    } finally {
      if (!controller.signal.aborted) {
        operation.current = null
        setPending(false)
        setQuery(old => ({ ...old, page: 1, revision: old.revision + 1 }))
      }
    }
  }
  function choose(entry: Entry, action: Action) {
    if (operation.current) return
    setSelected({ entry, action }); setEditNom(entry.nom); setEditPrenom(entry.prenom)
    setEditPassword(""); setEditConfirm(""); setNotice(null)
  }
  async function changeAccount(event: FormEvent) {
    event.preventDefault()
    if (!selected || operation.current) return
    const { entry, action } = selected
    if (action === "password" && (editPassword !== editConfirm || editPassword.length < 12 || new TextEncoder().encode(editPassword).length > 72 || !editPassword.trim())) {
      setNotice("mismatch"); return
    }
    const payload = action === "rename" ? { action, nom: editNom.trim(), prenom: editPrenom.trim() } : action === "password" ? { action, password: editPassword } : { action }
    const controller = new AbortController()
    operation.current = controller; setPending(true); setNotice(null); setEditPassword(""); setEditConfirm("")
    try {
      const response = await fetch(`${endpoint}${encodeURIComponent(entry.id)}/`, { method: "POST", headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" }, body: JSON.stringify(payload), cache: "no-store", redirect: "error", signal: controller.signal })
      const body: unknown = await response.json()
      if (controller.signal.aborted) return
      if (response.status === 200 && isEntry(body) && body.id === entry.id && (action !== "delete" || (body.statut === "DESACTIVE" && !body.identity_linked))) setNotice(action === "delete" ? "deleted" : "updated")
      else setNotice("actionFailed")
    } catch {
      if (!controller.signal.aborted) setNotice("actionFailed")
    } finally {
      if (!controller.signal.aborted) {
        operation.current = null; setPending(false); setSelected(null)
        setQuery(old => ({ ...old, revision: old.revision + 1 }))
      }
    }
  }
  return (
    <section className="eq-users space-y-5">
      <header className="eqx-page-head"><h2 className="eq-page-title">{text.title}</h2><button type="button" className="eqx-add" onClick={() => { setNotice(null); setCreating(true) }}>+ {text.add}</button></header>
      <div className="eq-feature space-y-4">
        <form className="eq-user-form" onSubmit={search}>
          <label>{text.search}<input value={q} maxLength={150} onChange={e => setQ(e.target.value)} /></label>
          <label>{text.role}<EqSelect value={role} onChange={e => setRole(e.target.value)}><option value="">{text.all}</option>{roles.map(r => <option key={r} value={r}>{text[r]}</option>)}</EqSelect></label>
          <label>{text.status}<EqSelect value={status} onChange={e => setStatus(e.target.value)}><option value="">{text.all}</option>{statuses.map(s => <option key={s} value={s}>{text[s]}</option>)}</EqSelect></label>
        </form>
        {!current ? <WorkspaceLoading label={text.loading} compact /> : !data ? <p role="alert">{text.error}</p> : data.results.length === 0 ? <EmptyState title={text.empty} /> : (
          <div className="eq-user-table"><table><thead><tr><th>{text.name}</th><th>{text.email}</th><th>{text.role}</th><th>{text.status}</th><th className="eqx-col-actions">{text.actions}</th></tr></thead><tbody>
            {data.results.map(u => <tr key={u.id}><td>{u.prenom} {u.nom}</td><td dir="ltr">{u.email}</td><td>{text[u.role]}</td><td>{text[u.statut]}<span className="eq-muted block">{u.identity_linked ? text.linked : text.unlinked}</span></td><td className="eqx-col-actions">{u.role !== "ADMIN" && u.identity_linked && u.statut !== "INVITE" ? <div className="eqx-row-actions">
              <button type="button" className="eqx-link" disabled={pending} onClick={() => choose(u, "rename")}>{text.rename}</button>
              <button type="button" className="eqx-link" aria-label={text.reset} disabled={pending || !data.creation_enabled} onClick={() => choose(u, "password")}>{text.shortReset}</button>
              <button type="button" className="eqx-link eqx-warn" disabled={pending} onClick={() => choose(u, u.statut === "ACTIF" ? "disable" : "enable")}>{u.statut === "ACTIF" ? text.disable : text.enable}</button>
              <button type="button" className="eqx-link eqx-danger" aria-label={text.delete} disabled={pending || !data.creation_enabled} onClick={() => choose(u, "delete")}>{text.shortDelete}</button>
            </div> : <span className="eq-muted">{text.protected}</span>}</td></tr>)}
          </tbody></table></div>
        )}
        {data && (data.page > 1 || data.has_next) && <div className="eq-user-pagination"><button type="button" className="eq-user-secondary" disabled={data.page <= 1} onClick={() => page(-1)}>{text.prev}</button><span>{text.page} {data.page}</span><button type="button" className="eq-user-secondary" disabled={!data.has_next} onClick={() => page(1)}>{text.next}</button></div>}
      </div>
      {creating && createPortal(<div className="eqx-overlay"><form className="eqx-dialog" role="dialog" aria-modal="true" aria-label={text.add} onSubmit={create}>
        <h3>{text.add}</h3>
        {data && !data.creation_enabled && <p className="eq-muted">{text.disabled}</p>}
        <fieldset className="eq-user-form" disabled={!data?.creation_enabled || pending || selected !== null}>
          <label>{text.name}<input required maxLength={150} value={nom} onChange={e => setNom(e.target.value)} /></label>
          <label>{text.first}<input required maxLength={150} value={prenom} onChange={e => setPrenom(e.target.value)} /></label>
          <label>{text.email}<input type="email" dir="ltr" required maxLength={254} value={email} onChange={e => setEmail(e.target.value)} /></label>
          <label>{text.password}<input type="password" autoComplete="new-password" dir="ltr" required minLength={12} maxLength={72} value={password} onChange={e => setPassword(e.target.value)} /></label>
          <label>{text.confirm}<input type="password" autoComplete="new-password" dir="ltr" required minLength={12} maxLength={72} value={confirm} onChange={e => setConfirm(e.target.value)} /></label>
          <p className="eq-muted">{text.passwordHint}</p>
          <label>{text.role}<EqSelect value={newRole} onChange={e => setNewRole(e.target.value === "STUDENT" ? "STUDENT" : "TEACHER")}><option value="TEACHER">{text.TEACHER}</option><option value="STUDENT">{text.STUDENT}</option></EqSelect></label>
          <div className="eqx-dialog-actions"><button type="button" className="eqx-link eqx-muted" disabled={pending} onClick={() => { setCreating(false); setPassword(""); setConfirm("") }}>{text.cancel}</button><button type="submit" className="eq-user-primary">{pending ? text.loading : text.add}</button></div>
        </fieldset>
      </form></div>, document.body)}
      {selected && createPortal(<div className="eqx-overlay"><form className="eqx-dialog" role="dialog" aria-modal="true" data-danger={selected.action === "delete" || selected.action === "disable"} onSubmit={changeAccount}>
        <h3>{selected.entry.prenom} {selected.entry.nom} — {selected.action === "password" ? text.reset : text[selected.action]}</h3>
        <fieldset className="eq-user-form" disabled={pending}>
          {selected.action === "rename" && <><label>{text.name}<input required maxLength={150} value={editNom} onChange={e => setEditNom(e.target.value)} /></label><label>{text.first}<input required maxLength={150} value={editPrenom} onChange={e => setEditPrenom(e.target.value)} /></label></>}
          {selected.action === "password" && <><label>{text.password}<input type="password" required minLength={12} maxLength={72} dir="ltr" autoComplete="new-password" value={editPassword} onChange={e => setEditPassword(e.target.value)} /></label><label>{text.confirm}<input type="password" required minLength={12} maxLength={72} dir="ltr" autoComplete="new-password" value={editConfirm} onChange={e => setEditConfirm(e.target.value)} /></label><p className="eq-muted">{text.passwordHint}</p></>}
          {selected.action === "delete" && <p role="alert">{text.confirmDelete} <span dir="ltr">{selected.entry.email}</span></p>}
          {selected.action === "disable" && <p>{text.confirmDisable}</p>}
          {selected.action === "enable" && <p>{text.confirmEnable}</p>}
          <div className="eqx-dialog-actions"><button type="button" className="eqx-link eqx-muted" onClick={() => { setSelected(null); setEditPassword(""); setEditConfirm(""); setNotice(null) }}>{text.cancel}</button><button type="submit" className="eq-user-primary">{pending ? text.loading : text.apply}</button></div>
        </fieldset>
      </form></div>, document.body)}
      {notice && createPortal(<Popup error={!(notice === "sent" || notice === "updated" || notice === "deleted")} onClose={() => setNotice(null)}>{text[notice]}</Popup>, document.body)}
    </section>
  )
}
