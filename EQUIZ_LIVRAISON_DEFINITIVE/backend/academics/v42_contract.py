"""Boundary for SIMPLE 3 LOGIC; historical module name retained for compatibility."""
import hashlib
import json
import re
import unicodedata
from collections import Counter

ORIENTATION = dict(zip(
    ('knowledge','calculation','analysis','application','code','grammar','vocabulary','reading_comprehension'),
    ('concepts','calcul','analyse','application','algo','grammaire','vocabulaire','comprehension')))
REVERSE = {v:k for k,v in ORIENTATION.items()}
# Conservative candidate eligibility; the engine still checks actual suitability.
ELIGIBLE = {
    'concept': ('concepts','analyse','application'),
    'definition': ('concepts','analyse'),
    'formula': ('concepts','calcul','analyse','application'),
    'condition': ('concepts','analyse','application'),
    'method': ('concepts','analyse','application'),
    'example': ('concepts','analyse','application'),
    'exercise': ('calcul','analyse','application'),
    'relation': ('concepts','calcul','analyse','application'),
    'grammar': ('grammaire',), 'vocabulary': ('vocabulaire',),
    'code': ('algo',), 'text': ('comprehension','concepts'),
}
class ContractError(ValueError): pass

def require(condition, reason):
    if not condition: raise ContractError(reason)

def canonical(value):
    return ' '.join(unicodedata.normalize('NFKC',value).casefold().split())

def has_ready_knowledge(payload, version):
    """A READY row alone is insufficient if its payload is absent or empty."""
    return (isinstance(payload, dict) and payload.get("version") == version
            and isinstance(payload.get("items"), list) and bool(payload["items"]))

def snapshot(documents, payloads, module_id, allowed, selected, version):
    unrestricted = selected is None
    if unrestricted:
        allowed, selected = [], []
    else:
        allowed = sorted(ORIENTATION[o] for o in allowed if o in ORIENTATION)
        require(all(o in ORIENTATION for o in selected),'ORIENTATION_NOT_ALLOWED')
        selected = [ORIENTATION[o] for o in selected]
        require(bool(selected) and set(selected)<=set(allowed),'ORIENTATION_NOT_ALLOWED')
    kb={'provenance':'equiz-course-knowledge','module_id':str(module_id),'documents':[]}
    available=set()
    for doc in documents:
        did=str(doc.pk); p=payloads.get(did)
        require(isinstance(p,dict) and p.get('version')==version,'SOURCE_NOT_READY')
        require(isinstance(doc.pages,list) and all(isinstance(x,str) for x in doc.pages),'SOURCE_REFERENCE')
        items=[]; seen=set(); page_contexts={}
        require(isinstance(p.get('items'),list) and bool(p['items']),'SOURCE_NOT_READY')
        for i in p['items']:
            require(isinstance(i,dict),'SOURCE_REFERENCE')
            key,txt,page,a,b=(i.get(k) for k in ('id','evidence','page','start','end'))
            require(isinstance(key,str) and bool(key) and key not in seen and all(type(x) is int for x in (page,a,b)) and 1<=page<=len(doc.pages),'SOURCE_REFERENCE')
            require(isinstance(txt,str) and txt.strip() and 0<=a<b<=len(doc.pages[page-1]) and doc.pages[page-1][a:b]==txt and len(txt)<=4500,'SOURCE_REFERENCE')
            seen.add(key)
            candidates=[o for o in ELIGIBLE.get(i.get('kind'),()) if o in selected]
            if not unrestricted and not candidates: continue
            available.update(candidates)
            page_contexts[str(page)]=doc.pages[page-1]
            item = {'item_id':key,'page':page,'chapitre_id':str(doc.chapitre_id),'texte_source':txt,'notion':i['title']}
            if not unrestricted: item['orientations'] = candidates
            items.append(item)
        entry = {'doc_id':did,'module_id':str(module_id),'fingerprint':doc.empreinte,'items':items,'page_contexts':page_contexts}
        if not unrestricted: entry['allowed_orientations'] = allowed
        kb['documents'].append(entry)
    require(bool(kb['documents']) and any(d['items'] for d in kb['documents']) and set(selected)<=available,'SOURCES_INSUFFICIENT')
    return kb, selected

