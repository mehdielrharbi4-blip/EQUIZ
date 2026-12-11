"""Source context and a few high-confidence presentation checks, no AI calls."""
import re
import unicodedata
from collections import defaultdict


def attach_pages(kb, export):
    """Offline only: the validated snapshot and original export must match exactly."""
    docs=[d for d in kb['documents'] if d['doc_id']==str(export['document_id'])]
    if len(docs)!=1 or docs[0].get('fingerprint')!=export['fingerprint']:
        raise ValueError('document identity mismatch')
    d=docs[0]; pages=export['extracted_pages']; items={i['id']:i for i in export['groq_analysis']['items']}
    contexts={}
    for i in d['items']:
        raw=items[i['item_id']]; p=i['page']; text=pages[p-1]
        if raw['page']!=p or text[raw['start']:raw['end']]!=i['texte_source']:
            raise ValueError('page/extract mismatch')
        contexts[str(p)]=text
    d['page_contexts']=contexts
    return kb


def enrich_pools(kb,pools):
    docs={str(d['doc_id']):d for d in kb['documents']}
    neighbors=defaultdict(list)
    for d in docs.values():
        for i in d['items']:
            neighbors[(str(d['doc_id']),i['page'])].append(i['texte_source'])
    for orientation, pool in pools.items():
        by_document=defaultdict(list)
        for item in pool:
            by_document[str(item['doc_id'])].append(item)
        for i in pool:
            d=docs[str(i['doc_id'])]; source=i['texte_source']; p=i['page']
            i.setdefault('neighbor_titles', {})[orientation]=neighbor_titles(i, by_document[str(i['doc_id'])])
            if 'module_title' not in i and isinstance(d.get('module_title'),str):
                i['module_title']=d['module_title']
            if 'module_title' not in i and isinstance(kb.get('module_title'),str):
                i['module_title']=kb['module_title']
            page=d.get('page_contexts',{}).get(str(p),'')
            if isinstance(page,str) and source in page:
                # Whole page where reasonable; bounded window for exceptionally long pages.
                a=page.index(source); span=max(6000,len(source)); start=max(0,min(a-1000,len(page)-span)); end=min(len(page),max(start+span,a+len(source)))
                i['course_context']=page[start:end];i['context_mode']='full_page' if len(page)<=span else 'page_window'
            else:
                # Same authorized document/page only. Separate excerpts; never reconstruct a sentence.
                chunks=[source]; length=len(source)
                for x in neighbors[(str(i['doc_id']),p)]:
                    if x not in chunks and x not in source and length+len(x)+16<=6000:
                        chunks.append(x);length+=len(x)+16
                i['course_context']='\n\n[separate excerpt]\n\n'.join(chunks) if len(chunks)>1 else source
                i['context_mode']='same_page_excerpts' if len(chunks)>1 else 'excerpt_only'

# Only obvious script leakage and unambiguous English/French interrogative boilerplate.
CJK=re.compile(r'[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]')
AR=re.compile(r'[\u0600-\u06ff]')
EN_START=re.compile(r'^\s*(which of (the|these)|what (is|are|does|do|condition)|according to (the|this)|how (does|do|many|is|can))\b',re.I)
FR_START=re.compile(r'^\s*(quel(?:le|les|s)?\s+(?:est|sont|condition|propriété)|selon (?:le|la|ce)|comment\s+(?:peut|est))\b',re.I)

def language_problem(text,lang,question=False):
    if CJK.search(text):return True
    if question and lang=='fr' and EN_START.search(text):return True
    if question and lang=='en' and FR_START.search(text):return True
    if question and lang=='ar' and len(re.findall(r'\b[A-Za-z]{3,}\b',text))>=4 and not AR.search(text):return True
    if lang in ('fr','en') and len(AR.findall(text))>=12 and len(AR.findall(text))>len(re.findall(r'[A-Za-zÀ-ÿ]',text)):return True
    return False

# Detect corruption after JSON decoding. Do not reconstruct lost mathematical symbols.
CONTROL = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ufffd]')
BROKEN_ESCAPE = re.compile(r'\t(?:imes|ext|heta|au|frac|an)\b|\n(?:abla|eq|otin)\b')

def notation_problem(text):
    return bool(CONTROL.search(text))

def source_priority(item):
    """Soft preference for legible, self-contained passages; not an eligibility filter."""
    title=item.get('notion','').casefold(); text=item['texte_source'].strip()
    meta=any(x in title for x in ('table des matières','table of contents','course title','copyright','quote on'))
    weak=len(text)<55 or notation_problem(text)
    # Complete sentence is a useful signal, not proof of correctness; formulas may end differently.
    cut=bool(text and text[-1] not in '.!?;:)]}»')
    return (meta,weak,cut)


_STOP_WORDS = frozenset("les des une dans pour avec sans sur par aux est sont du de la le un et en au ou que qui the and for with from of to in is are definition theorem proposition exemple example théorème".split())

