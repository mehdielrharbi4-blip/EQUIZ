import os
import shutil

ROOT = os.path.dirname(os.path.abspath(__file__))

def backup_and_write(rel_path: str, content: str):
    full_path = os.path.join(ROOT, rel_path.replace("/", os.sep))
    if os.path.exists(full_path):
        shutil.copy2(full_path, full_path + ".bak")
    os.makedirs(os.path.dirname(full_path), exist_ok=True)
    with open(full_path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"[OK] Mis à jour : {rel_path}")

def backup_and_patch(rel_path: str, replacements: list[tuple[str, str]]):
    full_path = os.path.join(ROOT, rel_path.replace("/", os.sep))
    with open(full_path, "r", encoding="utf-8") as f:
        text = f.read()
    shutil.copy2(full_path, full_path + ".bak")
    for old, new in replacements:
        if old not in text:
            raise RuntimeError(f"Bloc introuvable dans {rel_path} :\n{old[:120]}...")
        text = text.replace(old, new, 1)
    with open(full_path, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"[OK] Patché : {rel_path}")

# 1. Login page : Logo au-dessus de E-QUIZ de façon fluide et centrée
backup_and_patch("frontend/src/app/login/page.tsx", [
    (
        '''      <aside className="eq-brand">
        <div>
          <h1 className="eq-brand-logo">E-QUIZ</h1>
          <p>{localeHook === "ar" ? "منصة التقييم الذكي" : localeHook === "en" ? "Intelligent Assessment Platform" : "Plateforme d’Évaluation Intelligente"}</p>
        </div>''',
        '''      <aside className="eq-brand">
        <div className="eq-brand-header">
          <img
            src="/logo_emines_blanc_transparent.png"
            alt="EMINES - UM6P"
            className="eq-brand-emblem"
          />
          <div className="eq-brand-divider" aria-hidden="true" />
          <h1 className="eq-brand-logo">E-QUIZ</h1>
          <p>{localeHook === "ar" ? "منصة التقييم الذكي" : localeHook === "en" ? "Intelligent Assessment Platform" : "Plateforme d’Évaluation Intelligente"}</p>
        </div>'''
    )
])

# 2. ProfileBar : Suppression de la flèche vers le bas (chevron)
backup_and_patch("frontend/src/lib/context/ProfileBar.tsx", [
    (
        '''      <span className="eq-profile-name"><strong>{user.prenom} {user.nom}</strong><small>{role} <span aria-hidden="true">·</span> {w.active}</small></span>
      <span className="eq-profile-chevron" aria-hidden="true">⌄</span>
    </summary>''',
        '''      <span className="eq-profile-name"><strong>{user.prenom} {user.nom}</strong><small>{role} <span aria-hidden="true">·</span> {w.active}</small></span>
    </summary>'''
    )
])

