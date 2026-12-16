"""Read-only statistics from submitted attempts; no model calls or writes."""
from collections import defaultdict
from fractions import Fraction
from .quiz_rules import score_question
from .catalog import ORIENTATION_ROWS

ORIENTATION_TITLES={row[0]:row[2] for row in ORIENTATION_ROWS}


def summarize(rows, chapter=None):
    scores, history, modules, chapters, orientations = [], [], {}, {}, {}
    correct = total = 0
    for a in rows:
        qs = a.questions
        if not qs or len(qs) != len(a.answers) or a.correct_count is None:
            continue
        selected = []
        for q, answer in zip(qs,a.answers):
            source = q.get('source',{})
            cid = source.get('chapter')
            if chapter and cid != chapter:
                continue
            success = score_question(q['correct'],answer,a.configuration['response_format'],option_count=len(q['choices']))
            selected.append(success)
            oid=q.get('orientation')
            if not isinstance(oid,str) or oid not in ORIENTATION_TITLES:oid='unclassified'
            o=orientations.setdefault(oid,{'id':oid,'title':ORIENTATION_TITLES.get(oid,'Anciennes questions non classées'),'correct':0,'total':0})
            o['correct']+=success;o['total']+=1
            if cid:
                c = chapters.setdefault(cid, {'id':cid,'title':source.get('chapter_title') or cid,'correct':0,'total':0})
                c['correct'] += success
                c['total'] += 1
        if not selected:
            continue
        n, b = len(selected), sum(selected)
        grade = Fraction(20*b,n)
        scores.append(grade)
        correct += b; total += n
        mid = str(a.module_id)
        m = modules.setdefault(mid, {'id':mid,'title':a.configuration.get('module_title',mid),'correct':0,'total':0,'quizzes':0,'_scores':[]})
        m['correct'] += b; m['total'] += n; m['quizzes'] += 1; m['_scores'].append(grade)
        history.append({'id':str(a.pk),'module':m['title'],'date':a.ended_at.isoformat(),'score':round(float(grade),2),'correct':b,'total':n})
    mean = sum(scores)/len(scores) if scores else None
    for m in modules.values():
        s=m.pop('_scores'); m['average']=round(float(sum(s)/len(s)),2)
    for c in chapters.values():
        c['rate']=round(100*c['correct']/c['total'],2)
    for o in orientations.values():
        o['rate']=round(100*o['correct']/o['total'],2)
    return {'orientations':sorted(orientations.values(),key=lambda o:o['id']), 'quizzes':len(scores),'average':round(float(mean),2) if mean is not None else None,
            'best':round(float(max(scores)),2) if scores else None,'last':history[-1]['score'] if scores else None,
            'correct':correct,'total':total,'rate':round(100*correct/total,2) if total else None,
            'history':history,'modules':list(modules.values()),'chapters':list(chapters.values())}, mean
