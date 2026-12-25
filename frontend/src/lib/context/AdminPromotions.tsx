"use client"
import { EmptyState } from "./EmptyState"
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
  fr: { title: "Gestion des promotions", create: "Créer une promotion", year: "Année universitaire (début)", graduation: "Année de diplomation", level: "Niveau", reassign: "Réaffecter", addTo: "Ajouter à une promo", target: "Nouvelle promo", confirm: "Confirmer", cancel: "Annuler", exists: "Cette promotion existe déjà.", open: "Affectations", loading: "Chargement…", error: "Opération impossible. Vérifiez les données et réessayez.", success: "Opération enregistrée.", empty: "Aucune promotion enregistrée.", members: "Affectations", noMembers: "Aucune affectation.", email: "Email du compte existant", role: "Rôle", STUDENT: "Étudiant", TEACHER: "Professeur", assign: "Affecter", remove: "Retirer", transfer: "Une nouvelle affectation étudiant remplace son affectation actuelle. L’historique est conservé. Confirmer ?", confirmRemove: "Retirer cette affectation ?", previous: "Précédent", next: "Suivant", archived: "Archivée", deletePromo: "Supprimer", confirmDelete: "Retirer cette promotion si elle ne contient plus de module ou d’affectation active ?", inUse: "Suppression impossible : cette promotion possède encore des modules ou des affectations actifs.", ACTIF: "Actif", DESACTIVE: "Désactivé", INVITE: "En attente" },
  en: { title: "Cohort management", create: "Create a cohort", year: "Academic year (start)", graduation: "Graduation year", level: "Level", reassign: "Reassign", addTo: "Add to a cohort", target: "New cohort", confirm: "Confirm", cancel: "Cancel", exists: "This cohort already exists.", open: "Show assignments", loading: "Loading…", error: "Operation failed. Check the data and try again.", success: "Operation saved.", empty: "No cohorts recorded.", members: "Assignments", noMembers: "No assignments.", email: "Existing account email", role: "Role", STUDENT: "Student", TEACHER: "Teacher", assign: "Assign", remove: "Remove", transfer: "A new student assignment replaces the current assignment. History is retained. Confirm?", confirmRemove: "Remove this assignment?", previous: "Previous", next: "Next", archived: "Archived", deletePromo: "Delete", confirmDelete: "Permanently delete this empty cohort?", inUse: "Cannot delete a cohort with modules or assignments, including past assignments. Data is preserved.", ACTIF: "Active", DESACTIVE: "Disabled", INVITE: "Pending" },
  ar: { title: "إدارة الأفواج", create: "إنشاء فوج", year: "بداية السنة الجامعية", graduation: "سنة التخرج", level: "المستوى", reassign: "إعادة تعيين", addTo: "إضافة إلى فوج", target: "الفوج الجديد", confirm: "تأكيد", cancel: "إلغاء", exists: "هذا الفوج موجود بالفعل.", open: "عرض التعيينات", loading: "جار التحميل…", error: "تعذرت العملية. تحقق من البيانات وأعد المحاولة.", success: "تم حفظ العملية.", empty: "لا توجد أفواج مسجلة.", members: "التعيينات", noMembers: "لا توجد تعيينات.", email: "البريد الإلكتروني للحساب الموجود", role: "الدور", STUDENT: "طالب", TEACHER: "أستاذ", assign: "تعيين", remove: "إزالة", transfer: "يحل التعيين الجديد للطالب محل تعيينه الحالي مع الاحتفاظ بالسجل. هل تؤكد؟", confirmRemove: "إزالة هذا التعيين؟", previous: "السابق", next: "التالي", archived: "مؤرشف", deletePromo: "حذف", confirmDelete: "هل تريد حذف هذا الفوج الفارغ نهائياً؟", inUse: "لا يمكن حذف فوج له وحدات أو تعيينات سابقة أو حالية. تم الحفاظ على البيانات.", ACTIF: "نشط", DESACTIVE: "معطل", INVITE: "قيد الانتظار" },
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
  const [notice, setNotice] = useState<"success" | "error" | "inUse" | "exists" | null>(null)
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
      else setNotice(isRecord(body) && body.code === "PROMOTION_IN_USE" ? "inUse" : isRecord(body) && body.code === "PROMOTION_EXISTS" ? "exists" : "error")
    } catch { if (!controller.signal.aborted) setNotice("error") }
    finally { if (!controller.signal.aborted) { operation.current = null; setPending(false) } }
  }
  return { pending, notice, submit, dismiss:()=>setNotice(null) }
}
// Rentree en septembre : le niveau se deduit de l'annee de diplomation.
const now = new Date()
const academicStart = now.getMonth() >= 8 ? now.getFullYear() : now.getFullYear() - 1
const levels = ["CI 3", "CI 2", "CI 1", "CPI 2", "CPI 1"]
const levelName = (p: Promo) => `${p.cursus} ${p.niveau}`.trim()