# 3. ModuleWorkspace :
#    - Ordre création module : Promotion cible -> Mode d'affectation & Collaborateurs -> Orientations pédagogiques
#    - Ligne chapitre : Titre à gauche, espace flexible, puis "Banque de questions" puis "Supprimer le chapitre" côte à côte à droite
backup_and_patch("frontend/src/lib/context/ModuleWorkspace.tsx", [
    (
        '''{role === "TEACHER"&&screen === "info"&&<div className="v8-narrow"><div className="v8-step"><h2>{t.config}</h2></div><form className="v8-card" onSubmit={info}><label className="v8-field">{t.name}<input required maxLength={180} value={draft.titre} placeholder={t.titleHint} onChange={e=>setDraft({...draft,titre:e.target.value})}/></label><label className="v8-field">{t.code}<input required maxLength={64} pattern={"[A-Za-z0-9_\\\\-]+"} dir="ltr" placeholder="CS201" value={draft.code} onChange={e=>setDraft({...draft,code:e.target.value})}/></label><label className="v8-field">{t.promo}<select required value={draft.promotion} onChange={e=>{setDraft({...draft,promotion:e.target.value});setMembership(emptyMembership)}}>{data.promos.map(p=><option key={p.id} value={p.id}>{promoLabel(p)}</option>)}</select></label><label className="v8-field">{t.icon}<select required className="v8-icon-select" value={draft.icone} onChange={e=>setDraft({...draft,icone:e.target.value,types_autorises:defaultOrientations(e.target.value)})}>{data.catalog?.module_icons.map(i=><option key={i.icon} value={i.icon}>{i.icon} {i.labels[lang]}</option>)}</select></label><OrientationPicker allowed={Object.keys(orientationLabels)} value={draft.types_autorises} onChange={v=>setDraft({...draft,types_autorises:v})}/>{draft.promotion && <ModuleMembership key={draft.promotion} token={token} scope={`promotion=${draft.promotion}`} value={membership} onChange={setMembership}/>}<button className="v8-primary" type="submit" disabled={busy||!draft.types_autorises.length}>{t.save}</button></form>{back}</div>}''',
        '''{role === "TEACHER"&&screen === "info"&&<div className="v8-narrow"><div className="v8-step"><h2>{t.config}</h2></div><form className="v8-card eq-module-create-form" onSubmit={info}><label className="v8-field">{t.name}<input required maxLength={180} value={draft.titre} placeholder={t.titleHint} onChange={e=>setDraft({...draft,titre:e.target.value})}/></label><label className="v8-field">{t.code}<input required maxLength={64} pattern={"[A-Za-z0-9_\\\\-]+"} dir="ltr" placeholder="CS201" value={draft.code} onChange={e=>setDraft({...draft,code:e.target.value})}/></label><label className="v8-field">{t.icon}<select required className="v8-icon-select" value={draft.icone} onChange={e=>setDraft({...draft,icone:e.target.value,types_autorises:defaultOrientations(e.target.value)})}>{data.catalog?.module_icons.map(i=><option key={i.icon} value={i.icon}>{i.icon} {i.labels[lang]}</option>)}</select></label><label className="v8-field">{t.promo}<select required value={draft.promotion} onChange={e=>{setDraft({...draft,promotion:e.target.value});setMembership(emptyMembership)}}>{data.promos.map(p=><option key={p.id} value={p.id}>{promoLabel(p)}</option>)}</select></label>{draft.promotion && <ModuleMembership key={draft.promotion} token={token} scope={`promotion=${draft.promotion}`} value={membership} onChange={setMembership}/>}<OrientationPicker allowed={Object.keys(orientationLabels)} value={draft.types_autorises} onChange={v=>setDraft({...draft,types_autorises:v})}/><button className="v8-primary" type="submit" disabled={busy||!draft.types_autorises.length}>{t.save}</button></form>{back}</div>}'''
    ),
    (
        '''{role==="TEACHER"&&<button type="button" className="v8-secondary v8-auto eq-delete-chapter" disabled={busy} aria-label={`${t.removeChapter} : ${c.titre}`} onClick={()=>{if(window.confirm(t.confirmChapter))void mutate("DELETE",`teacher/modules/${active.id}/chapters/${c.id}/`)}}>{t.removeChapter}</button>}{role==="TEACHER"&&<button type="button" className="v8-secondary v8-auto" aria-expanded={bankChapter===c.id} onClick={()=>setBankChapter(bankChapter===c.id?null:c.id)}>Banque de questions</button>}''',
        '''{role==="TEACHER"&&<div className="eq-chapter-actions"><button type="button" className="v8-secondary v8-auto" aria-expanded={bankChapter===c.id} onClick={()=>setBankChapter(bankChapter===c.id?null:c.id)}>Banque de questions</button><button type="button" className="v8-secondary v8-auto eq-delete-chapter" disabled={busy} aria-label={`${t.removeChapter} : ${c.titre}`} onClick={()=>{if(window.confirm(t.confirmChapter))void mutate("DELETE",`teacher/modules/${active.id}/chapters/${c.id}/`)}}>{t.removeChapter}</button></div>}'''
    )
])

# 4. ModulePeople : Boutons segmentés fluides pour le mode d'affectation + carte esthétique pour les collaborateurs
backup_and_patch("frontend/src/lib/context/ModulePeople.tsx", [
    (
        '''export function ModuleMembership({ token, scope, value, onChange }: {
  token: string; scope: string; value: Membership; onChange: (value: Membership) => void
}) {
  return <div className="eq-membership">
    <label className="v8-field">Affectation des étudiants<select value={value.enrollment_mode} onChange={event => onChange({
      ...value, enrollment_mode: event.target.value === "selected" ? "selected" : "promotion",
    })}><option value="promotion">Toute la promotion</option><option value="selected">Étudiants sélectionnés</option></select></label>
    {value.enrollment_mode === "selected" && <PeoplePicker token={token} scope={scope} kind="students" label="Étudiants" value={value.students} onChange={students => onChange({ ...value, students })} />}
    <details open={value.collaborators.length ? true : undefined}><summary>Professeurs collaborateurs ({value.collaborators.length})</summary>
      <PeoplePicker token={token} scope={scope} kind="teachers" label="Professeurs éligibles" value={value.collaborators} onChange={collaborators => onChange({ ...value, collaborators })} />
    </details>
  </div>
}''',
        '''export function ModuleMembership({ token, scope, value, onChange }: {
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
    <details className="eq-collab-card" open={value.collaborators.length ? true : undefined}>
      <summary className="eq-collab-summary">
        <span>Professeurs collaborateurs</span>
        <span className="v8-badge v8-blue">{value.collaborators.length}</span>
      </summary>
      <div className="eq-collab-body">
        <PeoplePicker token={token} scope={scope} kind="teachers" label="Professeurs éligibles" value={value.collaborators} onChange={collaborators => onChange({ ...value, collaborators })} />
      </div>
    </details>
  </div>
}'''
    )
])