def _title_words(title):
    folded=unicodedata.normalize('NFKD', title.casefold())
    folded=''.join(c for c in folded if not unicodedata.combining(c))
    return {w for w in re.findall(r'[^\W\d_]+', folded) if len(w)>=3 and w not in _STOP_WORDS}

def neighbor_titles(item, candidates):
    """Up to three exact course titles, same document/chapter and eligible orientation.
    Titles are distractor inspiration, never evidence for a correct answer.
    """
    title=item.get('notion',''); words=_title_words(title); ranked=[]
    if not isinstance(item.get('page'),int):return []
    for other in candidates:
        if other['key']==item['key'] or other['doc_id']!=item['doc_id'] or other.get('chapitre_id')!=item.get('chapitre_id'):continue
        t=other.get('notion','')
        if not isinstance(t,str) or not t.strip() or len(t)>160 or t.casefold().strip()==title.casefold().strip() or notation_problem(t):continue
        if not isinstance(other.get('page'),int):continue
        distance=abs(item['page']-other['page']); overlap=len(words & _title_words(t))
        if distance>3:continue
        ranked.append((-overlap,distance,other['key'],t.strip()))
    result=[];seen={title.casefold().strip()}
    for _,_,_,t in sorted(ranked):
        if t.casefold() in seen:continue
        seen.add(t.casefold());result.append(t)
        if len(result)==3:break
    return result

# Guidance, not mandatory categories or new acceptance criteria.
DISTRACTOR_FAMILIES = {
    'concepts': ('confuse related concepts or objects', 'attribute a different property to the same object', 'confuse a definition with an insufficient condition'),
    'calcul': ('use a wrong operation or formula', 'omit a factor or use a wrong sign/unit, only if the result changes', 'misuse a given quantity'),
    'analyse': ('reverse a causal or logical relation', 'draw a conclusion not justified by the givens', 'confuse fixed and varying quantities'),
    'application': ('apply a related but unsuitable rule', 'misread a condition or relevant quantity', 'predict a wrong outcome'),
    'algo': ('trace a wrong branch or loop iteration', 'misread an index, update or return value', 'confuse related algorithmic properties'),
    'grammaire': ('wrong agreement or conjugation', 'wrong tense for the context', 'wrong construction or word order'),
    'vocabulaire': ('confuse a related word or false friend', 'choose a wrong contextual meaning', 'use a wrong translation, not a valid synonym'),
    'comprehension': ('misread a detail or role', 'reverse a relation in the passage', 'draw an inference contradicted by the passage'),
}

def distractor_guidance(item, orientation):
    # Domain labels are optional. An opaque module ID is not a subject name.
    label = next((item[k].strip() for k in ('matiere','subject','discipline','module_title')
                  if isinstance(item.get(k), str) and item[k].strip()), None)
    return dict(domain=label or 'Use the domain and notion in the selected course passage.',
                families=DISTRACTOR_FAMILIES[orientation],
                nearby_notions=item.get('neighbor_titles',{}).get(orientation,[]))

AUTHOR_RULES=(
 "Build a useful revision QCM. Establish the correct answer from the selected excerpt (not merely the page or title); preserve necessary hypotheses. Use the private page to clarify it. If a formula appears corrupt or contradicts established science, choose a different supported fact or return NA; never guess missing symbols. "
 "Ask a precise question. For the SAME question, produce two independently wrong answers from distinct student misconceptions. Use nearby titles only when useful; they are not evidence for the correct answer. Error families are suggestions, not requirements. Prefer another concept, object, method or incorrect result to a small change of symbols. "
 "Check equivalence, implication and inclusion: x² >= -1 is also true for every real x. Do not offer a weaker true assertion as a wrong answer. For a necessary-and-sufficient question an insufficient condition can be wrong. If in doubt, choose a clearly different misconception. "
 "Keep necessary givens, never reveal the answer, omit unnecessary context, use readable math and requested language. No explanation. "
)
AUDIT_RULES=(
 "Solve the visible question independently. The correct answer must be scientifically true, including its hypotheses; do not trust corrupt extraction or invent missing assumptions. The selected excerpt must support the answer; private page clarifies it. "
 "Evaluate each of the three choices AS AN ANSWER to the exact question, before deciding. Check equivalence, implication and inclusion; if useful, find a simple counterexample. Relation hints, when supplied, are optional logical facts, not answer keys. For a universal assertion x² >= 0 and x² >= -1 are both true: count BOTH. A merely necessary condition is not a necessary-and-sufficient characterization. "
 "In analyse_options give a compact private check in the form A=V; B=F; C=F (V correct, F incorrect, U uncertain), optionally a few words for a tricky case. Return reponses_correctes containing ALL correct letters. If missing essential assumptions or an uncertain source prevent resolution or no sound question exists, return []. Do not reject minor style or harmless notation. "
 "Then, if exactly one answer is correct, explain ONLY that correct answer in useful, accurate language, with essential conditions. Do not discuss the distractors in the student explanation. Otherwise state the substantive defect briefly. Return JSON in the requested language."
)