def digest(kb):
    return hashlib.sha256(json.dumps(kb,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def convert(result,kb,selected,language,previous=(), *, direct=False):
    require(isinstance(result,dict) and result.get('complete') is True and result.get('status')=='success' and result.get('simulation') is False and result.get('option_count')==3,'QUESTION_COUNT')
    rows=result.get('questions'); require(isinstance(rows,list) and len(rows)==10,'QUESTION_COUNT')
    out,counts = convert_rows(rows,kb,selected,language,previous,direct=direct)
    if selected:
        require(set(counts)==set(selected) and max(counts.values())-min(counts.values())<=1,'ORIENTATION_MISMATCH')
    return out

def convert_rows(rows,kb,selected,language,previous=(), *, direct=False):
    # Internal only. A partial list is NEVER a public quiz.
    require(isinstance(rows,list) and 1<=len(rows)<=10,'QUESTION_COUNT')
    sources={(d['doc_id'],i['item_id']):i for d in kb['documents'] for i in d['items']}
    history={canonical(s) for s in previous}; seen=set(); reused=0; counts=Counter(); out=[]
    for q in rows:
        require(isinstance(q,dict) and q.get('verification')==('direct_single_model_local_checks' if direct else 'v42_independent_resolution_and_audit'),'REVIEW_COUNT')
        o=q.get('orientation')
        require(q.get('langue')==language,'LANGUAGE_MISMATCH')
        if selected: require(o in selected,'ORIENTATION_MISMATCH')
        refs=q.get('references'); require(isinstance(refs,list) and len(refs)==1 and isinstance(refs[0],dict),'SOURCE_REFERENCE')
        r=refs[0]; did=r.get('document_id'); itemid=r.get('item_id'); i=sources.get((did,itemid))
        require(i is not None and q.get('source_key')==did+'::'+itemid and (not selected or o in i['orientations']) and r.get('page')==i['page'] and r.get('chapitre_id')==i['chapitre_id'] and r.get('extrait')==i['texte_source'],'SOURCE_REFERENCE')
        stem,ctx,exp=q.get('question'),q.get('contexte'),q.get('explication')
        require(isinstance(stem,str) and stem.strip() and isinstance(ctx,str) and isinstance(exp,str) and exp.strip(),'REVIEW_EXPLANATIONS')
        stem=(ctx.strip()+'\n\n' if ctx.strip() else '')+stem.strip()
        require(len(stem)<=6000 and len(exp)<=4000,'REVIEW_EXPLANATIONS')
        key=canonical(stem)
        require(key not in seen,'DUPLICATE_STEM'); seen.add(key)
        reused+=int(key in history)
        require(reused<=(2 if direct else 0),'DUPLICATE_STEM')
        choices=q.get('propositions'); idx=q.get('index_bonne_reponse')
        require(isinstance(choices,list) and len(choices)==3 and all(isinstance(x,str) and x.strip() for x in choices) and len({canonical(x) for x in choices})==3,'DUPLICATE_CHOICES')
        require(type(idx) is int and 0<=idx<3 and isinstance(q.get('bonne_reponse'),str) and canonical(choices[idx])==canonical(q['bonne_reponse']),'ANSWER_CARDINALITY')
        explanations=['-']*3; explanations[idx]=exp
        # Legacy storage field only, never sent to the engine or chosen by students.
        row = {'stem':stem,'choices':choices,'correct':['ABC'[idx]],'explanations':explanations,'difficulty':'medium','source':{'document':did,'page':i['page'],'excerpt':i['texte_source']}}
        if selected:
            row['orientation'] = REVERSE[o]
            counts[o] += 1
        out.append(row)
    return out,counts