# 5. ChapterBank : Onglets "Questions disponibles" vs "Ajouter des questions" (Configuration -> Import JSON / Conversion XML-HTML)
backup_and_patch("frontend/src/lib/context/ChapterBank.tsx", [
    (
        '''  const [busy, setBusy] = useState(false)
  const [mode, setMode] = useState<"file" | "manual" | "convert">("file")
  const [draft, setDraft] = useState<BankInput>(blank)''',
        '''  const [busy, setBusy] = useState(false)
  const [tab, setTab] = useState<"list" | "add">("list")
  const [mode, setMode] = useState<"file" | "manual" | "convert">("file")
  const [draft, setDraft] = useState<BankInput>(blank)'''
    ),
    (
        '''    const result = await chapterApi<{ imported: number }>(token, path, { body })
    setFile(null); setDraft(blank()); setPage(1); setRevision(value => value + 1)
    setNotice(`${result.imported} question(s) ajoutée(s).`)''',
        '''    const result = await chapterApi<{ imported: number }>(token, path, { body })
    setFile(null); setDraft(blank()); setPage(1); setRevision(value => value + 1); setTab("list")
    setNotice(`${result.imported} question(s) ajoutée(s).`)'''
    ),
    (
        '''    {error && <p role="alert">{error}</p>}{notice && <p role="status">{notice}</p>}
    <div className="eq-compact-actions">
      <button type="button" className="v8-secondary v8-auto" aria-pressed={mode === "file"} onClick={() => { setMode("file"); setFile(null) }}>Importer un JSON</button>
      <button type="button" className="v8-secondary v8-auto" aria-pressed={mode === "manual"} onClick={() => setMode("manual")}>Ajouter une question</button>
      <button type="button" className="v8-secondary v8-auto" aria-pressed={mode === "convert"} onClick={() => { setMode("convert"); setFile(null) }}>Convertir XML ou HTML</button>
    </div>
    {mode === "convert" ? <div>
      <p>XML Moodle à réponse unique ou HTML structuré E-QUIZ. La conversion s’effectue dans votre navigateur.</p>
      <label className="v8-field">Fichier à convertir<input type="file" accept=".xml,.html,.htm" disabled={busy}
        onChange={event => { const source = event.target.files?.[0]; if (source) void run(() => convert(source)) }} /></label>
    </div> : <form onSubmit={event => { event.preventDefault(); void run(add) }}>
      <fieldset disabled={busy}>
        <div className="eq-bank-choice">
          <label className="v8-field">Difficulté<select value={difficulty} onChange={event => setDifficulty(event.target.value as Difficulty)}>{Object.entries(difficulties).map(([key, text]) => <option key={key} value={key}>{text}</option>)}</select></label>
          <label className="v8-field">Orientation pédagogique<select value={orientation} onChange={event => setOrientation(event.target.value)}>{orientations.map(value => <option key={value} value={value}>{label(value)}</option>)}</select></label>
        </div>
        <label className="v8-field">Description pédagogique<textarea required maxLength={4000} rows={2} value={description} onChange={event => setDescription(event.target.value)} /></label>
        {mode === "manual" ? <QuestionFields manual value={draft} onChange={setDraft} /> : <>
          <label className="v8-field">Nombre de questions attendu<input type="number" min={1} max={500} required value={count} onChange={event => setCount(Number(event.target.value))} /></label>
          <label className="v8-field">Fichier JSON<input type="file" key={revision} onChange={event => {
            const selected = event.target.files?.[0] ?? null
            if (selected && !/\\.json$/i.test(selected.name)) {
              setMode("convert"); setFile(null)
              if (/\\.(xml|html?)$/i.test(selected.name)) void run(() => convert(selected))
              else setError("Convertissez ce fichier au format JSON.")
            } else setFile(selected)
          }} /></label>
          {file && <p>{file.name}</p>}
        </>}
        <button type="submit" className="v8-primary v8-auto" disabled={mode === "file" && !file}>{busy ? "Enregistrement…" : "Enregistrer dans la banque"}</button>
      </fieldset>
    </form>}
    {data?.batches?.length ? <details><summary>Imports et déclarations pédagogiques</summary><ul>{data.batches.map(batch => <li key={batch.id}><strong>{difficulties[batch.difficulty]} · {label(batch.orientation)} · {batch.available}/{batch.expected_count}</strong><p>{batch.description}</p></li>)}</ul></details> : null}
    <div className="eq-bank-choice">
      <label className="v8-field">Filtrer par difficulté<select value={filterDifficulty} onChange={event => { setPage(1); setFilterDifficulty(event.target.value) }}><option value="">Toutes les difficultés</option>{Object.entries(difficulties).map(([key, text]) => <option key={key} value={key}>{text}</option>)}</select></label>
      <label className="v8-field">Filtrer par orientation<select value={filterOrientation} onChange={event => { setPage(1); setFilterOrientation(event.target.value) }}><option value="">Toutes les orientations</option>{orientations.map(value => <option key={value} value={value}>{label(value)}</option>)}</select></label>
    </div>
    {!data ? !error && <WorkspaceLoading label="Chargement de la banque…" compact /> : !data.results.length ? <p>Aucune question pour cette sélection.</p> :
      <ul className="eq-bank-questions">{data.results.map(question => <li key={question.id}>
        <p><strong>{question.stem}</strong></p><small>{question.external_id} · {difficulties[question.difficulty]} · {label(question.orientation)}</small>
        <details><summary>Propositions et réponses</summary><ol type="A">{question.choices.map((choice, index) => <li key={choice}>{choice} {question.correct.includes(bankLetters[index]) ? "✓" : ""}{question.explanations[index] !== "-" && <small> · {question.explanations[index]}</small>}</li>)}</ol></details>
        <div className="eq-compact-actions"><button type="button" className="v8-secondary v8-auto" disabled={busy} onClick={() => setEdit(question)}>Modifier</button>
          <button type="button" className="v8-secondary v8-auto" disabled={busy} onClick={() => {
            if (window.confirm("Retirer cette question de la banque ?")) void run(async () => {
              await chapterApi(token, path + question.id + "/", { method: "DELETE" })
              setEdit(null); setPage(1); setRevision(value => value + 1); setNotice("Question retirée.")
            })
          }}>Retirer</button></div>
        {edit?.id === question.id && <form onSubmit={event => { event.preventDefault(); void run(save) }}><fieldset disabled={busy}>
          <QuestionFields value={edit} onChange={value => setEdit({ ...edit, ...value })} />
          <div className="eq-compact-actions"><button className="v8-primary v8-auto">Enregistrer</button><button type="button" className="v8-secondary v8-auto" onClick={() => setEdit(null)}>Annuler</button></div>
        </fieldset></form>}
      </li>)}</ul>}
    {data && (page > 1 || data.has_next) && <div className="eq-compact-actions">
      <button type="button" className="v8-secondary v8-auto" disabled={page === 1} onClick={() => setPage(value => value - 1)}>Précédent</button>
      <button type="button" className="v8-secondary v8-auto" disabled={!data.has_next} onClick={() => setPage(value => value + 1)}>Suivant</button>
    </div>}''',
        '''    {error && <p role="alert">{error}</p>}{notice && <p role="status">{notice}</p>}
    <div className="eq-segmented-pills" role="tablist" aria-label="Actions de la banque">
      <button type="button" role="tab" className="eq-pill-btn" aria-selected={tab === "list"} onClick={() => setTab("list")}>Questions disponibles {data ? `(${data.total})` : ""}</button>
      <button type="button" role="tab" className="eq-pill-btn" aria-selected={tab === "add"} onClick={() => setTab("add")}>+ Ajouter des questions</button>
    </div>
    {tab === "add" ? <div className="eq-bank-add-panel">
      <form onSubmit={event => { event.preventDefault(); void run(add) }}>
        <fieldset disabled={busy}>
          <h4 className="eq-bank-step-title">1. Configuration pédagogique</h4>
          <div className="eq-bank-choice">
            <label className="v8-field">Difficulté<select value={difficulty} onChange={event => setDifficulty(event.target.value as Difficulty)}>{Object.entries(difficulties).map(([key, text]) => <option key={key} value={key}>{text}</option>)}</select></label>
            <label className="v8-field">Orientation pédagogique<select value={orientation} onChange={event => setOrientation(event.target.value)}>{orientations.map(value => <option key={value} value={value}>{label(value)}</option>)}</select></label>
          </div>
          <label className="v8-field">Concept / Description pédagogique<textarea required maxLength={4000} rows={2} placeholder="Ex. Classes, objets, héritage et encapsulation" value={description} onChange={event => setDescription(event.target.value)} /></label>
          {mode !== "manual" && <label className="v8-field">Nombre de questions<input type="number" min={1} max={500} required value={count} onChange={event => setCount(Number(event.target.value))} /></label>}

          <h4 className="eq-bank-step-title">2. Source des questions</h4>
          <div className="eq-compact-actions" style={{ marginBottom: "12px" }}>
            <button type="button" className="eq-pill-btn" aria-pressed={mode === "file"} onClick={() => { setMode("file"); setFile(null) }}>Importer un fichier JSON</button>
            <button type="button" className="eq-pill-btn" aria-pressed={mode === "convert"} onClick={() => { setMode("convert"); setFile(null) }}>Convertir XHTML / HTML / XML en JSON</button>
            <button type="button" className="eq-pill-btn" aria-pressed={mode === "manual"} onClick={() => setMode("manual")}>Saisie manuelle</button>
          </div>

          {mode === "convert" ? <div className="eq-convert-box">
            <p className="eq-muted">Vous n’avez pas encore de fichier JSON ? Sélectionnez un fichier XHTML, HTML structuré E-QUIZ ou XML Moodle pour le convertir automatiquement en JSON prêt à importer.</p>
            <label className="v8-field">Fichier XHTML, HTML ou XML<input type="file" accept=".xml,.html,.htm,.xhtml" disabled={busy}
              onChange={event => { const source = event.target.files?.[0]; if (source) void run(() => convert(source)) }} /></label>
          </div> : mode === "manual" ? <QuestionFields manual value={draft} onChange={setDraft} /> : <>
            <label className="v8-field">Fichier JSON<input type="file" accept=".json,application/json" key={revision} onChange={event => {
              const selected = event.target.files?.[0] ?? null
              if (selected && !/\\.json$/i.test(selected.name)) {
                setMode("convert"); setFile(null)
                if (/\\.(xml|x?html?)$/i.test(selected.name)) void run(() => convert(selected))
                else setError("Convertissez ce fichier au format JSON.")
              } else setFile(selected)
            }} /></label>
            {file && <p className="eq-muted">Fichier prêt : <strong>{file.name}</strong></p>}
          </>}
          {mode !== "convert" && <button type="submit" className="v8-primary v8-auto" style={{ marginTop: "12px" }} disabled={mode === "file" && !file}>{busy ? "Enregistrement…" : "Enregistrer dans la banque"}</button>}
        </fieldset>
      </form>
    </div> : <>
      {data?.batches?.length ? <details><summary>Imports et déclarations pédagogiques</summary><ul>{data.batches.map(batch => <li key={batch.id}><strong>{difficulties[batch.difficulty]} · {label(batch.orientation)} · {batch.available}/{batch.expected_count}</strong><p>{batch.description}</p></li>)}</ul></details> : null}
      <div className="eq-bank-choice">
        <label className="v8-field">Filtrer par difficulté<select value={filterDifficulty} onChange={event => { setPage(1); setFilterDifficulty(event.target.value) }}><option value="">Toutes les difficultés</option>{Object.entries(difficulties).map(([key, text]) => <option key={key} value={key}>{text}</option>)}</select></label>
        <label className="v8-field">Filtrer par orientation<select value={filterOrientation} onChange={event => { setPage(1); setFilterOrientation(event.target.value) }}><option value="">Toutes les orientations</option>{orientations.map(value => <option key={value} value={value}>{label(value)}</option>)}</select></label>
      </div>
      {!data ? !error && <WorkspaceLoading label="Chargement de la banque…" compact /> : !data.results.length ? <p>Aucune question pour cette sélection.</p> :
        <ul className="eq-bank-questions">{data.results.map(question => <li key={question.id}>
          <p><strong>{question.stem}</strong></p><small>{question.external_id} · {difficulties[question.difficulty]} · {label(question.orientation)}</small>
          <details><summary>Propositions et réponses</summary><ol type="A">{question.choices.map((choice, index) => <li key={choice}>{choice} {question.correct.includes(bankLetters[index]) ? "✓" : ""}{question.explanations[index] !== "-" && <small> · {question.explanations[index]}</small>}</li>)}</ol></details>
          <div className="eq-compact-actions"><button type="button" className="v8-secondary v8-auto" disabled={busy} onClick={() => setEdit(question)}>Modifier</button>
            <button type="button" className="v8-secondary v8-auto" disabled={busy} onClick={() => {
              if (window.confirm("Retirer cette question de la banque ?")) void run(async () => {
                await chapterApi(token, path + question.id + "/", { method: "DELETE" })
                setEdit(null); setPage(1); setRevision(value => value + 1); setNotice("Question retirée.")
              })
            }}>Retirer</button></div>
          {edit?.id === question.id && <form onSubmit={event => { event.preventDefault(); void run(save) }}><fieldset disabled={busy}>
            <QuestionFields value={edit} onChange={value => setEdit({ ...edit, ...value })} />
            <div className="eq-compact-actions"><button className="v8-primary v8-auto">Enregistrer</button><button type="button" className="v8-secondary v8-auto" onClick={() => setEdit(null)}>Annuler</button></div>
          </fieldset></form>}
        </li>)}</ul>}
      {data && (page > 1 || data.has_next) && <div className="eq-compact-actions">
        <button type="button" className="v8-secondary v8-auto" disabled={page === 1} onClick={() => setPage(value => value - 1)}>Précédent</button>
        <button type="button" className="v8-secondary v8-auto" disabled={!data.has_next} onClick={() => setPage(value => value + 1)}>Suivant</button>
      </div>}
    </>}'''
    )
])

