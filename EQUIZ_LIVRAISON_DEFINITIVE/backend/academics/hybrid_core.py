"""Pure reserve selection and revalidation. No database or API access."""
import hashlib
import json
import random
from collections import Counter
from .v42_contract import canonical, convert, convert_rows, ContractError, require

POLICY='hybrid-v3.0'

def hash_json(x):
    return hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def record(q,kb,selected,lang):
    row=convert_rows([q],kb,selected,lang)[0][0]
    v=q.get('validation',{})
    a,j=v.get('author'),v.get('judge')
    require(v.get('policy')==POLICY and isinstance(a,list) and isinstance(j,list) and bool(a) and bool(j)
            and all(isinstance(x,str) and x for x in a+j) and not set(a)&set(j),'REVIEW_COUNT')
    ref=q['references'][0]
    doc=next(d for d in kb['documents'] if d['doc_id']==ref['document_id'])
    item=next(i for i in doc['items'] if i['item_id']==ref['item_id'])
    # Ignore selection-dependent orientation lists: reuse across mixed and single requests.
    source_hash=hash_json([doc['fingerprint'],item['item_id'],item['page'],item['chapitre_id'],
                           item['texte_source'],item['notion'],doc['page_contexts'][str(item['page'])]])
    ident=hash_json([kb['module_id'],doc['doc_id'],source_hash,lang,q['orientation'],canonical(row['stem'])])
    return dict(id=ident,document_id=doc['doc_id'],fingerprint=doc['fingerprint'],source_hash=source_hash,
                item_id=item['item_id'],module_id=kb['module_id'],orientation=q['orientation'],language=lang,question=q)

def compose(records,kb,selected,lang,previous=(),seed=0,quota=None,*,reuse=False):
    recent={}
    for index,stem in enumerate(previous):recent.setdefault(canonical(stem),index)
    seen=set() if reuse else set(recent)
    good=[];ids=set()
    for r in records:
        try:
            check=record(r['question'],kb,selected,lang)
            if check!=r or r['id'] in ids:continue
            stem=convert_rows([r['question']],kb,selected,lang)[0][0]['stem']
            if canonical(stem) in seen:continue
            good.append((r,canonical(stem)));ids.add(r['id'])
        except (ValueError,KeyError,TypeError,StopIteration,AttributeError):continue
    rng=random.Random(seed);good.sort(key=lambda x:x[0]['id']);rng.shuffle(good)
    if quota is None:
        n,extra=divmod(10,len(selected))
        availability=Counter(r['orientation'] for r,_ in good)
        order=list(selected);rng.shuffle(order);order.sort(key=lambda o:availability[o]>n,reverse=True)
        quota={o:n+int(i<extra) for i,o in enumerate(order)}
    require(set(quota)==set(selected) and sum(quota.values())==10 and min(quota.values())>=1
            and max(quota.values())-min(quota.values())<=1,'ORIENTATION_MISMATCH')
    counts=Counter(); sources=Counter(); chosen=[]
    while len(chosen)<10:
        candidates=[(r,s) for r,s in good if s not in seen and counts[r['orientation']]<quota[r['orientation']]]
        if not candidates:break
        r,s=min(candidates,key=lambda x:(x[1] in recent, -recent.get(x[1],0),counts[x[0]['orientation']],sources[(x[0]['document_id'],x[0]['item_id'])]))
        chosen.append(r);seen.add(s);counts[r['orientation']]+=1;sources[(r['document_id'],r['item_id'])]+=1
    return chosen,{o:quota[o]-counts[o] for o in selected},quota

def finalize(rows,kb,selected,lang,previous):
    result=dict(complete=True,status='success',simulation=False,option_count=3,
                questions=[r['question'] for r in rows])
    converted=convert(result,kb,selected,lang,previous)
    for q,r in zip(converted,rows):
        q['source'].update(item_id=r['item_id'],reserve_id=r['id'])
    return converted


def shuffle_answers(rows,seed):
    """Shuffle options and their key/explanations together; never mutate the reserve."""
    rng=random.Random(seed)
    out=[]
    for row in rows:
        perm=list(range(3));rng.shuffle(perm)
        out.append({**row,'choices':[row['choices'][i] for i in perm],
                    'explanations':[row['explanations'][i] for i in perm],
                    'correct':['ABC'[perm.index('ABC'.index(row['correct'][0]))]]})
    rng.shuffle(out)
    return out


def open_sources(kb,selected,counts,limit=60):
    """Filter full document/orientation partitions without changing source contents."""
    docs=[];available=set()
    for d in kb['documents']:
        items=[]
        for i in d['items']:
            orientations=[o for o in i['orientations'] if o in selected and counts.get((d['doc_id'],o),0)<limit]
            if orientations:items.append({**i,'orientations':orientations});available.update(orientations)
        if items:docs.append({**d,'items':items})
    return {**kb,'documents':docs},[o for o in selected if o in available]