function Members({ token, promo, others }: { token: string; promo: Promo; others: Promo[] }) {
  const { locale } = useLanguage(); const t = labels[locale]
  const [email, setEmail] = useState("")
  const [role, setRole] = useState<"STUDENT" | "TEACHER">("STUDENT")
  const [accounts,setAccounts]=useState<Member[]>([]),[directoryError,setDirectoryError]=useState(false),[directoryLoading,setDirectoryLoading]=useState(true)
  useEffect(()=>{const controller=new AbortController();async function load(){setDirectoryLoading(true);setDirectoryError(false);setEmail("");setAccounts([]);try{const rows:Member[]=[];for(let page=1;page<=10000;page++){const r=await fetch(`${endpoint}?candidates=${role}&page=${page}`,{headers:{Authorization:`Bearer ${token}`},cache:"no-store",signal:controller.signal});if(!r.ok)throw Error("directory");const v=await r.json();if(!isPage(v,isMember,page))throw Error("directory");rows.push(...v.results);if(!v.has_next){if(!controller.signal.aborted)setAccounts(rows);return}}throw Error("directory limit")}catch{if(!controller.signal.aborted)setDirectoryError(true)}finally{if(!controller.signal.aborted)setDirectoryLoading(false)}}void load();return()=>controller.abort()},[token,role])
  const [page, setPage] = useState(1)
  const [revision, setRevision] = useState(0)
  const data = usePage(token, page, revision, isMember, promo.id)
  const [moving, setMoving] = useState<Member | null>(null)
  const [target, setTarget] = useState("")
  const mutation = useMutation(token, () => { setRevision(old => old + 1); setPage(1); setMoving(null) })
  function apply(action: "assign" | "remove", identity: string, accountRole: "STUDENT" | "TEACHER") {
    if (promo.archivee || mutation.pending) return
    if (action === "remove" && !window.confirm(t.confirmRemove)) return
    if (action === "assign" && accountRole === "STUDENT" && !window.confirm(t.transfer)) return
    void mutation.submit({ action, promotion: promo.id, ...(action === "assign" ? { email: identity.trim() } : { user_id: identity }), role: accountRole }, body => isRecord(body) && body.ok === true)
  }
  function startMove(member: Member) {
    // Par defaut : la promotion qui suit (cas d'un redoublement).
    const next = others.find(p => p.annee_diplomation === promo.annee_diplomation + 1) ?? others[0]
    setMoving(member); setTarget(next?.id ?? "")
  }
  function move() {
    if (!moving || !target || mutation.pending) return
    void mutation.submit({ action: "assign", promotion: target, email: moving.email, role: moving.role }, body => isRecord(body) && body.ok === true)
  }
  return <section className="eq-feature space-y-4">
    <h3>{t.members} — Promo {promo.annee_diplomation} · {levelName(promo)}</h3>
    {mutation.notice && <OperationNotice message={t[mutation.notice]} success={mutation.notice==="success"} onClose={mutation.dismiss}/>}
    {!promo.archivee && <form onSubmit={e => { e.preventDefault(); apply("assign", email, role) }} className="eq-user-form">
      <label>{t.email}<EqSelect required dir="ltr" value={email} disabled={directoryLoading||directoryError} onChange={e=>setEmail(e.target.value)}><option value="">{directoryLoading?t.loading:directoryError?t.error:"—"}</option>{accounts.map(a=><option key={a.id} value={a.email}>{a.email}</option>)}</EqSelect></label>
      <label>{t.role}<EqSelect value={role} onChange={e => setRole(e.target.value === "TEACHER" ? "TEACHER" : "STUDENT")}><option value="STUDENT">{t.STUDENT}</option><option value="TEACHER">{t.TEACHER}</option></EqSelect></label>
      <button type="submit" className="eq-user-primary" disabled={mutation.pending||!email||directoryLoading||directoryError}>{t.assign}</button>
    </form>}
    {data === undefined ? <WorkspaceLoading label={t.loading} compact /> : data === null ? <p role="alert">{t.error}</p> : !data.results.length ? <EmptyState title={t.noMembers} /> : <div className="eq-user-table"><table><tbody>{data.results.map(m => <tr key={m.id}><td>{m.prenom} {m.nom}</td><td dir="ltr">{m.email}</td><td>{t[m.role]}</td><td>{m.statut === "ACTIF" || m.statut === "DESACTIVE" || m.statut === "INVITE" ? t[m.statut] : "—"}</td><td>{!promo.archivee && <div className="eqx-actions">{others.length > 0 && <button type="button" className="eqx-link" disabled={mutation.pending} onClick={() => startMove(m)}>{m.role === "STUDENT" ? t.reassign : t.addTo}</button>}<button type="button" className="eqx-link eqx-danger" disabled={mutation.pending} onClick={() => apply("remove", m.id, m.role)}>{t.remove}</button></div>}</td></tr>)}</tbody></table></div>}
    {moving && <div className="eqx-move"><strong>{moving.prenom} {moving.nom}</strong><label>{t.target}<EqSelect value={target} onChange={e => setTarget(e.target.value)}>{others.map(p => <option key={p.id} value={p.id}>{`Promo ${p.annee_diplomation} · ${levelName(p)}`}</option>)}</EqSelect></label><button type="button" className="eqx-link" disabled={!target || mutation.pending} onClick={move}>{t.confirm}</button><button type="button" className="eqx-link eqx-muted" onClick={() => setMoving(null)}>{t.cancel}</button></div>}
    {data && (page > 1 || data.has_next) && <div className="eq-user-pagination"><button type="button" className="eq-user-secondary" disabled={page <= 1} onClick={() => setPage(p => p - 1)}>{t.previous}</button><span>{page}</span><button type="button" className="eq-user-secondary" disabled={!data.has_next} onClick={() => setPage(p => p + 1)}>{t.next}</button></div>}
  </section>
}