# 6. AssignmentsPanel :
#    - Suppression de l'espace excessif entre le titre du devoir ouvert et le badge Brouillon
#    - Sélection fluide des chapitres
backup_and_patch("frontend/src/lib/context/AssignmentsPanel.tsx", [
    (
        '''<fieldset className="eq-builder-documents" disabled={busy}><legend>Banques de questions</legend>{docs.map(chapter=><label key={chapter.id} className="eq-builder-doc"><input type="checkbox" checked={selected.includes(chapter.id)} onChange={event=>setSelected(old=>event.target.checked?[...old,chapter.id]:old.filter(id=>id!==chapter.id))}/><span>{chapter.titre}</span></label>)}</fieldset>''',
        '''<fieldset className="eq-builder-documents" disabled={busy}><legend>Banques de questions</legend><div className="eq-chapter-pills">{docs.map(chapter=>{const isChecked=selected.includes(chapter.id);return <label key={chapter.id} className="eq-chapter-pill" data-selected={isChecked}><input type="checkbox" checked={isChecked} onChange={event=>setSelected(old=>event.target.checked?[...old,chapter.id]:old.filter(id=>id!==chapter.id))}/><span className="eq-chapter-pill-check" aria-hidden="true">{isChecked?"✓":""}</span><span>{chapter.titre}</span></label>})}</div></fieldset>'''
    ),
    (
        '''  <header className="eq-assignment-detail-head"><div><span className="eq-session-eyebrow">{detail.module}</span><h2>{detail.title}</h2><p>{detail.count} questions · {teacher?(detail.published?"Devoir publié":"Vérification du brouillon"):detail.submitted?"Devoir remis":"Devoir obligatoire"}</p></div><span className="eq-status-chip">{detail.closed?"Clôturé":detail.published?"Publié":"Brouillon"}</span></header>''',
        '''  <header className="eq-assignment-detail-head"><div className="eq-assignment-detail-title"><div className="eq-assignment-detail-top"><span className="eq-session-eyebrow">{detail.module}</span><span className="eq-status-chip">{detail.closed?"Clôturé":detail.published?"Publié":"Brouillon"}</span></div><h2>{detail.title}</h2><p>{detail.count} questions · {teacher?(detail.published?"Devoir publié":"Vérification du brouillon"):detail.submitted?"Devoir remis":"Devoir obligatoire"}</p></div></header>'''
    )
])

