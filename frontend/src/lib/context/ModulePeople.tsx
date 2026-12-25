"use client"

import { useEffect, useState } from "react"
import {Popup} from "./Popup"
import { chapterApi, type Page } from "./chapter-api"

export type Person = { id: string; nom: string; prenom: string }
export type Membership = { enrollment_mode: "promotion" | "selected"; students: Person[]; collaborators: Person[] }
export const emptyMembership: Membership = { enrollment_mode: "promotion", students: [], collaborators: [] }

export function membershipPayload(value: Membership) {
  return { enrollment_mode: value.enrollment_mode, students: value.enrollment_mode === "selected" ? value.students.map(p => p.id) : [],
    collaborators: value.collaborators.map(p => p.id) }
}

export function PeoplePicker({ token, scope, kind, value, onChange, label }: {
  token: string; scope: string; kind: "teachers" | "students" | "recipients"; value: Person[]; onChange: (rows: Person[]) => void; label: string
}) {
  const [search, setSearch] = useState("")
  const [page, setPage] = useState(1)
  const [data, setData] = useState<Page<Person> | null>(null)
  const [error, setError] = useState("")
  useEffect(() => {
    const controller = new AbortController()
    const timer = window.setTimeout(() => {
      chapterApi<Page<Person>>(token, `teacher/module-people/?${scope}&kind=${kind}&q=${encodeURIComponent(search)}&page=${page}`, { signal: controller.signal })
        .then(result => { if (!controller.signal.aborted) { setData(result); setError("") } })
        .catch((err: Error) => { if (!controller.signal.aborted) setError(err.message) })
    }, search ? 200 : 0)
    return () => { window.clearTimeout(timer); controller.abort() }
  }, [token, scope, kind, search, page])
  function toggle(row: Person) {
    onChange(value.some(person => person.id === row.id) ? value.filter(person => person.id !== row.id) : [...value, row])
  }
  return <div className="eq-people-picker"><div className="eq-people-picker-head"><span className="eq-people-picker-title">{label}</span></div>
    <input aria-label={`Rechercher · ${label}`} placeholder="Rechercher par nom ou prénom" value={search}
      onChange={event => { setSearch(event.target.value); setPage(1); setData(null) }} />
    {!!value.length && <ul className="eq-people-selected">{value.map(row => <li key={row.id}>
      <button type="button" className="v8-secondary v8-auto" onClick={() => toggle(row)} aria-label={`Retirer ${row.prenom} ${row.nom}`}>{row.prenom} {row.nom} ×</button>
    </li>)}</ul>}
    {error ? <p role="alert">{error}</p> : !data ? <p role="status">Chargement…</p> :
      !data.results.length ? <div className="eq-people-empty"><strong>{kind === "teachers" ? "Aucun professeur éligible." : "Aucun résultat."}</strong><span>{kind === "teachers" ? "Aucun collègue disponible pour ce module ou cette recherche." : "Aucune personne ne correspond à votre recherche."}</span></div> : <div className="eq-people-results">{data.results.map(row =>
        <label key={row.id}><input type="checkbox" checked={value.some(person => person.id === row.id)} onChange={() => toggle(row)} />
          {row.prenom} {row.nom}
        </label>)}</div>}
    {data && (page > 1 || data.has_next) && <div className="eq-compact-actions">
      <button type="button" className="v8-secondary v8-auto" disabled={page === 1} onClick={() => { setPage(page - 1); setData(null) }}>Précédent</button>
      <button type="button" className="v8-secondary v8-auto" disabled={!data.has_next} onClick={() => { setPage(page + 1); setData(null) }}>Suivant</button>
    </div>}
  </div>
}

export function ModuleMembership({ token, scope, value, onChange }: {
  token: string; scope: string; value: Membership; onChange: (value: Membership) => void
}) {
  return <div className="eq-membership">
    <div className="eq-membership-block">
      <span className="eq-field-label">Mode d’affectation des étudiants</span>
      <div className="eq-segmented-pills" role="group" aria-label="Mode d’affectation des étudiants">
        <button
          type="button"
          className="eq-pill-btn"
          aria-pressed={value.enrollment_mode === "promotion"}
          onClick={() => onChange({ ...value, enrollment_mode: "promotion" })}
        >
          Toute la promotion
        </button>
        <button
          type="button"
          className="eq-pill-btn"
          aria-pressed={value.enrollment_mode === "selected"}
          onClick={() => onChange({ ...value, enrollment_mode: "selected" })}
        >
          Sélectionner des élèves
        </button>
      </div>
    </div>
    {value.enrollment_mode === "selected" && <PeoplePicker token={token} scope={scope} kind="students" label="Élèves de la promotion" value={value.students} onChange={students => onChange({ ...value, students })} />}
    <div className="eq-membership-block">
    <span className="eq-field-label">Professeurs collaborateurs</span>
    <details className="eq-collab-card" open={value.collaborators.length ? true : undefined}>
      <summary className="eq-collab-summary">
        <span>{value.collaborators.length ? "Professeurs sélectionnés" : "Choisir des professeurs"}</span>
        <span className="v8-badge v8-blue">{value.collaborators.length}</span>
      </summary>
      <div className="eq-collab-body">
        <PeoplePicker token={token} scope={scope} kind="teachers" label="Professeurs éligibles" value={value.collaborators} onChange={collaborators => onChange({ ...value, collaborators })} />
      </div>
    </details>
    </div>
  </div>
}

export function ModuleMembershipSettings({ token, moduleId, onSave }: { token: string; moduleId: string; onSave: (value: Membership) => void }) {
  const [value, setValue] = useState<Membership | null>(null)
  const [error, setError] = useState("")
  const [saving, setSaving] = useState(false)
  const [notice, setNotice] = useState("")
  useEffect(() => {
    const controller = new AbortController()
    chapterApi<Membership>(token, `teacher/module-people/?module=${moduleId}&kind=settings`, { signal: controller.signal })
      .then(data => { if (!controller.signal.aborted) setValue(data) })
      .catch((err: Error) => { if (!controller.signal.aborted) setError(err.message) })
    return () => controller.abort()
  }, [token, moduleId])
  if (!value) return error ? <p role="alert">{error}</p> : <p role="status">Chargement des affectations…</p>
  async function save() {
    if (!value || saving) return
    setSaving(true); setError(""); setNotice("")
    try {
      await chapterApi(token, `teacher/modules/${moduleId}/`, { method: "PATCH", body: membershipPayload(value) })
      setNotice("Affectations enregistrées.")
      onSave(value)
    } catch (err) { setError((err as Error).message) }
    finally { setSaving(false) }
  }
  return <div className="eq-membership">
    <ModuleMembership token={token} scope={`module=${moduleId}`} value={value} onChange={setValue} />
    {error && <Popup error onClose={() => setError("")}>{error}</Popup>}{notice && <Popup onClose={() => setNotice("")}>{notice}</Popup>}
    <button type="button" className="v8-primary v8-auto" onClick={() => void save()}>Enregistrer les affectations</button>
  </div>
}
