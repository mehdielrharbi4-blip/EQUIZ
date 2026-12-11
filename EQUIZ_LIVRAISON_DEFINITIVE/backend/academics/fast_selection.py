"""Private reserve policy. No network, user controls, difficulty or orientations."""
import copy
import random
from collections import Counter
from .v42_contract import canonical, convert_rows

POLICY = 'fast-fr-evidence-v1'

def eligible_candidates(records, kb, previous=()):
    recent = {canonical(x['question'] if isinstance(x,dict) else x) for x in previous}
    candidates=[]
    fingerprints={d['doc_id']:d['fingerprint'] for d in kb['documents']}
    for record in records:
        try:
            raw=record['question']
            if record.get('policy') != POLICY or record.get('reviewed') is not True:
                continue
            if record.get('fingerprint') != fingerprints.get(record.get('document')):
                continue
            row=convert_rows([raw],kb,[],'fr',direct=True)[0][0]
            stem=canonical(row['stem'])
            if stem not in recent:
                candidates.append((record,row,stem))
        except (ValueError,KeyError,TypeError,StopIteration):
            continue
    return candidates

def unseen_count(records, kb, previous=()):
    return len({entry[2] for entry in eligible_candidates(records, kb, previous)})

def select(records, kb, previous=(), seed=0, count=10):
    candidates = eligible_candidates(records, kb, previous)
    random.Random(seed).shuffle(candidates)
    documents=Counter(); notions=Counter(); seen=set(); chosen=[]
    while len(chosen)<count:
        available=[x for x in candidates if x[2] not in seen]
        if not available:break
        record,row,stem=min(available,key=lambda x:(documents[x[0]['document']],notions[x[0]['item']],x[0].get('uses',0)))
        chosen.append(copy.deepcopy(row)); seen.add(stem)
        documents[record['document']]+=1;notions[record['item']]+=1
    if len(chosen)!=count:return []
    rng=random.Random(seed)
    for row in chosen:
        order=list(range(3));rng.shuffle(order)
        correct='ABC'.index(row['correct'][0])
        row['choices']=[row['choices'][i] for i in order]
        row['explanations']=[row['explanations'][i] for i in order]
        row['correct']=['ABC'[order.index(correct)]]
    rng.shuffle(chosen)
    return chosen