# 7. QuizWorkspace : Boutons pilules fluides pour la sélection des chapitres côté étudiant
backup_and_patch("frontend/src/lib/context/QuizWorkspace.tsx", [
    (
        '''      <QuizStep number={2} title="Chapitres" description="Sélectionnez un ou plusieurs chapitres.">
        <div className="eq-people-results">{options.chapters.map(chapter => <label key={chapter.id}>
          <input type="checkbox" disabled={!chapter.count} checked={chapters.includes(chapter.id)} onChange={event => {
            setError(""); setChapters(previous => event.target.checked ? [...previous, chapter.id] : previous.filter(id => id !== chapter.id))
          }} /> {chapter.titre} · {chapter.count} question(s)
        </label>)}</div>
        {!options.chapters.some(chapter => chapter.count) && <p>Aucune question disponible dans les banques de ce module.</p>}
      </QuizStep>''',
        '''      <QuizStep number={2} title="Chapitres" description="Sélectionnez un ou plusieurs chapitres.">
        <div className="eq-chapter-pills">{options.chapters.map(chapter => {
          const isSelected = chapters.includes(chapter.id)
          return <label key={chapter.id} className="eq-chapter-pill" data-selected={isSelected} data-disabled={!chapter.count}>
            <input type="checkbox" disabled={!chapter.count} checked={isSelected} onChange={event => {
              setError(""); setChapters(previous => event.target.checked ? [...previous, chapter.id] : previous.filter(id => id !== chapter.id))
            }} />
            <span className="eq-chapter-pill-check" aria-hidden="true">{isSelected ? "✓" : ""}</span>
            <span className="eq-chapter-pill-body">
              <strong>{chapter.titre}</strong>
              <small>{chapter.count} question(s)</small>
            </span>
          </label>
        })}</div>
        {!options.chapters.some(chapter => chapter.count) && <p>Aucune question disponible dans les banques de ce module.</p>}
      </QuizStep>'''
    )
])

