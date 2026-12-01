"use client"

import { useEffect, useRef, useState } from "react"
import type { FormEvent } from "react"
import { useLanguage } from "./LanguageProvider"
import { ChapterDocuments } from "./ChapterDocuments"

export type WorkspaceMode = "modules" | "chapters" | "documents"
type Role = "ADMIN" | "TEACHER" | "STUDENT"
type Labels = Record<"FR" | "EN" | "AR", string>
type Orientation = { id: string; icon: string; labels: Labels }
type Catalog = { version: 2; orientations: Orientation[]; module_icons: { icon: string; labels: Labels }[]; choices_per_question: 4 }
type Promo = { id: string; cursus: string; niveau: string; annee_diplomation: number }
type ModuleRow = { id: string; titre: string; code: string; promotion: Promo; enseignant: { nom: string; prenom: string }; icone?: string; types_autorises?: string[]; nombre_chapitres?: number }
type Chapter = { id: string; titre: string }
const base = (process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(/\/+$/, "") + "/api/"
const words = {
 fr: { createChapter:"Créer un chapitre", chapterTitle:"Titre du chapitre", chapterCreated:"Chapitre créé.", removeModule:"Supprimer le module", confirmModule:"Retirer ce module et rendre ses chapitres inaccessibles aux étudiants ?", moduleRemoved:"Module retiré.", modules:"Mes modules", admin:"Gestion des modules", student:"Choisir un module", create:"Créer un module", config:"Configuration du Module", step1:"Étape 1/2 : Informations générales", step2:"Étape 2/2", name:"Nom du module", code:"Code module", promo:"Promotion cible", icon:"Icône", next:"Continuer →", back:"Retour", types:"Types de questions", allowed:"Orientations autorisées", selected:"sélectionnés", hint:"Choisissez un ou plusieurs types adaptés à votre module. Seuls ces types seront proposés aux étudiants.", yes:"Autorisé", no:"Non autorisé", save:"Enregistrer", saved:"Module créé", pending:"Créez un chapitre puis déposez vos PDF dans Documents.", empty:"Aucun module actif.", noPromo:"Aucune promotion autorisée.", choose:"Sélectionner", loading:"Chargement…", error:"Opération impossible. Réessayez.", retry:"Réessayer", chapters:"Supports de cours", noChapter:"Aucun chapitre disponible.", removeChapter:"Supprimer le chapitre", confirmChapter:"Retirer ce chapitre ? Il ne sera plus accessible aux étudiants.", chapterRemoved:"Chapitre retiré.", teacher:"Responsable", archive:"Retirer du catalogue", confirm:"Retirer ce module du catalogue ?", doc:"Ajouter un support", later:"Disponible dans une livraison ultérieure", stats:"Statistiques", updated:"Orientations enregistrées.", cancel:"Annuler", min:"Au moins une orientation est nécessaire.", supports:"supports", titleHint:"ex: Algorithmique et Structures de Données" },
 en: { createChapter:"Create chapter", chapterTitle:"Chapter title", chapterCreated:"Chapter created.", removeModule:"Delete module", confirmModule:"Remove this module and hide its chapters from students?", moduleRemoved:"Module removed.", modules:"My modules", admin:"Module management", student:"Choose a module", create:"Create module", config:"Module configuration", step1:"Step 1/2: General information", step2:"Step 2/2", name:"Module name", code:"Module code", promo:"Target cohort", icon:"Icon", next:"Continue →", back:"Back", types:"Question types", allowed:"Allowed orientations", selected:"selected", hint:"Choose one or more types suited to your module. Students will see only these types.", yes:"Allowed", no:"Not allowed", save:"Save", saved:"Module created", pending:"Create a chapter, then upload your PDFs in Documents.", empty:"No active modules.", noPromo:"No authorized cohorts.", choose:"Select", loading:"Loading…", error:"Operation failed. Try again.", retry:"Retry", chapters:"Course documents", noChapter:"No chapters available.", removeChapter:"Delete chapter", confirmChapter:"Remove this chapter? Students will no longer have access.", chapterRemoved:"Chapter removed.", teacher:"Instructor", archive:"Remove from catalog", confirm:"Remove this module from the catalog?", doc:"Add a document", later:"Available in a later delivery", stats:"Statistics", updated:"Orientations saved.", cancel:"Cancel", min:"Select at least one orientation.", supports:"documents", titleHint:"e.g. Algorithms and data structures" },
 ar: { createChapter:"إنشاء فصل", chapterTitle:"عنوان الفصل", chapterCreated:"تم إنشاء الفصل.", removeModule:"حذف الوحدة", confirmModule:"إزالة هذه الوحدة ومنع الطلاب من الوصول إلى فصولها؟", moduleRemoved:"تم حذف الوحدة.", modules:"وحداتي", admin:"إدارة الوحدات", student:"اختيار الوحدة", create:"إنشاء وحدة", config:"تهيئة الوحدة", step1:"الخطوة 1/2 : المعلومات العامة", step2:"الخطوة 2/2", name:"اسم الوحدة", code:"رمز الوحدة", promo:"الفوج المستهدف", icon:"الأيقونة", next:"متابعة ←", back:"رجوع", types:"أنواع الأسئلة", allowed:"التوجهات المسموحة", selected:"محددة", hint:"اختر نوعا أو أكثر يناسب وحدتك. ستظهر هذه الأنواع فقط للطلاب.", yes:"مسموح", no:"غير مسموح", save:"حفظ", saved:"تم إنشاء الوحدة", pending:"أنشئ فصلا ثم ارفع ملفات PDF في الوثائق.", empty:"لا توجد وحدات نشطة.", noPromo:"لا توجد أفواج مسموحة.", choose:"اختر", loading:"جار التحميل…", error:"تعذرت العملية. أعد المحاولة.", retry:"إعادة المحاولة", chapters:"وثائق الدروس", noChapter:"لا توجد فصول متاحة.", removeChapter:"حذف الفصل", confirmChapter:"إزالة هذا الفصل؟ لن يعود متاحاً للطلاب.", chapterRemoved:"تم حذف الفصل.", teacher:"الأستاذ المسؤول", archive:"إزالة من الفهرس", confirm:"هل تريد إزالة هذه الوحدة من الفهرس؟", doc:"إضافة وثيقة", later:"متاح في مرحلة لاحقة", stats:"الإحصائيات", updated:"تم حفظ التوجهات.", cancel:"إلغاء", min:"اختر توجها واحدا على الأقل.", supports:"وثائق", titleHint:"مثال: الخوارزميات وهياكل البيانات" },
} as const
const sectionWords = {
 fr:{chapters:"Chapitres",documents:"Documents pédagogiques",modules:"Mes modules",selectModule:"Module",selectChapter:"Chapitre",pickModule:"Choisissez un module",pickChapter:"Choisissez un chapitre",summary:"Informations générales",chapterCount:"Nombre de chapitres",openChapters:"Accéder aux chapitres",openDocuments:"Accéder aux documents",orientation:"Orientations autorisées"},
 en:{chapters:"Chapters",documents:"Course documents",modules:"My modules",selectModule:"Module",selectChapter:"Chapter",pickModule:"Choose a module",pickChapter:"Choose a chapter",summary:"General information",chapterCount:"Number of chapters",openChapters:"Go to chapters",openDocuments:"Go to documents",orientation:"Allowed orientations"},
 ar:{chapters:"الفصول",documents:"الوثائق التعليمية",modules:"وحداتي",selectModule:"الوحدة",selectChapter:"الفصل",pickModule:"اختر وحدة",pickChapter:"اختر فصلا",summary:"معلومات عامة",chapterCount:"عدد الفصول",openChapters:"الانتقال إلى الفصول",openDocuments:"الانتقال إلى الوثائق",orientation:"التوجهات المسموحة"},
} as const
const language = {fr:"FR", en:"EN", ar:"AR"} as const
function record(v: unknown): v is Record<string, unknown> { return typeof v === "object" && v !== null && !Array.isArray(v) }
function uuid(v: unknown): v is string { return typeof v === "string" && /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(v) }
function promo(v: unknown): v is Promo { return record(v) && uuid(v.id) && typeof v.cursus === "string" && typeof v.niveau === "string" && typeof v.annee_diplomation === "number" }
function moduleRow(v: unknown): v is ModuleRow { return record(v) && uuid(v.id) && typeof v.titre === "string" && typeof v.code === "string" && promo(v.promotion) && record(v.enseignant) && typeof v.enseignant.nom === "string" && typeof v.enseignant.prenom === "string" && (v.icone === undefined || typeof v.icone === "string") && (v.types_autorises === undefined || Array.isArray(v.types_autorises) && v.types_autorises.every(x => typeof x === "string")) && (v.nombre_chapitres === undefined || typeof v.nombre_chapitres === "number") }
function chapter(v: unknown): v is Chapter { return record(v) && uuid(v.id) && typeof v.titre === "string" }
function labels(v: unknown): v is Labels { return record(v) && ["FR", "EN", "AR"].every(k => typeof v[k] === "string") }
function catalog(v: unknown): v is Catalog { return record(v) && v.version === 2 && v.choices_per_question === 4 && Array.isArray(v.orientations) && v.orientations.length === 8 && v.orientations.every(x => record(x) && typeof x.id === "string" && typeof x.icon === "string" && labels(x.labels)) && Array.isArray(v.module_icons) && v.module_icons.length === 15 && v.module_icons.every(x => record(x) && typeof x.icon === "string" && labels(x.labels)) }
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
function promoLabel(p: Promo) { return `${p.cursus} · ${p.niveau} · ${p.annee_diplomation}` }
type Loaded = { modules: ModuleRow[]; catalog: Catalog | null; promos: Promo[] }
export function ModuleWorkspace({ role, token, mode: requestedMode = "modules", initialModuleId, onOpenSection }: { role: Role; token: string; mode?: WorkspaceMode; initialModuleId?: string; onOpenSection?: (mode: WorkspaceMode, id?: string) => void }) {
 const mode = role === "ADMIN" ? "modules" : requestedMode
 const {locale} = useLanguage(); const t = words[locale]; const w = sectionWords[locale]; const lang = language[locale]
 const heading = mode === "modules" ? (role === "ADMIN" ? t.admin : role === "TEACHER" ? t.modules : w.modules) : w[mode]
 const initial = useRef(initialModuleId)
 const [revision, setRevision] = useState(0)
 const [load, setLoad] = useState<{revision: number; data: Loaded | null} | null>(null)
 const [screen, setScreen] = useState<"list"|"info"|"types"|"detail"|"edit"|"created">("list")
 const [draft, setDraft] = useState({titre:"", code:"", promotion:"", icone:""})
 const [selected, setSelected] = useState<string[]>([])
 const [active, setActive] = useState<ModuleRow | null>(null)
 const [chapters, setChapters] = useState<{id:string; data: Chapter[] | null} | null>(null)
 const [chapterTitle, setChapterTitle] = useState("")
 const [documentChapter, setDocumentChapter] = useState("")
 const [busy, setBusy] = useState(false); const [notice, setNotice] = useState<"error"|"updated"|"chapterRemoved"|"chapterCreated"|"moduleRemoved"|null>(null)
 const operation = useRef<AbortController | null>(null)
 const scope = role.toLowerCase()
 useEffect(() => {
  const c = new AbortController()
  async function run() {
   try {
    const [modules, raw, promos] = await Promise.all([list(token, `${scope}/modules/`, c.signal, moduleRow), role === "ADMIN" || mode !== "modules" ? null : request(token,"academics/catalog/",c.signal), role === "TEACHER" && mode === "modules" ? list(token,"teacher/promotions/",c.signal,promo) : []])
    if (role !== "ADMIN" && mode === "modules" && !catalog(raw)) throw Error("Invalid catalog")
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
  if (!active || role === "ADMIN" || mode === "modules" || screen !== "detail") return
  const c = new AbortController(); const id = active.id
  void list(token,`${scope}/modules/${id}/chapters/`,c.signal,chapter).then(data => {if (!c.signal.aborted) setChapters({id,data})}).catch(() => {if (!c.signal.aborted) setChapters({id,data:null})})
  return () => c.abort()
 }, [active, role, scope, screen, token, revision, mode])
 useEffect(() => () => operation.current?.abort(), [])
 const data = load?.revision === revision ? load.data : undefined
 function goList() {setScreen("list");setActive(null);setNotice(null);setDocumentChapter("")}
 function start() {setDraft({titre:"",code:"",promotion:data?.promos[0]?.id || "",icone:data?.catalog?.module_icons[0]?.icon || ""});setSelected([]);setNotice(null);setScreen("info")}
 function details(m: ModuleRow) {setDocumentChapter("");setChapterTitle("");setActive(m);setNotice(null);setChapters(null);setScreen("detail")}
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
    setChapterTitle("");setChapters(null);setNotice("chapterCreated")
   }
   else {if (!moduleRow(response)) throw Error("Invalid response"); setActive(response); setScreen(method === "POST" ? "created" : "detail"); if (method !== "POST") setNotice("updated")}
   setRevision(n=>n+1)
  } catch {if (!c.signal.aborted) setNotice("error")}
  finally {if (!c.signal.aborted) {operation.current=null;setBusy(false)}}
 }
 function info(e: FormEvent) {e.preventDefault();if (!draft.titre.trim() || !/^[A-Za-z0-9_-]+$/.test(draft.code.trim()) || !data?.promos.some(p=>p.id===draft.promotion) || !data.catalog?.module_icons.some(i=>i.icon===draft.icone)) return;setScreen("types")}
 function toggle(id:string) {setSelected(old=>old.includes(id)?old.filter(v=>v!==id):[...old,id])}
 const back = <button type="button" className="v8-secondary" disabled={busy} onClick={goList}>{t.modules}</button>
 if (data === undefined) return <p role="status">{t.loading}</p>
 if (data === null) return <div className="v8-workspace"><p role="alert">{t.error}</p><button className="v8-secondary" onClick={()=>setRevision(n=>n+1)}>{t.retry}</button></div>
 return <section className="v8-workspace" aria-label={heading}>
 {notice && <p role={notice === "error"?"alert":"status"} className="v8-notice">{t[notice]}</p>}
 {mode !== "modules" && screen === "list" && <div className="v8-card"><h2>{heading}</h2>{!data.modules.length?<p>{t.empty}</p>:<label className="v8-field">{w.selectModule}<select value="" onChange={e=>{const m=data.modules.find(x=>x.id===e.target.value);if(m)details(m)}}><option value="">{w.pickModule}</option>{data.modules.map(m=><option key={m.id} value={m.id}>{m.titre} ({m.code})</option>)}</select></label>}</div>}
 {mode === "modules" && screen === "list" && <><div className="v8-header"><h2>{heading}</h2>{role === "TEACHER" && <button className="v8-primary v8-auto" disabled={!data.promos.length} onClick={start}>+ {t.create}</button>}</div>{role === "TEACHER"&&!data.promos.length&&<p>{t.noPromo}</p>}
 {!data.modules.length ? <div className="v8-card">{t.empty}</div> : role === "ADMIN" ? <div className="eq-user-table v8-card"><table><thead><tr><th>{t.name}</th><th>{t.code}</th><th>{t.teacher}</th><th>{t.promo}</th><th>{t.archive}</th></tr></thead><tbody>{data.modules.map(m=><tr key={m.id}><td>{m.titre}</td><td>{m.code}</td><td>{m.enseignant.prenom} {m.enseignant.nom}</td><td>{promoLabel(m.promotion)}</td><td><button className="v8-secondary" disabled={busy} onClick={()=>{if(window.confirm(t.confirm)) void mutate("DELETE",`admin/modules/${m.id}/`)}}>{t.archive}</button></td></tr>)}</tbody></table></div> : <div className="v8-grid">{data.modules.map(m=><button key={m.id} type="button" className="v8-card v8-option" onClick={()=>details(m)}><div className="v8-header"><span className="v8-emoji">{m.icone}</span><span className="v8-badge v8-blue">{m.code}</span></div><h3>{m.titre}</h3><p>{role === "TEACHER"?promoLabel(m.promotion):`${m.enseignant.prenom} ${m.enseignant.nom}`} · {m.nombre_chapitres ?? 0} {w.chapters.toLocaleLowerCase(locale)}</p></button>)}</div>}</>}
 {role === "TEACHER"&&screen === "info"&&<div className="v8-narrow"><div className="v8-step"><h2>{t.config}</h2><p>{t.step1}</p></div><form className="v8-card" onSubmit={info}><label className="v8-field">{t.name}<input required maxLength={180} value={draft.titre} placeholder={t.titleHint} onChange={e=>setDraft({...draft,titre:e.target.value})}/></label><label className="v8-field">{t.code}<input required maxLength={64} pattern={"[A-Za-z0-9_\\-]+"} dir="ltr" placeholder="CS201" value={draft.code} onChange={e=>setDraft({...draft,code:e.target.value})}/></label><label className="v8-field">{t.promo}<select required value={draft.promotion} onChange={e=>setDraft({...draft,promotion:e.target.value})}>{data.promos.map(p=><option key={p.id} value={p.id}>{promoLabel(p)}</option>)}</select></label><label className="v8-field">{t.icon}<select required className="v8-icon-select" value={draft.icone} onChange={e=>setDraft({...draft,icone:e.target.value})}>{data.catalog?.module_icons.map(i=><option key={i.icon} value={i.icon}>{i.icon} {i.labels[lang]}</option>)}</select></label><button className="v8-primary" type="submit">{t.next}</button></form>{back}</div>}
 {role === "TEACHER"&&(screen === "types"||screen === "edit")&&<div className="v8-narrow"><div className="v8-step"><h2>{t.types}</h2><p>{screen === "types"?`${t.step2} · ${draft.titre}`:active?.titre}</p></div><div className="v8-card"><div className="v8-header"><h3>{t.allowed}</h3><span className="v8-badge v8-orange">{selected.length} / {data.catalog?.orientations.length} {t.selected}</span></div><p className="v8-hint">{t.hint}</p><div className="v8-types">{data.catalog?.orientations.map(o=><label key={o.id} className={`v8-type ${selected.includes(o.id)?"v8-selected":""}`}><input type="checkbox" disabled={busy} checked={selected.includes(o.id)} onChange={()=>toggle(o.id)}/><span className="v8-type-icon" aria-hidden="true">{o.icon}</span><strong>{o.labels[lang]}</strong><span>{selected.includes(o.id)?t.yes:t.no}</span></label>)}</div><p className="v8-hint">{t.min}</p></div><div className="v8-actions"><button className="v8-secondary" disabled={busy} onClick={()=>setScreen(screen==="types"?"info":"detail")}>{t.back}</button><button className="v8-primary" disabled={busy||!selected.length} onClick={()=>{if(screen==="types")void mutate("POST","teacher/modules/",{...draft,titre:draft.titre.trim(),code:draft.code.trim(),types_autorises:selected});else if(active)void mutate("PATCH",`teacher/modules/${active.id}/types/`,{types_autorises:selected})}}>{screen==="types"?t.next:t.save}</button></div></div>}
 {screen === "created"&&active&&<div className="v8-card v8-confirm"><h2>{t.saved}</h2><p>{active.titre}</p><p>{t.pending}</p>{back}{onOpenSection&&<button className="v8-primary" onClick={()=>onOpenSection("chapters",active.id)}>{w.openChapters}</button>}</div>}
 {screen === "detail"&&active&&role!=="ADMIN"&&<>
  <div className="v8-header"><h2>{heading} · {active.titre} ({active.code})</h2><button className="v8-secondary v8-auto" disabled={busy} onClick={goList}>{t.back}</button></div>
  {mode === "modules" && <div className="v8-card">
   <h3>{w.summary}</h3><p>{active.icone} {active.titre} · {active.code}</p><p>{t.promo}: {promoLabel(active.promotion)}</p><p>{t.teacher}: {active.enseignant.prenom} {active.enseignant.nom}</p><p>{w.chapterCount}: {active.nombre_chapitres ?? 0}</p>
   <h3>{w.orientation}</h3><p>{data.catalog?.orientations.filter(o=>active.types_autorises?.includes(o.id)).map(o=>o.labels[lang]).join(" · ")}</p>
   <div className="v8-actions">{role==="TEACHER"&&<><button className="v8-secondary" disabled={busy} onClick={()=>{setSelected(active.types_autorises??[]);setScreen("edit")}}>{t.types}</button><button type="button" className="v8-secondary eq-delete-chapter" disabled={busy} onClick={()=>{if(window.confirm(t.confirmModule))void mutate("DELETE",`teacher/modules/${active.id}/`)}}>{t.removeModule}</button></>}{onOpenSection&&<><button className="v8-secondary" onClick={()=>onOpenSection("chapters",active.id)}>{w.openChapters}</button><button className="v8-secondary" onClick={()=>onOpenSection("documents",active.id)}>{w.openDocuments}</button></>}</div>
  </div>}
  {mode !== "modules" && <div className="v8-card">
   {mode === "chapters" && role === "TEACHER" && <form onSubmit={e=>{e.preventDefault();if(chapterTitle.trim())void mutate("POST",`teacher/modules/${active.id}/chapters/`,{titre:chapterTitle.trim()})}}><label className="v8-field">{t.chapterTitle}<input required maxLength={180} disabled={busy} value={chapterTitle} onChange={e=>setChapterTitle(e.target.value)}/></label><button type="submit" className="v8-primary v8-auto" disabled={busy||!chapterTitle.trim()}>+ {t.createChapter}</button></form>}
   {chapters?.id!==active.id?<p role="status">{t.loading}</p>:chapters.data===null?<><p role="alert">{t.error}</p><button className="v8-secondary" onClick={()=>{setChapters(null);setRevision(n=>n+1)}}>{t.retry}</button></>:!chapters.data.length?<><p>{t.noChapter}</p>{mode==="documents"&&onOpenSection&&<button className="v8-secondary" onClick={()=>onOpenSection("chapters",active.id)}>{w.openChapters}</button>}</>:mode==="chapters"?<ul>{chapters.data.map(c=><li key={c.id} className="v8-chapter eq-chapter-row"><span>{c.titre}</span>{role==="TEACHER"&&<button type="button" className="v8-secondary v8-auto eq-delete-chapter" disabled={busy} aria-label={`${t.removeChapter} : ${c.titre}`} onClick={()=>{if(window.confirm(t.confirmChapter))void mutate("DELETE",`teacher/modules/${active.id}/chapters/${c.id}/`)}}>{t.removeChapter}</button>}</li>)}</ul>:<><label className="v8-field">{w.selectChapter}<select value={documentChapter} onChange={e=>setDocumentChapter(e.target.value)}><option value="">{w.pickChapter}</option>{chapters.data.map(c=><option key={c.id} value={c.id}>{c.titre}</option>)}</select></label>{chapters.data.some(c=>c.id===documentChapter)&&<ChapterDocuments key={`${active.id}:${documentChapter}`} role={role==="TEACHER"?"TEACHER":"STUDENT"} token={token} moduleId={active.id} chapterId={documentChapter} standalone/>}</>}
  </div>}
 </>}

 </section>
}