export function AdminPromotions({ token }: { token: string }) {
  const { locale } = useLanguage(); const t = labels[locale]
  const [graduation, setGraduation] = useState("")
  const [page, setPage] = useState(1)
  const [revision, setRevision] = useState(0)
  const [selected, setSelected] = useState("")
  const data = usePage(token, page, revision, isPromo)
  const mutation = useMutation(token, () => { setRevision(old => old + 1); setPage(1); setSelected(""); setGraduation("") })
  const promo = data?.results.find(p => p.id === selected)
  function deletePromo(p: Promo) {
    if (mutation.pending || !window.confirm(`${t.confirmDelete}\nPromo ${p.annee_diplomation}`)) return
    void mutation.submit({ action: "delete", promotion: p.id }, body => isRecord(body) && body.ok === true)
  }
  function create(e: FormEvent) {
    e.preventDefault()
    void mutation.submit({ action: "create", annee_diplomation: Number(graduation) }, isPromo)
  }
  return <section className="eq-users space-y-5">
    <h2 className="eq-page-title">{t.title}</h2>
    {mutation.notice && <OperationNotice message={t[mutation.notice]} success={mutation.notice==="success"} onClose={mutation.dismiss}/>}
    <form className="eq-feature eqx-promo-create" onSubmit={create}>
      <label>{t.graduation}<EqSelect value={graduation} onChange={e => setGraduation(e.target.value)}><option value="">—</option>{levels.map((level, i) => <option key={level} value={String(academicStart + i + 1)}>{`${academicStart + i + 1} · ${level}`}</option>)}</EqSelect></label>
      <button type="submit" className="eq-user-primary" disabled={mutation.pending || !graduation}>{t.create}</button>
    </form>
    <section className="eq-feature space-y-3">
      {data === undefined ? <WorkspaceLoading label={t.loading} compact /> : data === null ? <p role="alert">{t.error}</p> : !data.results.length ? <EmptyState title={t.empty} /> : <ul className="eqx-promos">{data.results.map(p => <li key={p.id} data-selected={p.id === selected}><strong>Promo {p.annee_diplomation}</strong><span className="eqx-level">{levelName(p)}</span><div className="eqx-actions">{p.archivee && <span>{t.archived}</span>}<button type="button" className="eqx-link" onClick={() => setSelected(p.id)}>{t.open}</button><button type="button" className="eqx-link eqx-danger" disabled={mutation.pending} onClick={() => deletePromo(p)}>{t.deletePromo}</button></div></li>)}</ul>}
      {data && (page > 1 || data.has_next) && <div className="eq-user-pagination"><button type="button" className="eqx-link" disabled={page <= 1} onClick={() => { setPage(p => p - 1); setSelected("") }}>{t.previous}</button><span>{page}</span><button type="button" className="eqx-link" disabled={!data.has_next} onClick={() => { setPage(p => p + 1); setSelected("") }}>{t.next}</button></div>}
    </section>
    {promo && <Members key={promo.id} token={token} promo={promo} others={data?.results.filter(p => p.id !== promo.id && !p.archivee) ?? []} />}
  </section>
}