# 8. StatisticsReports : Synthèse IA tout en haut au-dessus des statistiques représentatives
backup_and_patch("frontend/src/lib/context/StatisticsReports.tsx", [
    (
        ''' return <>
  <div className="grid grid-cols-2 gap-3">
   <article className="eq-quiz-card"><p className="eq-muted">{w.copies}</p><strong className="text-3xl">{evaluation.submitted}</strong></article>
   <article className="eq-quiz-card"><p className="eq-muted">{w.average}</p><strong className="text-3xl">{evaluation.average===null?"–":display.format(evaluation.average)}</strong></article>
  </div>
  <article className="eq-quiz-card space-y-3">
   <h3>{w.hardest}</h3>
   {incorrect.length>0 ? <Bars items={incorrect.map(q=>{
    const errors=q.total-q.correct
    const rate=100*errors/q.total
    return {title:q.stem,value:rate,detail:`${display.format(rate)} % · ${errors}/${q.total} ${w.attempts}`}
   })}/> : <p className="eq-muted">{evaluation.submitted?w.noErrors:w.empty}</p>}
  </article>
  <article className="eq-quiz-card space-y-3">
   <div className="flex flex-wrap items-center justify-between gap-3">
    <h3>{w.summary}</h3>
    <button type="button" className="eq-user-secondary" disabled={busy||!evaluation.submitted} onClick={()=>void generate()}>{busy?w.generating:w.generate}</button>
   </div>
   <div aria-live="polite">{summary?.status==="ready"?
    <p className="whitespace-pre-line">{summary.text}</p>:
    <p className="eq-muted">{summary?.status==="unconfigured"?w.unconfigured:summary?.status==="retry"?w.retry:summary?.status==="empty"?w.empty:w.summaryHint}</p>}</div>
  </article>''',
        ''' return <>
  <article className="eq-quiz-card space-y-3">
   <div className="flex flex-wrap items-center justify-between gap-3">
    <h3>{w.summary}</h3>
    <button type="button" className="eq-user-secondary" disabled={busy||!evaluation.submitted} onClick={()=>void generate()}>{busy?w.generating:w.generate}</button>
   </div>
   <div aria-live="polite">{summary?.status==="ready"?
    <p className="whitespace-pre-line">{summary.text}</p>:
    <p className="eq-muted">{summary?.status==="unconfigured"?w.unconfigured:summary?.status==="retry"?w.retry:summary?.status==="empty"?w.empty:w.summaryHint}</p>}</div>
  </article>
  <div className="grid grid-cols-2 gap-3">
   <article className="eq-quiz-card"><p className="eq-muted">{w.copies}</p><strong className="text-3xl">{evaluation.submitted}</strong></article>
   <article className="eq-quiz-card"><p className="eq-muted">{w.average}</p><strong className="text-3xl">{evaluation.average===null?"–":display.format(evaluation.average)}</strong></article>
  </div>
  <article className="eq-quiz-card space-y-3">
   <h3>{w.hardest}</h3>
   {incorrect.length>0 ? <Bars items={incorrect.map(q=>{
    const errors=q.total-q.correct
    const rate=100*errors/q.total
    return {title:q.stem,value:rate,detail:`${display.format(rate)} % · ${errors}/${q.total} ${w.attempts}`}
   })}/> : <p className="eq-muted">{evaluation.submitted?w.noErrors:w.empty}</p>}
  </article>'''
    )
])

