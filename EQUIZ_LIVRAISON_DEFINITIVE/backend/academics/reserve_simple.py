"""Pure R4 reserve policy. Never delete questions; prefer novelty without strict exclusion."""
import random
import copy
from collections import Counter
from .catalog import QUESTION_TYPES, module_orientations

POLICY='fast-r4-auto-v1'
GROUPS=tuple(f'{d}:{f}:{o}' for d in ('easy','medium','hard') for f in ('single',) for o in QUESTION_TYPES)
BASELINE=30
URGENT_KEY='_urgent_v1'
RETRY_KEY='_retry_v1'
URGENT_TTL=360


def active_urgent(targets, now):
    value=targets.get(URGENT_KEY,{})
    if not isinstance(value,dict):return {}
    return {k:v for k,v in value.items() if k in GROUPS and isinstance(v,dict)
            and isinstance(v.get('until'),(int,float)) and v['until']>now
            and type(v.get('minimum')) is int and v['minimum']>0}


def group_retries(targets):
    raw=targets.get(RETRY_KEY,{})
    if not isinstance(raw,dict):return {}
    return {k:v for k,v in raw.items() if k in GROUPS and isinstance(v,dict)
            and isinstance(v.get('until'),(int,float)) and type(v.get('failures')) is int}


def choose_pending(targets, counts, urgent, seed, blocked=()):
    # Demand thresholds are independent of the background target (30).
    pending=[k for k in targets if counts.get(k,0)<targets[k] and k not in blocked]
    priority=[k for k in pending if k in urgent and counts.get(k,0)<urgent[k]['minimum']]
    choices=priority or pending
    if not choices:return None
    def rank(k):return (counts.get(k,0),)
    best=min(map(rank,choices))
    return random.Random(seed).choice([k for k in choices if rank(k)==best])



def module_groups(module):
    allowed=module_orientations(module)
    return tuple(k for k in GROUPS if k.rsplit(':',1)[-1] in allowed)


def groups(config, allowed):
    if config.get('response_format') != 'single':
        raise ValueError('single answer required')
    orientations=config.get('orientations') or list(allowed)[:1]
    if not orientations or not set(orientations)<=set(allowed) or len(orientations)>config['count']:
        raise ValueError('invalid orientations')
    return [f"{config['difficulty']}:{config['response_format']}:{o}" for o in orientations]


def allocations(keys,count):
    q,r=divmod(count,len(keys))
    return {k:q+(i<r) for i,k in enumerate(keys)}


def select_grouped(records, keys, previous, count, seed):
    rng=random.Random(seed); keys=list(keys);rng.shuffle(keys)
    out=[]; used=set()
    for key,n in allocations(keys,count).items():
        candidates=[q for q in records[key] if canonical(q['stem']) not in used]
        chosen=select(candidates,previous,n,rng.getrandbits(32))
        if len(chosen)!=n:return []
        out.extend(chosen);used.update(canonical(q['stem']) for q in chosen)
    rng.shuffle(out)
    return out
def canonical(s):return ' '.join(s.casefold().split())


def select(records, previous, count, seed):
    # Repeated storage is allowed; select distinct stems within each attempt.
    rng=random.Random(seed)
    records=list(records);rng.shuffle(records)
    prior=Counter(canonical(q['question'] if isinstance(q,dict) else q) for q in previous)
    records.sort(key=lambda q:prior[canonical(q['stem'])])
    out=[];seen=set()
    for q in records:
        key=canonical(q['stem'])
        if key in seen:continue
        seen.add(key);out.append(copy.deepcopy(q))
        if len(out)==count:break
    if len(out)<count:return []
    for q in out:
        order=list(range(4));rng.shuffle(order)
        q['correct']=['ABCD'[j] for j,i in enumerate(order) if 'ABCD'[i] in q['correct']]
        for field in ('choices','explanations'):q[field]=[q[field][i] for i in order]
    rng.shuffle(out)
    return out


def unseen(records, previous):
    used={canonical(q['question'] if isinstance(q,dict) else q) for q in previous}
    return len({canonical(q['stem']) for q in records}-used)


def signatures(rows):return frozenset(canonical(q['stem']) for q in rows)
