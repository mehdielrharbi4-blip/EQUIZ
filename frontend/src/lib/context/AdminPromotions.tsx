"use client"
import { EqSelect } from "@/components/ui/EqSelect"

import { useEffect, useRef, useState } from "react"
import type { FormEvent } from "react"
import { useLanguage } from "./LanguageProvider"
import { OperationNotice } from "./OperationNotice"
import { WorkspaceLoading } from "./WorkspaceLoading"

const endpoint = `${(process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(/\/+$/, "")}/api/admin/promotions/`
type Promo = { id: string; annee: number; cursus: string; niveau: string; annee_diplomation: number; archivee: boolean }
type Member = { id: string; nom: string; prenom: string; email: string; role: "STUDENT" | "TEACHER"; statut: string }
type Page<T> = { results: T[]; page: number; has_next: boolean }
const labels = {
  fr: { title: "Gestion des promotions", create: "Créer une promotion", year: "Année universitaire (début)", graduation: "Année de diplomation", course: "Cursus", level: "Niveau", open: "Affectations", loading: "Chargement…", error: "Opération impossible. Vérifiez les données et réessayez.", success: "Opération enregistrée.", empty: "Aucune promotion enregistrée.", members: "Affectations", noMembers: "Aucune affectation.", email: "Email du compte existant", role: "Rôle", STUDENT: "Étudiant", TEACHER: "Professeur", assign: "Affecter", remove: "Retirer", transfer: "Une nouvelle affectation étudiant remplace son affectation actuelle. L’historique est conservé. Confirmer ?", confirmRemove: "Retirer cette affectation ?", previous: "Précédent", next: "Suivant", archived: "Archivée", deletePromo: "Supprimer", confirmDelete: "Retirer cette promotion si elle ne contient plus de module ou d’affectation active ?", inUse: "Suppression impossible : cette promotion possède encore des modules ou des affectations actifs.", ACTIF: "Actif", DESACTIVE: "Désactivé", INVITE: "En attente" },
  en: { title: "Cohort management", create: "Create a cohort", year: "Academic year (start)", graduation: "Graduation year", course: "Program", level: "Level", open: "Show assignments", loading: "Loading…", error: "Operation failed. Check the data and try again.", success: "Operation saved.", empty: "No cohorts recorded.", members: "Assignments", noMembers: "No assignments.", email: "Existing account email", role: "Role", STUDENT: "Student", TEACHER: "Teacher", assign: "Assign", remove: "Remove", transfer: "A new student assignment replaces the current assignment. History is retained. Confirm?", confirmRemove: "Remove this assignment?", previous: "Previous", next: "Next", archived: "Archived", deletePromo: "Delete", confirmDelete: "Permanently delete this empty cohort?", inUse: "Cannot delete a cohort with modules or assignments, including past assignments. Data is preserved.", ACTIF: "Active", DESACTIVE: "Disabled", INVITE: "Pending" },
  ar: { title: "إدارة الأفواج", create: "إنشاء فوج", year: "بداية السنة الجامعية", graduation: "سنة التخرج", course: "المسلك", level: "المستوى", open: "عرض التعيينات", loading: "جار التحميل…", error: "تعذرت العملية. تحقق من البيانات وأعد المحاولة.", success: "تم حفظ العملية.", empty: "لا توجد أفواج مسجلة.", members: "التعيينات", noMembers: "لا توجد تعيينات.", email: "البريد الإلكتروني للحساب الموجود", role: "الدور", STUDENT: "طالب", TEACHER: "أستاذ", assign: "تعيين", remove: "إزالة", transfer: "يحل التعيين الجديد للطالب محل تعيينه الحالي مع الاحتفاظ بالسجل. هل تؤكد؟", confirmRemove: "إزالة هذا التعيين؟", previous: "السابق", next: "التالي", archived: "مؤرشف", deletePromo: "حذف", confirmDelete: "هل تريد حذف هذا الفوج الفارغ نهائياً؟", inUse: "لا يمكن حذف فوج له وحدات أو تعيينات سابقة أو حالية. تم الحفاظ على البيانات.", ACTIF: "نشط", DESACTIVE: "معطل", INVITE: "قيد الانتظار" },
} as const

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value)
}
function isPromo(value: unknown): value is Promo {
  return isRecord(value) && typeof value.id === "string" && typeof value.annee === "number" && typeof value.cursus === "string" && typeof value.niveau === "string" && typeof value.annee_diplomation === "number" && typeof value.archivee === "boolean"
}
function isMember(value: unknown): value is Member {
  return isRecord(value) && typeof value.id === "string" && typeof value.nom === "string" && typeof value.prenom === "string" && typeof value.email === "string" && (value.role === "STUDENT" || value.role === "TEACHER") && typeof value.statut === "string"
}
function isPage<T>(value: unknown, check: (entry: unknown) => entry is T, page: number): value is Page<T> {
  return isRecord(value) && Array.isArray(value.results) && value.results.every(check) && value.page === page && typeof value.has_next === "boolean"
}
function usePage<T>(token: string, page: number, revision: number, check: (entry: unknown) => entry is T, promotion = "") {
  const [loaded, setLoaded] = useState<{ key: string; data: Page<T> | null } | null>(null)
  const key = `${promotion}:${page}:${revision}`
  useEffect(() => {
    const controller = new AbortController()
    const params = new URLSearchParams({ page: String(page) })
    if (promotion) params.set("promotion", promotion)
    async function load() {
      let data: Page<T> | null = null
      try {
        const response = await fetch(`${endpoint}?${params}`, { headers: { Authorization: `Bearer ${token}` }, cache: "no-store", redirect: "error", signal: controller.signal })
        if (response.ok) {
          const body: unknown = await response.json()
          if (isPage(body, check, page)) data = body
        }
      } catch { /* fail closed */ }
      if (!controller.signal.aborted) setLoaded({ key, data })
    }
    void load()
    return () => controller.abort()
  }, [token, page, key, promotion, check])
  return loaded?.key === key ? loaded.data : undefined
}
function useMutation(token: string, onSuccess: () => void) {
  const [pending, setPending] = useState(false)
  const [notice, setNotice] = useState<"success" | "error" | "inUse" | null>(null)
  const operation = useRef<AbortController | null>(null)
  useEffect(() => () => operation.current?.abort(), [])
  async function submit(payload: Record<string, unknown>, validate: (body: unknown) => boolean) {
    if (operation.current) return
    const controller = new AbortController()
    operation.current = controller
    setPending(true); setNotice(null)
    try {
      const response = await fetch(endpoint, { method: "POST", headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" }, body: JSON.stringify(payload), cache: "no-store", redirect: "error", signal: controller.signal })
      const body: unknown = await response.json()
      if (controller.signal.aborted) return
      if (response.ok && validate(body)) { setNotice("success"); onSuccess() }
      else setNotice(isRecord(body) && body.code === "PROMOTION_IN_USE" ? "inUse" : "error")
    } catch { if (!controller.signal.aborted) setNotice("error") }
    finally { if (!controller.signal.aborted) { operation.current = null; setPending(false) } }
  }
  return { pending, notice, submit, dismiss:()=>setNotice(null) }
}
function Members({ token, promo }: { token: string; promo: Promo }) {
  const { locale } = useLanguage(); const t = labels[locale]
  const [email, setEmail] = useState("")
  const [role, setRole] = useState<"STUDENT" | "TEACHER">("STUDENT")
  const [accounts,setAccounts]=useState<Member[]>([]),[directoryError,setDirectoryError]=useState(false),[directoryLoading,setDirectoryLoading]=useState(true)
  useEffect(()=>{const controller=new AbortController();async function load(){setDirectoryLoading(true);setDirectoryError(false);setEmail("");setAccounts([]);try{const rows:Member[]=[];for(let page=1;page<=10000;page++){const r=await fetch(`${endpoint}?candidates=${role}&page=${page}`,{headers:{Authorization:`Bearer ${token}`},cache:"no-store",signal:controller.signal});if(!r.ok)throw Error("directory");const v=await r.json();if(!isPage(v,isMember,page))throw Error("directory");rows.push(...v.results);if(!v.has_next){if(!controller.signal.aborted)setAccounts(rows);return}}throw Error("directory limit")}catch{if(!controller.signal.aborted)setDirectoryError(true)}finally{if(!controller.signal.aborted)setDirectoryLoading(false)}}void load();return()=>controller.abort()},[token,role])
  const [page, setPage] = useState(1)
  const [revision, setRevision] = useState(0)
  const data = usePage(token, page, revision, isMember, promo.id)
  const mutation = useMutation(token, () => { setRevision(old => old + 1); setPage(1) })
  function apply(action: "assign" | "remove", identity: string, accountRole: "STUDENT" | "TEACHER") {
    if (promo.archivee || mutation.pending) return
    if (action === "remove" && !window.confirm(t.confirmRemove)) return
    if (action === "assign" && accountRole === "STUDENT" && !window.confirm(t.transfer)) return
    void mutation.submit({ action, promotion: promo.id, ...(action === "assign" ? { email: identity.trim() } : { user_id: identity }), role: accountRole }, body => isRecord(body) && body.ok === true)
  }
  return <section className="eq-feature space-y-4">
    <h3>{t.members} — {promo.cursus} / {promo.niveau} / {promo.annee_diplomation}</h3>
    {mutation.notice && <OperationNotice message={t[mutation.notice]} success={mutation.notice==="success"} onClose={mutation.dismiss}/>}
    {!promo.archivee && <form onSubmit={e => { e.preventDefault(); apply("assign", email, role) }} className="eq-user-form">
      <label>{t.email}<EqSelect required dir="ltr" value={email} disabled={directoryLoading||directoryError} onChange={e=>setEmail(e.target.value)}><option value="">{directoryLoading?t.loading:directoryError?t.error:"—"}</option>{accounts.map(a=><option key={a.id} value={a.email}>{a.email}</option>)}</EqSelect></label>
      <label>{t.role}<EqSelect value={role} onChange={e => setRole(e.target.value === "TEACHER" ? "TEACHER" : "STUDENT")}><option value="STUDENT">{t.STUDENT}</option><option value="TEACHER">{t.TEACHER}</option></EqSelect></label>
      <button type="submit" className="eq-user-primary" disabled={mutation.pending||!email||directoryLoading||directoryError}>{t.assign}</button>
    </form>}
    {data === undefined ? <WorkspaceLoading label={t.loading} compact /> : data === null ? <p role="alert">{t.error}</p> : !data.results.length ? <p>{t.noMembers}</p> : <div className="eq-user-table"><table><tbody>{data.results.map(m => <tr key={m.id}><td>{m.prenom} {m.nom}</td><td dir="ltr">{m.email}</td><td>{t[m.role]}</td><td>{m.statut === "ACTIF" || m.statut === "DESACTIVE" || m.statut === "INVITE" ? t[m.statut] : "—"}</td><td>{!promo.archivee && <button type="button" className="eq-user-secondary" disabled={mutation.pending} onClick={() => apply("remove", m.id, m.role)}>{t.remove}</button>}</td></tr>)}</tbody></table></div>}
    {data && <div className="eq-user-pagination"><button type="button" className="eq-user-secondary" disabled={page <= 1} onClick={() => setPage(p => p - 1)}>{t.previous}</button><span>{page}</span><button type="button" className="eq-user-secondary" disabled={!data.has_next} onClick={() => setPage(p => p + 1)}>{t.next}</button></div>}
  </section>
}

export function AdminPromotions({ token }: { token: string }) {
  const { locale } = useLanguage(); const t = labels[locale]
  const [year, setYear] = useState("")
  const [graduation, setGraduation] = useState("")
  const [course, setCourse] = useState("")
  const [level, setLevel] = useState("")
  const [page, setPage] = useState(1)
  const [revision, setRevision] = useState(0)
  const [selected, setSelected] = useState("")
  const data = usePage(token, page, revision, isPromo)
  const mutation = useMutation(token, () => { setRevision(old => old + 1); setPage(1); setSelected("") })
  const promo = data?.results.find(p => p.id === selected)
  function deletePromo(p: Promo) {
    if (mutation.pending || !window.confirm(`${t.confirmDelete}\n${p.cursus} / ${p.niveau} / ${p.annee}`)) return
    void mutation.submit({ action: "delete", promotion: p.id }, body => isRecord(body) && body.ok === true)
  }
  function create(e: FormEvent) {
    e.preventDefault()
    void mutation.submit({ action: "create", annee: Number(year), cursus: course.trim(), niveau: level.trim(), annee_diplomation: Number(graduation) }, isPromo)
  }
  return <section className="eq-users space-y-5">
    <h2 className="eq-page-title">{t.title}</h2>
    <form className="eq-feature space-y-4" onSubmit={create}>
      <h3>{t.create}</h3>
      {mutation.notice && <OperationNotice message={t[mutation.notice]} success={mutation.notice==="success"} onClose={mutation.dismiss}/>}
      <fieldset className="eq-user-form" disabled={mutation.pending}>
        <label>{t.year}<input type="number" required min={1900} max={2200} value={year} onChange={e => setYear(e.target.value)} /></label>
        <label>{t.graduation}<input type="number" required min={1901} max={2201} value={graduation} onChange={e => setGraduation(e.target.value)} /></label>
        <label>{t.course}<input required maxLength={100} value={course} onChange={e => setCourse(e.target.value)} /></label>
        <label>{t.level}<input required maxLength={30} value={level} onChange={e => setLevel(e.target.value)} /></label>
        <button type="submit" className="eq-user-primary">{t.create}</button>
      </fieldset>
    </form>
    <section className="eq-feature space-y-3">
      {data === undefined ? <WorkspaceLoading label={t.loading} compact /> : data === null ? <p role="alert">{t.error}</p> : !data.results.length ? <p>{t.empty}</p> : <div className="eq-user-table"><table><thead><tr><th>{t.course}</th><th>{t.level}</th><th>{t.year}</th><th>{t.graduation}</th><th>Actions</th></tr></thead><tbody>{data.results.map(p => <tr key={p.id}><td>{p.cursus}</td><td>{p.niveau}</td><td>{p.annee}–{p.annee + 1}</td><td>{p.annee_diplomation}</td><td><div className="eq-admin-cohort-actions">{p.archivee && <span>{t.archived} </span>}<button type="button" className="eq-user-secondary" onClick={() => setSelected(p.id)}>{t.open}</button><button type="button" className="eq-user-secondary" style={{color:"#b91c1c"}} disabled={mutation.pending} onClick={() => deletePromo(p)}>{t.deletePromo}</button></div></td></tr>)}</tbody></table></div>}
      {data && <div className="eq-user-pagination"><button type="button" className="eq-user-secondary" disabled={page <= 1} onClick={() => { setPage(p => p - 1); setSelected("") }}>{t.previous}</button><span>{page}</span><button type="button" className="eq-user-secondary" disabled={!data.has_next} onClick={() => { setPage(p => p + 1); setSelected("") }}>{t.next}</button></div>}
    </section>
    {promo && <Members key={promo.id} token={token} promo={promo} />}
  </section>
}
