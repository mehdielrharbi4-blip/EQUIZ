"use client"
import { EmptyState } from "./EmptyState"
import { alignCollaboratorsHeader } from "./collabAlign"
import { EqSelect } from "@/components/ui/EqSelect"
import { EqModal } from "./EqModal"

import { useEffect, useRef, useState } from "react"
import type { FormEvent } from "react"
import { useLanguage } from "./LanguageProvider"
import { WorkspaceLoading } from "./WorkspaceLoading"
import { emptyMembership, membershipPayload, ModuleMembership, ModuleMembershipSettings } from "./ModulePeople"
import { ChapterDocuments } from "./ChapterDocuments"
import { IconPicker } from "./IconPicker"
import { OrientationPicker, orientationLabels, defaultOrientations } from "./QuizOrientations"
import { RecentDocuments } from "./RecentDocuments"
import { ChoiceIcon } from "./QuizChoice"
import "./chapter-list.css"

export type WorkspaceMode = "modules" | "chapters" | "documents"
type Role = "ADMIN" | "TEACHER" | "STUDENT"
type Labels = Record<"FR" | "EN" | "AR", string>
type Catalog = { version: 2; module_icons: { icon: string; labels: Labels }[]; choices_per_question: 4 }
type Promo = { id: string; cursus: string; niveau: string; annee_diplomation: number }
type ModuleRow = { id: string; titre: string; code: string; promotion: Promo; enseignant: { nom: string; prenom: string }; icone?: string; nombre_chapitres?: number; nombre_etudiants?: number; orientations?:string[]; is_owner?: boolean }
type Chapter = { id: string; titre: string }
const base = (process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(/\/+$/, "") + "/api/"
const words = {
 fr: { createChapter:"Créer un chapitre", chapterTitle:"Titre du chapitre", chapterCreated:"Chapitre créé.", removeModule:"Supprimer le module", confirmModule:"Retirer ce module et rendre ses chapitres inaccessibles aux étudiants ?", moduleRemoved:"Module retiré.", modules:"Mes modules", admin:"Gestion des modules", student:"Choisir un module", create:"Créer un module", config:"Configuration du Module",   name:"Nom du module", code:"Code module", promo:"Promotion cible", icon:"Icône",  back:"Retour",       save:"Enregistrer", saved:"Module créé", pending:"Créez un chapitre puis déposez vos PDF dans Documents.", empty:"Aucun module actif.", noPromo:"Aucune promotion autorisée.", choose:"Sélectionner", loading:"Chargement…", error:"Opération impossible. Réessayez.", retry:"Réessayer", chapters:"Supports de cours", noChapter:"Aucun chapitre disponible.", removeChapter:"Supprimer le chapitre", confirmChapter:"Retirer ce chapitre ? Il ne sera plus accessible aux étudiants.", chapterRemoved:"Chapitre retiré.", teacher:"Responsable", archive:"Retirer du catalogue", confirm:"Retirer ce module du catalogue ?", doc:"Ajouter un support", later:"Disponible dans une livraison ultérieure", stats:"Statistiques", updated:"Module enregistré.", cancel:"Annuler",  supports:"supports", titleHint:"ex: Algorithmique et Structures de Données" },
 en: { createChapter:"Create chapter", chapterTitle:"Chapter title", chapterCreated:"Chapter created.", removeModule:"Delete module", confirmModule:"Remove this module and hide its chapters from students?", moduleRemoved:"Module removed.", modules:"My modules", admin:"Module management", student:"Choose a module", create:"Create module", config:"Module configuration",   name:"Module name", code:"Module code", promo:"Target cohort", icon:"Icon",  back:"Back",       save:"Save", saved:"Module created", pending:"Create a chapter, then upload your PDFs in Documents.", empty:"No active modules.", noPromo:"No authorized cohorts.", choose:"Select", loading:"Loading…", error:"Operation failed. Try again.", retry:"Retry", chapters:"Course documents", noChapter:"No chapters available.", removeChapter:"Delete chapter", confirmChapter:"Remove this chapter? Students will no longer have access.", chapterRemoved:"Chapter removed.", teacher:"Instructor", archive:"Remove from catalog", confirm:"Remove this module from the catalog?", doc:"Add a document", later:"Available in a later delivery", stats:"Statistics", updated:"Module saved.", cancel:"Cancel",  supports:"documents", titleHint:"e.g. Algorithms and data structures" },
 ar: { createChapter:"إنشاء فصل", chapterTitle:"عنوان الفصل", chapterCreated:"تم إنشاء الفصل.", removeModule:"حذف الوحدة", confirmModule:"إزالة هذه الوحدة ومنع الطلاب من الوصول إلى فصولها؟", moduleRemoved:"تم حذف الوحدة.", modules:"وحداتي", admin:"إدارة الوحدات", student:"اختيار الوحدة", create:"إنشاء وحدة", config:"تهيئة الوحدة",   name:"اسم الوحدة", code:"رمز الوحدة", promo:"الفوج المستهدف", icon:"الأيقونة",  back:"رجوع",       save:"حفظ", saved:"تم إنشاء الوحدة", pending:"أنشئ فصلا ثم ارفع ملفات PDF في الوثائق.", empty:"لا توجد وحدات نشطة.", noPromo:"لا توجد أفواج مسموحة.", choose:"اختر", loading:"جار التحميل…", error:"تعذرت العملية. أعد المحاولة.", retry:"إعادة المحاولة", chapters:"وثائق الدروس", noChapter:"لا توجد فصول متاحة.", removeChapter:"حذف الفصل", confirmChapter:"إزالة هذا الفصل؟ لن يعود متاحاً للطلاب.", chapterRemoved:"تم حذف الفصل.", teacher:"الأستاذ المسؤول", archive:"إزالة من الفهرس", confirm:"هل تريد إزالة هذه الوحدة من الفهرس؟", doc:"إضافة وثيقة", later:"متاح في مرحلة لاحقة", stats:"الإحصائيات", updated:"تم حفظ الوحدة.", cancel:"إلغاء",  supports:"وثائق", titleHint:"مثال: الخوارزميات وهياكل البيانات" },
} as const
const sectionWords = {
 fr:{chapters:"Chapitres",documents:"Documents pédagogiques",modules:"Mes modules",selectModule:"Module",selectChapter:"Chapitre",pickModule:"Choisissez un module",pickChapter:"Choisissez un chapitre",summary:"Informations générales",chapterCount:"Nombre de chapitres",openChapters:"Accéder aux chapitres",openDocuments:"Accéder aux documents"},
 en:{chapters:"Chapters",documents:"Course documents",modules:"My modules",selectModule:"Module",selectChapter:"Chapter",pickModule:"Choose a module",pickChapter:"Choose a chapter",summary:"General information",chapterCount:"Number of chapters",openChapters:"Go to chapters",openDocuments:"Go to documents"},
 ar:{chapters:"الفصول",documents:"الوثائق التعليمية",modules:"وحداتي",selectModule:"الوحدة",selectChapter:"الفصل",pickModule:"اختر وحدة",pickChapter:"اختر فصلا",summary:"معلومات عامة",chapterCount:"عدد الفصول",openChapters:"الانتقال إلى الفصول",openDocuments:"الانتقال إلى الوثائق"},
} as const
const language = {fr:"FR", en:"EN", ar:"AR"} as const
function record(v: unknown): v is Record<string, unknown> { return typeof v === "object" && v !== null && !Array.isArray(v) }
function uuid(v: unknown): v is string { return typeof v === "string" && /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(v) }
function promo(v: unknown): v is Promo { return record(v) && uuid(v.id) && typeof v.cursus === "string" && typeof v.niveau === "string" && typeof v.annee_diplomation === "number" }
function moduleRow(v: unknown): v is ModuleRow { return record(v) && uuid(v.id) && typeof v.titre === "string" && typeof v.code === "string" && promo(v.promotion) && record(v.enseignant) && typeof v.enseignant.nom === "string" && typeof v.enseignant.prenom === "string" && (v.icone === undefined || typeof v.icone === "string") && (v.nombre_chapitres === undefined || typeof v.nombre_chapitres === "number") }
function chapter(v: unknown): v is Chapter { return record(v) && uuid(v.id) && typeof v.titre === "string" }
function labels(v: unknown): v is Labels { return record(v) && ["FR", "EN", "AR"].every(k => typeof v[k] === "string") }
function catalog(v: unknown): v is Catalog { return record(v) && v.version === 2 && v.choices_per_question === 4 && Array.isArray(v.module_icons) && v.module_icons.length === 15 && v.module_icons.every(x => record(x) && typeof x.icon === "string" && labels(x.labels)) }
async function request(token: string, path: string, signal: AbortSignal, method = "GET", payload?: unknown): Promise<unknown> {
 const res = await fetch(base + path, { method, headers: { Authorization: `Bearer ${token}`, Accept:"application/json", ...(payload === undefined ? {} : {"Content-Type":"application/json"}) }, ...(payload === undefined ? {} : {body: JSON.stringify(payload)}), signal, cache:"no-store", redirect:"error" })
 if (!res.ok) throw Error("Request failed")
 return res.status === 204 ? null : res.json()
}
async function list<T>(token: string, path: string, signal: AbortSignal, validate: (x: unknown) => x is T) {
 const out: T[] = []
 for (let page = 1; page <= 10000; page++) {
  const data = await request(token, `${path}?page=${page}`, signal)
  if (!record(data) || data.page !== page || typeof data.has_next !== "boolean" || !Array.isArray(data.results) || !data.results.every(validate)) throw Error("Invalid page")
  out.push(...data.results)
  if (!data.has_next) return out
 }
 throw Error("Page limit")
}
function promoLabel(p: Promo) { return `Promo ${p.annee_diplomation} · ${p.cursus} ${p.niveau}`.trim() }
type Loaded = { modules: ModuleRow[]; catalog: Catalog | null; promos: Promo[] }
export function ModuleWorkspace({ role, token, mode: requestedMode = "modules", initialModuleId, initialChapterId, onOpenSection }: { role: Role; token: string; mode?: WorkspaceMode; initialModuleId?: string; initialChapterId?: string; onOpenSection?: (mode: WorkspaceMode | "assignments", id?: string, chapterId?:string) => void }) {
 const mode = role === "ADMIN" ? "modules" : requestedMode
 const {locale} = useLanguage(); const t = words[locale]; const w = sectionWords[locale]; const lang = language[locale]
 const heading = mode === "modules" ? (role === "ADMIN" ? t.admin : role === "TEACHER" ? t.modules : w.modules) : w[mode]
 const initial = useRef(initialModuleId)
 const [revision, setRevision] = useState(0)
 const [load, setLoad] = useState<{revision: number; data: Loaded | null} | null>(null)
 const [screen, setScreen] = useState<"list"|"info"|"detail"|"created">("list")
 const [draft, setDraft] = useState({titre:"", code:"", promotion:"", icone:"",types_autorises:defaultOrientations("")})
 const [membership, setMembership] = useState(emptyMembership)
 const [active, setActive] = useState<ModuleRow | null>(null)
 const [orientationDraft,setOrientationDraft]=useState<string[]>([])
 const [settingsOpen,setSettingsOpen]=useState(false)
 useEffect(()=>{setOrientationDraft(active?.orientations??[])},[active])
 const [chapters, setChapters] = useState<{id:string; data: Chapter[] | null} | null>(null)
 const [chapterTitle, setChapterTitle] = useState("")
 const [documentChapter, setDocumentChapter] = useState(initialChapterId??"")
 const [creatingChapter,setCreatingChapter]=useState(false)
 const [documentView,setDocumentView]=useState<"library"|"upload">("library")
 const [historyRevision,setHistoryRevision]=useState(0)
 const ui={fr:{all:"Tous les chapitres",upload:"Déposer un PDF",library:"Retour aux documents",create:"Nouveau chapitre",existing:"Chapitres existants"},en:{all:"All chapters",upload:"Upload a PDF",library:"Back to documents",create:"New chapter",existing:"Existing chapters"},ar:{all:"جميع الفصول",upload:"رفع ملف PDF",library:"العودة إلى الوثائق",create:"فصل جديد",existing:"الفصول الموجودة"}}[locale]
 const [busy, setBusy] = useState(false); const [notice, setNotice] = useState<"error"|"updated"|"chapterRemoved"|"chapterCreated"|"moduleRemoved"|null>(null)
 const operation = useRef<AbortController | null>(null)
 const scope = role.toLowerCase()
 useEffect(() => { alignCollaboratorsHeader();
  const c = new AbortController()
  async function run() {
   try {
    const [modules, raw, promos] = await Promise.all([list(token, `${scope}/modules/`, c.signal, moduleRow), role !== "TEACHER" || mode !== "modules" ? null : request(token,"academics/catalog/",c.signal), role === "TEACHER" && mode === "modules" ? list(token,"teacher/promotions/",c.signal,promo) : []])
    if (role === "TEACHER" && mode === "modules" && !catalog(raw)) throw Error("Invalid catalog")
    if (!c.signal.aborted) {
     setLoad({revision, data:{modules, catalog:catalog(raw)?raw:null, promos}})
     if (initial.current) {
      const match = modules.find(m=>m.id===initial.current)
      initial.current = undefined
      if (match) {setActive(match);setScreen("detail")}
     }
    }
   } catch { if (!c.signal.aborted) setLoad({revision,data:null}) }
  }
  void run(); return () => c.abort()
 }, [role, scope, token, revision, mode])
 useEffect(() => {
  if (!active || role === "ADMIN" || screen !== "detail") return
  const c = new AbortController(); const id = active.id
  void list(token,`${scope}/modules/${id}/chapters/`,c.signal,chapter).then(data => {if (!c.signal.aborted) setChapters({id,data})}).catch(() => {if (!c.signal.aborted) setChapters({id,data:null})})
  return () => c.abort()
 }, [active, role, scope, screen, token, revision, mode])
 useEffect(() => () => operation.current?.abort(), [])
 const data = load?.revision === revision ? load.data : undefined
 function goList() {setSettingsOpen(false);setScreen("list");setActive(null);setNotice(null);setDocumentChapter("");setCreatingChapter(false);setDocumentView("library")}
 function backToModules() {goList();onOpenSection?.("modules")}
 function start() {setMembership(emptyMembership);setDraft({titre:"",code:"",promotion:data?.promos[0]?.id || "",icone:data?.catalog?.module_icons[0]?.icon || "",types_autorises:defaultOrientations(data?.catalog?.module_icons[0]?.icon || "")});setNotice(null);setScreen("info")}
  function details(m: ModuleRow) {setSettingsOpen(false);setDocumentChapter("");setCreatingChapter(false);setDocumentView("library");setChapterTitle("");setActive(m);setNotice(null);setChapters(null);setScreen("detail")}
 async function mutate(method: string, path: string, payload?: unknown) {
  if (operation.current) return
  const c = new AbortController(); operation.current = c; setBusy(true);setNotice(null)
  try {
   const response = await request(token,path,c.signal,method,payload)
   if (c.signal.aborted) return
   if (method === "DELETE") {
    if (response !== null) throw Error("Invalid response")
    if (path.includes("/chapters/")) { setChapters(null); setNotice("chapterRemoved") }
    else {goList();setNotice("moduleRemoved")}
   }
   else if (method === "POST" && path.endsWith("/chapters/")) {
    if (!chapter(response)) throw Error("Invalid response")
    setChapterTitle("");setCreatingChapter(false);setChapters(null);setNotice("chapterCreated")
   }
   else {if (!moduleRow(response)) throw Error("Invalid response"); setActive(response); setScreen(method === "POST" ? "created" : "detail"); if (method !== "POST") {setNotice("updated");setSettingsOpen(false)}}
   setRevision(n=>n+1)
  } catch {if (!c.signal.aborted) setNotice("error")}
  finally {if (!c.signal.aborted) {operation.current=null;setBusy(false)}}
 }
 function info(e: FormEvent) {e.preventDefault();if (!draft.titre.trim() || !/^[A-Za-z0-9_-]+$/.test(draft.code.trim()) || !data?.promos.some(p=>p.id===draft.promotion) || !data.catalog?.module_icons.some(i=>i.icon===draft.icone)) return;void mutate("POST","teacher/modules/",{...draft,...membershipPayload(membership),titre:draft.titre.trim(),code:draft.code.trim()})}
 const back = <button type="button" className="v8-secondary" disabled={busy} onClick={goList}>{t.modules}</button>
 if (data === undefined) return <section className="v8-workspace" aria-label={heading}><div className="v8-header"><h2 className="eq-page-title">{heading}</h2></div><WorkspaceLoading label={t.loading} /></section>
 if (data === null) return <div className="v8-workspace"><p role="alert">{t.error}</p><button className="v8-secondary" onClick={()=>setRevision(n=>n+1)}>{t.retry}</button></div>
 return <section className="v8-workspace" aria-label={heading}>
 <EqModal open={Boolean(notice)} severity={notice === "error" ? "error" : "info"} title="Information" onClose={() => setNotice(null)}>{notice ? t[notice] : null}</EqModal>
 {mode !== "modules" && screen === "list" && <><div className="v8-header"><h2 className="eq-page-title">{heading}</h2></div><div className="v8-card">{!data.modules.length?<EmptyState title={t.empty}/>:<label className="v8-field">{w.selectModule}<EqSelect value="" onChange={e=>{const m=data.modules.find(x=>x.id===e.target.value);if(m)details(m)}}><option value="">{w.pickModule}</option>{data.modules.map(m=><option key={m.id} value={m.id}>{m.icone || "📘"} {m.titre} ({m.code})</option>)}</EqSelect></label>}</div></>}
 {mode === "modules" && screen === "list" && <><div className="v8-header"><h2 className="eq-page-title">{heading}</h2>{role === "TEACHER" && <button className="v8-primary v8-auto" disabled={!data.promos.length} onClick={start}>+ {t.create}</button>}</div>{role === "TEACHER"&&!data.promos.length&&<p>{t.noPromo}</p>}
 {!data.modules.length ? <div className="v8-card"><EmptyState title={t.empty}/></div> : role === "ADMIN" ? <div className="eq-user-table v8-card"><table><thead><tr><th>{t.name}</th><th>{t.code}</th><th>{t.teacher}</th><th>{t.promo}</th><th>Action</th></tr></thead><tbody>{data.modules.map(m=><tr key={m.id}><td><span aria-hidden="true">{m.icone || "📘"} </span>{m.titre}</td><td>{m.code}</td><td>{m.enseignant.prenom} {m.enseignant.nom}</td><td>{promoLabel(m.promotion)}</td><td><button type="button" className="eqx-link eqx-danger" disabled={busy} onClick={()=>{if(window.confirm(t.confirm)) void mutate("DELETE",`admin/modules/${m.id}/`)}}>{t.archive}</button></td></tr>)}</tbody></table></div> : <div className="v8-grid eq-module-grid">{data.modules.map(m=><button key={m.id} type="button" className="v8-card v8-option eq-module-tile" onClick={()=>details(m)}><div className="v8-header"><span className="v8-emoji">{m.icone}</span><span className="v8-badge v8-blue">{m.code}</span></div><h3>{m.titre}</h3><p>{role === "TEACHER"?promoLabel(m.promotion):`${m.enseignant.prenom} ${m.enseignant.nom}`} · {m.nombre_chapitres ?? 0} {w.chapters.toLocaleLowerCase(locale)}</p></button>)}</div>}</>}
 {role === "TEACHER"&&screen === "info"&&<div className="eqx-module"><nav className="eq-breadcrumb" aria-label={w.modules}><button type="button" onClick={backToModules}>{w.modules}</button><span aria-hidden="true">/</span><span aria-current="page">{t.create}</span></nav><div className="v8-header"><h2 className="eq-page-title">{t.config}</h2></div><form className="v8-card eq-module-create-form" onSubmit={info}><div className="v8-field"><label htmlFor="eqx-module-name">{t.name}</label><div className="eqx-name"><IconPicker label={t.icon} value={draft.icone} options={data.catalog?.module_icons.map(i=>({icon:i.icon,label:i.labels[lang]}))??[]} onChange={icone=>setDraft({...draft,icone,types_autorises:defaultOrientations(icone)})}/><input id="eqx-module-name" required maxLength={180} value={draft.titre} placeholder={t.titleHint} onChange={e=>setDraft({...draft,titre:e.target.value})}/></div></div><label className="v8-field">{t.code}<input required maxLength={64} pattern={"[A-Za-z0-9_\\-]+"} dir="ltr" placeholder="CS201" value={draft.code} onChange={e=>setDraft({...draft,code:e.target.value})}/></label><label className="v8-field">{t.promo}<EqSelect required value={draft.promotion} onChange={e=>{setDraft({...draft,promotion:e.target.value});setMembership(emptyMembership)}}>{data.promos.map(p=><option key={p.id} value={p.id}>{promoLabel(p)}</option>)}</EqSelect></label>{draft.promotion && <ModuleMembership key={draft.promotion} token={token} scope={`promotion=${draft.promotion}`} value={membership} onChange={setMembership}/>}<OrientationPicker allowed={Object.keys(orientationLabels)} value={draft.types_autorises} onChange={v=>setDraft({...draft,types_autorises:v})}/><button className="v8-primary" type="submit" disabled={busy||!draft.types_autorises.length}>{t.save}</button></form></div>}
 {screen === "created"&&active&&<div className="v8-card v8-confirm"><h2>{t.saved}</h2><p>{active.titre}</p><p>{t.pending}</p>{back}{onOpenSection&&<button className="v8-primary" onClick={()=>onOpenSection("chapters",active.id)}>{w.openChapters}</button>}</div>}
 {screen === "detail"&&active&&role==="STUDENT"&&mode==="modules"&&<>
  <nav className="eq-breadcrumb" aria-label={w.modules}>
   <button type="button" onClick={backToModules}>{w.modules}</button><span aria-hidden="true">/</span>
   {documentChapter?<><button type="button" onClick={()=>setDocumentChapter("")}>{active.titre}</button><span aria-hidden="true">/</span><span aria-current="page">{chapters?.data?.find(c=>c.id===documentChapter)?.titre??w.selectChapter}</span></>:<span aria-current="page">{active.titre}</span>}
  </nav>
  <header className="eq-module-heading"><div><h2>{documentChapter?chapters?.data?.find(c=>c.id===documentChapter)?.titre??w.documents:active.titre}</h2><p>{active.code} · {active.enseignant.prenom} {active.enseignant.nom}</p></div></header>
  {chapters?.id!==active.id?<WorkspaceLoading label={t.loading}/>:chapters.data===null?<div role="alert">{t.error} <button className="v8-secondary v8-auto" onClick={()=>{setChapters(null);setRevision(n=>n+1)}}>{t.retry}</button></div>:!chapters.data.length?<div className="v8-card"><EmptyState title={t.noChapter}/></div>:documentChapter&&chapters.data.some(c=>c.id===documentChapter)?<ChapterDocuments key={`${active.id}:${documentChapter}`} role="STUDENT" token={token} moduleId={active.id} chapterId={documentChapter} standalone view="library"/>:<section className="v8-card eq-module-chapters"><h3>{w.chapters}</h3><ul>{chapters.data.map(c=><li key={c.id}><button className="eq-chapter-link" type="button" onClick={()=>setDocumentChapter(c.id)}><svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.6"><path d="M3 5h7l2 3h9v12H3z"/></svg><span>{c.titre}</span><svg className="eq-forward-icon" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8"><path d="m9 5 7 7-7 7"/></svg></button></li>)}</ul></section>}
 </>}
 {screen === "detail"&&active&&role!=="ADMIN"&&!(role==="STUDENT"&&mode==="modules")&&<>
  <nav className="eq-breadcrumb eq-teacher-crumb" aria-label={w.modules}>
  <button type="button" onClick={backToModules}>{w.modules}</button><span aria-hidden="true">/</span>
  {mode==="modules"
    ? <span aria-current="page">{active.titre}</span>
    : <><button type="button" onClick={()=>onOpenSection?onOpenSection("modules",active.id):goList()}>{active.titre}</button><span aria-hidden="true">/</span><span aria-current="page">{heading}</span></>}
</nav><div className="v8-header"><h2 className="eq-page-title">{mode==="modules"?active.titre:heading}</h2></div>
  {mode === "modules" && role==="TEACHER" && <>
   <section className="v8-card eq-module-overview">
    <div className="eq-module-overview-head"><span className="eq-hub-icon eq-module-emblem">{active.icone||"📘"}</span><div><span className="eq-session-eyebrow">MODULE PÉDAGOGIQUE</span><h3>{w.summary}</h3></div>{active.is_owner !== false && <button type="button" className="v8-secondary v8-auto eq-module-settings-button" aria-expanded={settingsOpen} aria-controls="eq-module-settings" disabled={busy} onClick={()=>{setOrientationDraft(active.orientations??[]);setSettingsOpen(v=>!v)}}><svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round"><circle cx="12" cy="12" r="3"/><path d="M12 2v3m0 14v3M2 12h3m14 0h3M5 5l2 2m10 10 2 2M5 19l2-2M17 7l2-2"/></svg>Paramètres</button>}</div>
    <dl className="eq-module-info-grid"><div><dt>{t.name}</dt><dd>{active.titre}</dd></div><div><dt>{t.teacher}</dt><dd>{active.enseignant.prenom} {active.enseignant.nom}</dd></div><div><dt>{t.promo}</dt><dd>{promoLabel(active.promotion)}</dd></div><div><dt>{t.code}</dt><dd>{active.code}</dd></div></dl>
    <div className="eq-module-metrics"><div><span className="eq-choice-icon"><ChoiceIcon name="folder"/></span><div><strong>{chapters?.id===active.id&&chapters.data?chapters.data.length:active.nombre_chapitres??"—"}</strong><span>{w.chapterCount}</span></div></div><div><span className="eq-choice-icon"><svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.7"><circle cx="9" cy="7" r="3"/><path d="M3 20v-3a6 6 0 0 1 12 0v3M16 4a3 3 0 0 1 0 6m1 3a5 5 0 0 1 4 5v2"/></svg></span><div><strong>{typeof active.nombre_etudiants==="number"?active.nombre_etudiants:"—"}</strong><span>Étudiants inscrits</span></div></div><div><span className="eq-choice-icon"><ChoiceIcon name="training"/></span><div><strong>{active.orientations?.length??"—"}</strong><span>Orientations autorisées</span></div></div></div>
    {chapters?.id!==active.id?<WorkspaceLoading label={t.loading} compact/>:chapters.data===null?<p role="alert" className="eq-muted">{t.error} <button type="button" className="v8-secondary v8-auto" onClick={()=>setRevision(n=>n+1)}>{t.retry}</button></p>:<div className="eq-module-chapter-preview"><h4>Chapitres du module</h4>{chapters.data.length?<ol>{chapters.data.map(ch=><li key={ch.id}>{ch.titre}</li>)}</ol>:<p className="eq-muted">{t.noChapter}</p>}</div>}
   </section>
   {settingsOpen&&<section id="eq-module-settings" className="v8-card eq-module-settings"><div className="v8-header"><h3>Paramètres du module</h3><button className="v8-secondary v8-auto" type="button" disabled={busy} onClick={()=>setSettingsOpen(false)}>{t.cancel}</button></div><fieldset className="eq-builder-disabled" disabled={busy}><OrientationPicker allowed={Object.keys(orientationLabels)} value={orientationDraft} onChange={setOrientationDraft}/></fieldset><button type="button" className="v8-primary v8-auto" disabled={busy||!orientationDraft.length} onClick={()=>void mutate("PATCH",`teacher/modules/${active.id}/types/`,{types_autorises:orientationDraft})}>Enregistrer les orientations</button><ModuleMembershipSettings key={active.id} token={token} moduleId={active.id} onSave={()=>setRevision(value=>value+1)}/></section>}
   {onOpenSection&&<div className="eq-module-actions"><button type="button" className="eq-hub-card" onClick={()=>onOpenSection("chapters",active.id)}><span className="eq-hub-icon"><ChoiceIcon name="folder"/></span><h3>Mes chapitres</h3><p>Créer et organiser les chapitres du module.</p><span className="eq-hub-action">Gérer les chapitres <ChoiceIcon name="arrow"/></span></button></div>}
   <div className="eq-module-danger"><button type="button" className="v8-secondary v8-auto eq-delete-chapter" disabled={busy} onClick={()=>{if(window.confirm(t.confirmModule))void mutate("DELETE",`teacher/modules/${active.id}/`)}}>{t.removeModule}</button></div>
  </>}
  {mode !== "modules" && <>
   {mode==="chapters"&&<div className="v8-header"><h3>{ui.existing}</h3>{role==="TEACHER"&&<button type="button" className="v8-primary v8-auto" disabled={busy} aria-expanded={creatingChapter} onClick={()=>{setCreatingChapter(v=>!v);setChapterTitle("")}}>{creatingChapter?t.cancel:`+ ${t.createChapter}`}</button>}</div>}
   {mode==="chapters"&&role==="TEACHER"&&creatingChapter&&<form className="v8-card" onSubmit={e=>{e.preventDefault();if(chapterTitle.trim())void mutate("POST",`teacher/modules/${active.id}/chapters/`,{titre:chapterTitle.trim()})}}><h3>{ui.create}</h3><label className="v8-field">{t.chapterTitle}<input required maxLength={180} disabled={busy} value={chapterTitle} onChange={e=>setChapterTitle(e.target.value)}/></label><button type="submit" className="v8-primary v8-auto" disabled={busy||!chapterTitle.trim()}>{t.createChapter}</button></form>}
   <div className="v8-card">
   {mode==="documents"&&role==="TEACHER"&&<div className="v8-header"><h3>{documentView==="library"?w.documents:ui.upload}</h3><button type="button" className="v8-primary v8-auto" disabled={chapters?.id!==active.id||!chapters.data?.length} onClick={()=>{setDocumentView(v=>v==="library"?"upload":"library")}}>{documentView==="library"?`+ ${ui.upload}`:ui.library}</button></div>}
   {chapters?.id!==active.id?<WorkspaceLoading label={t.loading} compact />:chapters.data===null?<><p role="alert">{t.error}</p><button className="v8-secondary" onClick={()=>{setChapters(null);setRevision(n=>n+1)}}>{t.retry}</button></>:!chapters.data.length?<><EmptyState title={t.noChapter}/>{mode==="documents"&&onOpenSection&&<button className="v8-secondary" onClick={()=>onOpenSection("chapters",active.id)}>{w.openChapters}</button>}</>:mode==="chapters"?<ul className="eq-chapter-list">{chapters.data.map(c=><li key={c.id}><div className="v8-chapter eq-chapter-row">{role==="TEACHER"&&onOpenSection?<button type="button" className="v8-secondary v8-auto eq-chapter-label" onClick={()=>onOpenSection("documents",active.id,c.id)}><span aria-hidden="true"><svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.6" style={{width:20,height:20,flex:"none",color:"var(--eq-fg-muted)"}}><path d="M3 5h7l2 3h9v12H3z"/></svg></span><span>{c.titre}</span></button>:<span className="eq-chapter-label"><span aria-hidden="true"><svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.6" style={{width:20,height:20,flex:"none",color:"var(--eq-fg-muted)"}}><path d="M3 5h7l2 3h9v12H3z"/></svg></span><span>{c.titre}</span></span>}{role==="TEACHER"&&<div className="eq-chapter-actions"><button type="button" className="v8-secondary v8-auto eq-delete-chapter" disabled={busy} aria-label={`${t.removeChapter} : ${c.titre}`} onClick={()=>{if(window.confirm(t.confirmChapter))void mutate("DELETE",`teacher/modules/${active.id}/chapters/${c.id}/`)}}>{t.removeChapter}</button></div>}</div></li>)}</ul>:<>
   <label className="v8-field">{w.selectChapter}<EqSelect value={documentChapter} onChange={e=>setDocumentChapter(e.target.value)}><option value="">{role==="TEACHER"&&documentView==="library"?ui.all:w.pickChapter}</option>{chapters.data.map(c=><option key={c.id} value={c.id}>{c.titre}</option>)}</EqSelect></label>
   {role==="TEACHER"&&documentView==="library"?chapters.data.filter(c=>!documentChapter||c.id===documentChapter).map(c=><section key={c.id} className="v8-document-group"><h3 style={{display:"flex",alignItems:"center",gap:10}}><svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.6" style={{width:20,height:20,flex:"none",color:"var(--eq-fg-muted)"}}><path d="M3 5h7l2 3h9v12H3z"/></svg>{c.titre}</h3><ChapterDocuments role="TEACHER" token={token} moduleId={active.id} chapterId={c.id} standalone view="library"/></section>):chapters.data.some(c=>c.id===documentChapter)&&<ChapterDocuments key={`${active.id}:${documentChapter}:${documentView}`} role={role==="TEACHER"?"TEACHER":"STUDENT"} token={token} moduleId={active.id} chapterId={documentChapter} standalone view={role==="TEACHER"?"upload":"library"} onUploaded={()=>setHistoryRevision(v=>v+1)}/>}
   </>}
   </div>
   {mode==="documents"&&role==="TEACHER"&&documentView==="upload"&&!!documentChapter&&<RecentDocuments token={token} revision={historyRevision}/>}
  </>}
 </>}

 </section>
}