# 9. CSS (globals.css & fast-workspace.css) : Styles harmonisés et fluides
with open(os.path.join(ROOT, "frontend/src/app/globals.css"), "r", encoding="utf-8") as f:
    gcss = f.read()
shutil.copy2(os.path.join(ROOT, "frontend/src/app/globals.css"), os.path.join(ROOT, "frontend/src/app/globals.css.bak"))
gcss += """
/* --- E-QUIZ UI Polish : Login logo & Profile clean trigger --- */
.eq-brand-header {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 16px;
}
.eq-brand-emblem {
  width: clamp(130px, 16vw, 175px);
  height: auto;
  object-fit: contain;
  display: block;
}
.eq-brand-divider {
  width: 44px;
  height: 2px;
  border-radius: 99px;
  background: rgba(255, 255, 255, 0.28);
}
.eq-profile-chevron {
  display: none !important;
}
"""
with open(os.path.join(ROOT, "frontend/src/app/globals.css"), "w", encoding="utf-8") as f:
    f.write(gcss)
print("[OK] Mis à jour : frontend/src/app/globals.css")

with open(os.path.join(ROOT, "frontend/src/app/fast-workspace.css"), "r", encoding="utf-8") as f:
    fcss = f.read()
shutil.copy2(os.path.join(ROOT, "frontend/src/app/fast-workspace.css"), os.path.join(ROOT, "frontend/src/app/fast-workspace.css.bak"))
fcss += """
/* --- E-QUIZ UI Polish : Chapitres, Banque, Affectation, Devoirs & Pilules --- */
.eq-chapter-list .eq-chapter-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}
.eq-chapter-row .eq-chapter-label {
  margin-inline-end: auto;
}
.eq-chapter-actions {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

/* Pilules et boutons segmentés fluides */
.eq-segmented-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-block: 8px 14px;
}
.eq-pill-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  min-height: 42px;
  padding: 9px 16px;
  border-radius: 999px;
  border: 1.5px solid var(--eq-border);
  background: var(--eq-surface);
  color: var(--eq-fg);
  font-size: 13.5px;
  font-weight: 600;
  cursor: pointer;
  transition: background-color 0.18s ease, border-color 0.18s ease, color 0.18s ease, box-shadow 0.18s ease;
}
.eq-pill-btn:hover:not(:disabled) {
  border-color: var(--eq-blue-primary);
  background: color-mix(in srgb, var(--eq-blue-primary) 5%, var(--eq-surface));
}
.eq-pill-btn[aria-pressed="true"],
.eq-pill-btn[aria-selected="true"] {
  border-color: var(--eq-blue-primary);
  background: color-mix(in srgb, var(--eq-blue-primary) 11%, var(--eq-surface));
  color: var(--eq-blue-dark);
  box-shadow: 0 2px 8px color-mix(in srgb, var(--eq-blue-primary) 14%, transparent);
}
:root.dark .eq-pill-btn[aria-pressed="true"],
:root.dark .eq-pill-btn[aria-selected="true"] {
  color: var(--eq-blue-primary);
}

/* Section Professeurs collaborateurs & création de module */
.eq-module-create-form .eq-orientation-picker {
  margin-block: 16px;
}
.eq-membership-block {
  display: grid;
  gap: 6px;
}
.eq-field-label {
  font-size: 13px;
  font-weight: 600;
  color: var(--eq-fg);
}
.eq-collab-card {
  border: 1px solid var(--eq-border);
  border-radius: 14px;
  background: color-mix(in srgb, var(--eq-blue-primary) 3%, var(--eq-surface));
  overflow: hidden;
  transition: border-color 0.18s ease;
}
.eq-collab-card[open] {
  border-color: var(--eq-blue-primary);
}
.eq-collab-summary {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 13px 16px;
  font-size: 14px;
  font-weight: 650;
  color: var(--eq-marine);
  cursor: pointer;
  list-style: none;
}
.eq-collab-summary::-webkit-details-marker {
  display: none;
}
.eq-collab-body {
  padding: 0 16px 16px;
}

/* Banque de questions : panneau d'ajout */
.eq-bank-add-panel {
  border: 1px solid var(--eq-border);
  border-radius: 14px;
  padding: 18px;
  background: color-mix(in srgb, var(--eq-blue-primary) 2.5%, var(--eq-surface));
}
.eq-bank-step-title {
  font-size: 14px;
  font-weight: 700;
  color: var(--eq-marine);
  margin: 14px 0 10px;
}
.eq-bank-step-title:first-child {
  margin-top: 0;
}
.eq-convert-box {
  padding: 14px;
  border-radius: 12px;
  border: 1px dashed var(--eq-border);
  background: var(--eq-surface);
  display: grid;
  gap: 10px;
}

/* Modalités & en-tête de devoir alignés sans vide */
.eq-builder-options {
  grid-template-columns: repeat(3, minmax(0, 1fr)) !important;
  align-items: end;
}
@media (max-width: 760px) {
  .eq-builder-options {
    grid-template-columns: 1fr !important;
  }
}
.eq-assignment-detail-head {
  justify-content: flex-start;
}
.eq-assignment-detail-title {
  display: grid;
  gap: 4px;
}
.eq-assignment-detail-top {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

/* Sélection fluide des chapitres (boutons/pilules interactifs) */
.eq-chapter-pills {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(260px, 100%), 1fr));
  gap: 10px;
}
.eq-chapter-pill {
  position: relative;
  display: flex;
  align-items: center;
  gap: 12px;
  min-height: 52px;
  padding: 12px 15px;
  border-radius: 13px;
  border: 1.5px solid var(--eq-border);
  background: var(--eq-surface);
  cursor: pointer;
  transition: border-color 0.16s ease, background-color 0.16s ease, box-shadow 0.16s ease, transform 0.16s ease;
}
.eq-chapter-pill input[type="checkbox"] {
  position: absolute;
  opacity: 0;
  pointer-events: none;
}
.eq-chapter-pill:hover:not([data-disabled="true"]) {
  border-color: var(--eq-blue-primary);
  background: color-mix(in srgb, var(--eq-blue-primary) 4%, var(--eq-surface));
}
.eq-chapter-pill[data-selected="true"] {
  border-color: var(--eq-blue-primary);
  background: color-mix(in srgb, var(--eq-blue-primary) 9%, var(--eq-surface));
  box-shadow: 0 2px 10px color-mix(in srgb, var(--eq-blue-primary) 12%, transparent);
}
.eq-chapter-pill[data-disabled="true"] {
  opacity: 0.55;
  cursor: not-allowed;
}
.eq-chapter-pill-check {
  flex: none;
  width: 22px;
  height: 22px;
  border-radius: 7px;
  border: 1.5px solid var(--eq-border);
  background: var(--eq-surface);
  color: #fff;
  font-size: 13px;
  font-weight: 800;
  display: grid;
  place-items: center;
  transition: background-color 0.16s ease, border-color 0.16s ease;
}
.eq-chapter-pill[data-selected="true"] .eq-chapter-pill-check {
  background: var(--eq-blue-primary);
  border-color: var(--eq-blue-primary);
}
.eq-chapter-pill-body {
  display: grid;
  gap: 2px;
  min-width: 0;
}
.eq-chapter-pill-body strong {
  font-size: 13.5px;
  font-weight: 650;
  color: var(--eq-marine);
  overflow-wrap: anywhere;
}
.eq-chapter-pill-body small {
  font-size: 12px;
  color: var(--eq-fg-muted);
}
"""
with open(os.path.join(ROOT, "frontend/src/app/fast-workspace.css"), "w", encoding="utf-8") as f:
    f.write(fcss)
print("[OK] Mis à jour : frontend/src/app/fast-workspace.css")
print("\nTerminé ! Vous pouvez lancer `npm run dev` ou `npm test` dans frontend/.")