"use client"

import { useEffect, useRef, useState } from "react"
import type { FormEvent } from "react"
import { useLanguage } from "./LanguageProvider"

type Role = "ADMIN" | "TEACHER" | "STUDENT"
type Labels = Record<"FR" | "EN" | "AR", string>
type Orientation = { id: string; icon: string; labels: Labels }
type Catalog = { version: 2; orientations: Orientation[]; module_icons: { icon: string; labels: Labels }[]; choices_per_question: 4 }
type Promo = { id: string; cursus: string; niveau: string; annee_diplomation: number }
type ModuleRow = { id: string; titre: string; code: string; promotion: Promo; enseignant: { nom: string; prenom: string }; icone?: string; types_autorises?: string[]; nombre_chapitres?: number }
type Chapter = { id: string; titre: string }
const base = (process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(/\/+$/, "") + "/api/"
const words = {
 fr: { modules:"Mes modules", admin:"Gestion des modules", student:"Choisir un module", create:"Créer un module", config:"Configuration du Module", step1:"Étape 1/4 : Informations générales", step2:"Étape 2/4", name:"Nom du module", code:"Code module", promo:"Promotion cible", icon:"Icône", next:"Continuer →", back:"Retour", types:"Types de questions", allowed:"Orientations autorisées", selected:"sélectionnés", hint:"Choisissez un ou plusieurs types adaptés à votre module. Seuls ces types seront proposés aux étudiants.", yes:"Autorisé", no:"Non autorisé", save:"Enregistrer", saved:"Module créé", pending:"Le dépôt du premier PDF (étape 3/4) sera disponible à la livraison C.", empty:"Aucun module actif.", noPromo:"Aucune promotion autorisée.", choose:"Sélectionner", loading:"Chargement…", error:"Opération impossible. Réessayez.", retry:"Réessayer", chapters:"Supports de cours", noChapter:"Aucun chapitre disponible.", removeChapter:"Supprimer le chapitre", confirmChapter:"Retirer ce chapitre ? Il ne sera plus accessible aux étudiants.", chapterRemoved:"Chapitre retiré.", teacher:"Responsable", archive:"Retirer du catalogue", confirm:"Retirer ce module du catalogue ?", doc:"Ajouter un support", later:"Disponible dans une livraison ultérieure", stats:"Statistiques", updated:"Orientations enregistrées.", cancel:"Annuler", min:"Au moins une orientation est nécessaire.", supports:"supports", titleHint:"ex: Algorithmique et Structures de Données" },
 en: { modules:"My modules", admin:"Module management", student:"Choose a module", create:"Create module", config:"Module configuration", step1:"Step 1/4: General information", step2:"Step 2/4", name:"Module name", code:"Module code", promo:"Target cohort", icon:"Icon", next:"Continue →", back:"Back", types:"Question types", allowed:"Allowed orientations", selected:"selected", hint:"Choose one or more types suited to your module. Students will see only these types.", yes:"Allowed", no:"Not allowed", save:"Save", saved:"Module created", pending:"First PDF upload (step 3/4) will be available in delivery C.", empty:"No active modules.", noPromo:"No authorized cohorts.", choose:"Select", loading:"Loading…", error:"Operation failed. Try again.", retry:"Retry", chapters:"Course documents", noChapter:"No chapters available.", removeChapter:"Delete chapter", confirmChapter:"Remove this chapter? Students will no longer have access.", chapterRemoved:"Chapter removed.", teacher:"Instructor", archive:"Remove from catalog", confirm:"Remove this module from the catalog?", doc:"Add a document", later:"Available in a later delivery", stats:"Statistics", updated:"Orientations saved.", cancel:"Cancel", min:"Select at least one orientation.", supports:"documents", titleHint:"e.g. Algorithms and data structures" },
 ar: { modules:"وحداتي", admin:"إدارة الوحدات", student:"اختيار الوحدة", create:"إنشاء وحدة", config:"تهيئة الوحدة", step1:"الخطوة 1/4 : المعلومات العامة", step2:"الخطوة 2/4", name:"اسم الوحدة", code:"رمز الوحدة", promo:"الفوج المستهدف", icon:"الأيقونة", next:"متابعة ←", back:"رجوع", types:"أنواع الأسئلة", allowed:"التوجهات المسموحة", selected:"محددة", hint:"اختر نوعا أو أكثر يناسب وحدتك. ستظهر هذه الأنواع فقط للطلاب.", yes:"مسموح", no:"غير مسموح", save:"حفظ", saved:"تم إنشاء الوحدة", pending:"رفع أول ملف PDF (الخطوة 3/4) سيكون متاحا في المرحلة C.", empty:"لا توجد وحدات نشطة.", noPromo:"لا توجد أفواج مسموحة.", choose:"اختر", loading:"جار التحميل…", error:"تعذرت العملية. أعد المحاولة.", retry:"إعادة المحاولة", chapters:"وثائق الدروس", noChapter:"لا توجد فصول متاحة.", removeChapter:"حذف الفصل", confirmChapter:"إزالة هذا الفصل؟ لن يعود متاحاً للطلاب.", chapterRemoved:"تم حذف الفصل.", teacher:"الأستاذ المسؤول", archive:"إزالة من الفهرس", confirm:"هل تريد إزالة هذه الوحدة من الفهرس؟", doc:"إضافة وثيقة", later:"متاح في مرحلة لاحقة", stats:"الإحصائيات", updated:"تم حفظ التوجهات.", cancel:"إلغاء", min:"اختر توجها واحدا على الأقل.", supports:"وثائق", titleHint:"مثال: الخوارزميات وهياكل البيانات" },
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
export function ModuleWorkspace({ role, token }: { role: Role; token: string }) {
 const {locale} = useLanguage(); const t = words[locale]; const lang = language[locale]
 const [revision, setRevision] = useState(0)
 const [load, setLoad] = useState<{revision: number; data: Loaded | null} | null>(null)
 const [screen, setScreen] = useState<"list"|"info"|"types"|"detail"|"edit"|"created">("list")
 const [draft, setDraft] = useState({titre:"", code:"", promotion:"", icone:""})
 const [selected, setSelected] = useState<string[]>([])
 const [active, setActive] = useState<ModuleRow | null>(null)
 const [chapters, setChapters] = useState<{id:string; data: Chapter[] | null} | null>(null)
 const [busy, setBusy] = useState(false); const [notice, setNotice] = useState<"error"|"updated"|"chapterRemoved"|null>(null)
 const operation = useRef<AbortController | null>(null)
 const scope = role.toLowerCase()
 useEffect(() => {
  const c = new AbortController()
  async function run() {
   try {
    const [modules, raw, promos] = await Promise.all([list(token, `${scope}/modules/`, c.signal, moduleRow), role === "ADMIN" ? null : request(token,"academics/catalog/",c.signal), role === "TEACHER" ? list(token,"teacher/promotions/",c.signal,promo) : []])
    if (role !== "ADMIN" && !catalog(raw)) throw Error("Invalid catalog")
    if (!c.signal.aborted) setLoad({revision, data:{modules, catalog:catalog(raw)?raw:null, promos}})
   } catch { if (!c.signal.aborted) setLoad({revision,data:null}) }
  }
  void run(); return () => c.abort()
 }, [role, scope, token, revision])
 useEffect(() => {
  if (!active || role === "ADMIN" || screen !== "detail") return
  const c = new AbortController(); const id = active.id
  void list(token,`${scope}/modules/${id}/chapters/`,c.signal,chapter).then(data => {if (!c.signal.aborted) setChapters({id,data})}).catch(() => {if (!c.signal.aborted) setChapters({id,data:null})})
  return () => c.abort()
 }, [active, role, scope, screen, token, revision])
 useEffect(() => () => operation.current?.abort(), [])
 const data = load?.revision === revision ? load.data : undefined
 function goList() {setScreen("list");setActive(null);setNotice(null)}
 function start() {setDraft({titre:"",code:"",promotion:data?.promos[0]?.id || "",icone:data?.catalog?.module_icons[0]?.icon || ""});setSelected([]);setNotice(null);setScreen("info")}
 function details(m: ModuleRow) {setActive(m);setNotice(null);setChapters(null);setScreen("detail")}
 async function mutate(method: string, path: string, payload?: unknown) {
  if (operation.current) return
  const c = new AbortController(); operation.current = c; setBusy(true);setNotice(null)
  try {
   const response = await request(token,path,c.signal,method,payload)
   if (c.signal.aborted) return
   if (method === "DELETE") {
    if (response !== null) throw Error("Invalid response")
    if (path.includes("/chapters/")) { setChapters(null); setNotice("chapterRemoved") }
    else goList()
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
 return <section className="v8-workspace" aria-label={role === "ADMIN"?t.admin:role === "TEACHER"?t.modules:t.student}>
 {notice && <p role={notice === "error"?"alert":"status"} className="v8-notice">{t[notice]}</p>}
 {screen === "list" && <><div className="v8-header"><h2>{role === "ADMIN"?t.admin:role === "TEACHER"?t.modules:t.student}</h2>{role === "TEACHER" && <button className="v8-primary v8-auto" disabled={!data.promos.length} onClick={start}>+ {t.create}</button>}</div>{role === "TEACHER"&&!data.promos.length&&<p>{t.noPromo}</p>}
 {!data.modules.length ? <div className="v8-card">{t.empty}</div> : role === "ADMIN" ? <div className="eq-user-table v8-card"><table><thead><tr><th>{t.name}</th><th>{t.code}</th><th>{t.teacher}</th><th>{t.promo}</th><th>{t.archive}</th></tr></thead><tbody>{data.modules.map(m=><tr key={m.id}><td>{m.titre}</td><td>{m.code}</td><td>{m.enseignant.prenom} {m.enseignant.nom}</td><td>{promoLabel(m.promotion)}</td><td><button className="v8-secondary" disabled={busy} onClick={()=>{if(window.confirm(t.confirm)) void mutate("DELETE",`admin/modules/${m.id}/`)}}>{t.archive}</button></td></tr>)}</tbody></table></div> : <div className="v8-grid">{data.modules.map(m=><button key={m.id} type="button" className="v8-card v8-option" onClick={()=>details(m)}><div className="v8-header"><span className="v8-emoji">{m.icone}</span><span className="v8-badge v8-blue">{m.code}</span></div><h3>{m.titre}</h3><p>{role === "TEACHER"?promoLabel(m.promotion):`${m.enseignant.prenom} ${m.enseignant.nom}`} · {m.nombre_chapitres ?? 0} {t.supports}</p></button>)}</div>}</>}
 {role === "TEACHER"&&screen === "info"&&<div className="v8-narrow"><div className="v8-step"><h2>{t.config}</h2><p>{t.step1}</p></div><form className="v8-card" onSubmit={info}><label className="v8-field">{t.name}<input required maxLength={180} value={draft.titre} placeholder={t.titleHint} onChange={e=>setDraft({...draft,titre:e.target.value})}/></label><label className="v8-field">{t.code}<input required maxLength={64} pattern={"[A-Za-z0-9_\\-]+"} dir="ltr" placeholder="CS201" value={draft.code} onChange={e=>setDraft({...draft,code:e.target.value})}/></label><label className="v8-field">{t.promo}<select required value={draft.promotion} onChange={e=>setDraft({...draft,promotion:e.target.value})}>{data.promos.map(p=><option key={p.id} value={p.id}>{promoLabel(p)}</option>)}</select></label><label className="v8-field">{t.icon}<select required className="v8-icon-select" value={draft.icone} onChange={e=>setDraft({...draft,icone:e.target.value})}>{data.catalog?.module_icons.map(i=><option key={i.icon} value={i.icon}>{i.icon} {i.labels[lang]}</option>)}</select></label><button className="v8-primary" type="submit">{t.next}</button></form>{back}</div>}
 {role === "TEACHER"&&(screen === "types"||screen === "edit")&&<div className="v8-narrow"><div className="v8-step"><h2>{t.types}</h2><p>{screen === "types"?`${t.step2} · ${draft.titre}`:active?.titre}</p></div><div className="v8-card"><div className="v8-header"><h3>{t.allowed}</h3><span className="v8-badge v8-orange">{selected.length} / {data.catalog?.orientations.length} {t.selected}</span></div><p className="v8-hint">{t.hint}</p><div className="v8-types">{data.catalog?.orientations.map(o=><label key={o.id} className={`v8-type ${selected.includes(o.id)?"v8-selected":""}`}><input type="checkbox" disabled={busy} checked={selected.includes(o.id)} onChange={()=>toggle(o.id)}/><span className="v8-type-icon" aria-hidden="true">{o.icon}</span><strong>{o.labels[lang]}</strong><span>{selected.includes(o.id)?t.yes:t.no}</span></label>)}</div><p className="v8-hint">{t.min}</p></div><div className="v8-actions"><button className="v8-secondary" disabled={busy} onClick={()=>setScreen(screen==="types"?"info":"detail")}>{t.back}</button><button className="v8-primary" disabled={busy||!selected.length} onClick={()=>{if(screen==="types")void mutate("POST","teacher/modules/",{...draft,titre:draft.titre.trim(),code:draft.code.trim(),types_autorises:selected});else if(active)void mutate("PATCH",`teacher/modules/${active.id}/types/`,{types_autorises:selected})}}>{screen==="types"?t.next:t.save}</button></div></div>}
 {screen === "created"&&active&&<div className="v8-card v8-confirm"><h2>{t.saved}</h2><p>{active.titre}</p><p>{t.pending}</p>{back}<button className="v8-primary" onClick={()=>details(active)}>{t.chapters}</button></div>}
 {screen === "detail"&&active&&role!=="ADMIN"&&<><div className="v8-header"><button className="v8-secondary v8-auto" onClick={goList}>{t.back}</button><h2>{active.titre} ({active.code})</h2></div><div className="v8-actions"><button className="v8-secondary" aria-current="page" disabled>{t.chapters}</button>{role==="TEACHER"&&<><button className="v8-secondary" onClick={()=>{setSelected(active.types_autorises??[]);setScreen("edit")}}>{t.types}</button><button className="v8-secondary" disabled title={t.later}>{t.stats}</button></>}</div><div className="v8-card"><div className="v8-header"><h3>{t.chapters}</h3>{role==="TEACHER"&&<button className="v8-primary v8-auto" disabled title={t.later}>+ {t.doc}</button>}</div>{chapters?.id!==active.id?<p role="status">{t.loading}</p>:chapters.data===null?<><p role="alert">{t.error}</p><button className="v8-secondary" onClick={()=>{setChapters(null);setRevision(n=>n+1)}}>{t.retry}</button></>:chapters.data.length?<ul>{chapters.data.map(c=><li key={c.id} className="v8-chapter eq-chapter-row"><span>{c.titre}</span>{role === "TEACHER" && <button type="button" className="v8-secondary v8-auto eq-delete-chapter" disabled={busy} aria-label={`${t.removeChapter} : ${c.titre}`} onClick={()=>{if(window.confirm(t.confirmChapter)) void mutate("DELETE",`teacher/modules/${active.id}/chapters/${c.id}/`)}}>{t.removeChapter}</button>}</li>)}</ul>:<p>{t.noChapter}</p>}<p className="v8-hint">{t.later}</p></div></>}
 </section>
}
