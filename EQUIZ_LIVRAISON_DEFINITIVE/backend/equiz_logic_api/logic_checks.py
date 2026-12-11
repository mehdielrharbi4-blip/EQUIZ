"""Conservative local hints; not a theorem prover or a new rejection score."""
import re
import unicodedata
from fractions import Fraction


def text_key(s):
    # Preserve case, superscripts, accents and mathematical meaning.
    return ' '.join(unicodedata.normalize('NFC',s).split())


def unchanged_repair(before, after, reason):
    if not before or not after:return False
    if any(text_key(before.get(k,''))!=text_key(after.get(k,'')) for k in ('question','contexte')):return False
    keys=('bonne_reponse','d1','d2')
    if sorted(text_key(before[k]) for k in keys)!=sorted(text_key(after[k]) for k in keys):return False
    # A different official answer is a real correction ONLY for a disagreement.
    if 'disagreement' in reason:
        return text_key(before['bonne_reponse'])==text_key(after['bonne_reponse'])
    # An explanation or JSON transport fault can be resolved by a second audit of the same QCM.
    return any(t in reason for t in ('multiple correct','multiple equivalent','equivalent options','duplicate or empty options','audit: no valid unique','audit: inconsistent','missing reading passage','options are labels','corrupted notation','wrong language','question length'))


def explicit_verdict(text):
    """Read explicit A=V/F/U labels only, never guess natural-language verdicts."""
    found=re.findall(r'(?<!\w)([ABC])\s*=\s*([VFU])\b',text or '',re.I)
    if len(found)!=3 or len({a.upper() for a,_ in found})!=3:return None
    return {a.upper():v.upper() for a,v in found}


# Numeric comparisons only: x, x², x^2, etc. against rational constants.
# Treat the common expression as an abstract real scalar. No domain inferred.
_REL=re.compile(r'\s*([A-Za-zα-ωΑ-Ω](?:\^[234]|[²³⁴])?)\s*(<=|>=|!=|=|<|>|≤|≥|≠)\s*(-?\d+(?:[.,]\d+)?)\s*')
_OP={'≤':'<=','≥':'>=','≠':'!='}


def _relation(s):
    s=s.strip().strip('$').strip()
    m=_REL.fullmatch(s)
    if not m:return None
    x,op,n=m.groups(); x=x.translate(str.maketrans({'²':'2','³':'3','⁴':'4'})).replace('^','')
    return x,_OP.get(op,op),Fraction(n.replace(',','.'))


def relation_hints(choices):
    """Blind, symmetric hints about implications between simple scalar choices.
    They do not decide correctness: necessary/sufficient wording matters.
    """
    ops={'=':lambda x,y:x==y,'!=':lambda x,y:x!=y,'<':lambda x,y:x<y,'>':lambda x,y:x>y,'<=':lambda x,y:x<=y,'>=':lambda x,y:x>=y}
    out=[]
    for i,a in enumerate(choices):
        p=_relation(a)
        for j in range(i+1,len(choices)):
            q=_relation(choices[j])
            if not p or not q or p[0]!=q[0]:continue
            _,op,b=p;_,oq,c=q
            # These points exhaust the intervals induced by the two thresholds,
            # not statistical sampling. Truth is constant within each interval.
            lo,hi=sorted((b,c)); points={lo-1,lo,hi,hi+1,(lo+hi)/2}
            A={x for x in points if ops[op](x,b)};B={x for x in points if ops[oq](x,c)}
            l,r='ABC'[i],'ABC'[j]
            if A==B:out.append(f'{l} iff {r} for the common scalar')
            elif A<B:out.append(f'{l} implies {r} for the common scalar')
            elif B<A:out.append(f'{r} implies {l} for the common scalar')
    return out
