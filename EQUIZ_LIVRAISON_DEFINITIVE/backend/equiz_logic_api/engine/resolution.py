"""V4: methods, not knowledge or prewritten questions. Bounded execution; no eval/exec.
Numeric/Python evidence proves execution of a proposed formalization, not the formalization itself.
"""
import ast, json, math, operator, re, unicodedata
from scientific import formula_value, names, registry, check_unit, numeric_value, equal_num, normalize_math

METHODS={
'extraction':('explicit definition','necessary property','exception','rule identification','exact passage evidence','faithful paraphrase','identify term','identify relationship','identify scope'),
'deduction':('modus ponens','modus tollens','conditional reasoning','necessary versus sufficient','contrapositive','case distinction','proof by contradiction','logical conjunction','disjunction','quantifier','transitive relation','eliminate contradiction'),
'induction':('recognize pattern','bounded generalization','trend from data','distinguish observation from inference','identify counterexample','avoid extrapolation'),
'comparison':('common properties','distinguishing properties','ordering','classification','equivalence','invariant','relative change','absolute change','ratio','reference baseline'),
'causality':('cause and effect','mechanism','hold other variables fixed','direct/inverse dependence','sign of change','mediating variable','correlation versus causation','feedback','boundary case'),
'formalization':('identify unknown','extract givens','map variables','choose reference frame','signed direction','initial/final states','identify constraints','select applicable relation','identify assumptions','check sufficient information','model domain','define coordinate convention'),
'calculation':('substitute','rearrange relation','evaluate expression','convert units','sum','mean','difference','percentage','ratio','power law','trigonometry','solve equation','check magnitude','check rounding','dimensionless quantity','verify sign'),
'interpretation':('interpret quantity','units and scale','read table','read trend','interpret comparison','apply condition','select instrument','select procedure','interpret result','transfer rule to new situation','distinguish measurement from reference'),
'verification':('check source entailment','test counterexample','check necessary assumptions','check dimensions','verify limiting case','check domain','check sign','check uniqueness','check explanation consistency','check whether alternatives are equivalent'),
'execution':('trace assignments','evaluate expression','operator precedence','integer division','modulo','boolean truth','branch condition','index','list mutation','return value','loop invariant','termination','trace iteration','track accumulator','boundary index'),
'language':('agreement','tense and aspect','syntax and word order','grammatical function','contextual meaning','register','translation equivalence','polysemy','pronoun reference','lexical collocation','negation','morphology'),
'reading':('explicit fact','main idea','supporting detail','chronology','reference resolution','speaker perspective','implicit inference','cause in text','fact versus opinion','scope of claim','contextual interpretation')}
ROUTES={'concepts':('extraction','comparison','verification'), 'calcul':('formalization','calculation','verification'), 'analyse':('deduction','causality','comparison','formalization','calculation','verification'), 'application':('interpretation','formalization','calculation','causality','verification'), 'algo':('execution','deduction','verification'), 'grammaire':('language','extraction','verification'), 'vocabulaire':('language','comparison','extraction'), 'comprehension':('reading','deduction','extraction','verification')}
def guidance(o):return {k:METHODS[k] for k in ROUTES[o]}

def normal(s):return ' '.join(unicodedata.normalize('NFKC',str(s)).replace('’',"'").split()).casefold()
def evidence_in(source,evidence):return bool(evidence.strip()) and normal(evidence) in normal(source)

def parse_numeric_plan(raw):
    """Strict JSON or a simple line protocol. No evaluation of model text."""
    if not isinstance(raw,str) or len(raw)>3500:raise ValueError('numeric plan length')
    raw=raw.strip()
    fence=re.fullmatch(r'```(?:json|text)?\s*\n(.*?)\n```',raw,re.S|re.I)
    if fence:raw=fence[1].strip()
    try:spec=json.loads(raw)
    except json.JSONDecodeError:
        lines=[x.strip() for x in raw.splitlines() if x.strip()]
        if len(lines)<2 or not lines[0].startswith('expression:') or not lines[1].startswith('unit:'):raise ValueError('expected numeric plan: expression, unit, bindings')
        spec={'expression':lines[0].split(':',1)[1].strip(),'unit':lines[1].split(':',1)[1].strip(),'bindings':{}}
        for line in lines[2:]:
            m=re.fullmatch(r'([A-Za-z][A-Za-z0-9_]*)\s*=\s*([+-]?(?:\d+(?:[.,]\d+)?|[.,]\d+)(?:[eE][+-]?\d+)?)\s*\|\s*(.+)',line)
            if not m or m[1] in spec['bindings']:raise ValueError('malformed or duplicate binding')
            spec['bindings'][m[1]]=[float(m[2].replace(',','.')),m[3].strip()]
    if not isinstance(spec,dict) or set(spec)!={'expression','bindings','unit'}:raise ValueError('numeric plan must be an object with expression, bindings, unit')
    if not isinstance(spec['expression'],str) or not isinstance(spec['unit'],str) or not isinstance(spec['bindings'],dict):raise ValueError('invalid numeric plan field type')
    for k,v in spec['bindings'].items():
        if not isinstance(v,list) or len(v)!=2 or type(v[0]) not in (float,int) or not isinstance(v[1],str):raise ValueError('binding must be [number, unit]: '+str(k))
    return spec

def numeric_proof(spec,visible,source):
    if not isinstance(spec,dict) or set(spec)!={'expression','bindings','unit'}:raise ValueError('numeric plan keys')
    expr=spec['expression']; unit=check_unit(spec['unit']); bindings=spec['bindings']
    if not isinstance(expr,str) or not isinstance(bindings,dict) or len(bindings)>16 or set(bindings)!=names(expr):raise ValueError('numeric bindings mismatch')
    # All quantities must be explicitly present (sign may follow from a direction in the stem).
    data=normalize_math(visible+' '+source).replace(',','.')
    present={abs(float(x)) for x in re.findall(r'(?<![\w.])[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?',data)}
    u=registry();values={}
    for k,v in bindings.items():
        if not isinstance(v,list) or len(v)!=2 or type(v[0]) not in (int,float) or not math.isfinite(v[0]) or abs(v[0]) not in present:raise ValueError('unanchored numeric given '+k)
        values[k]=u.Quantity(v[0],check_unit(v[1]))
    # Only standard small mathematical literals may be embedded in expression; other givens use bindings.
    from scientific import parse
    if any(isinstance(n,ast.Constant) and type(n.value) in (int,float) and abs(n.value) not in {0,1,2,3,4,5,10,100} for n in ast.walk(parse(expr))):raise ValueError('literal data must be bound')
    out=formula_value(expr,values); out=float((out if hasattr(out,'to') else u.Quantity(out,'dimensionless')).to(unit).magnitude)
    if not math.isfinite(out):raise ValueError('nonfinite result')
    return {'kind':'numeric','value':out,'unit':unit,'formula':expr,'bindings':bindings,'origin':'model_formalization_python_execution','scope':'conditional_on_grounding'}

# Interpret only a small subset of Python, never execute supplied source as native code.
OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,ast.FloorDiv:operator.floordiv,ast.Mod:operator.mod,ast.Pow:operator.pow}
CMP={ast.Eq:operator.eq,ast.NotEq:operator.ne,ast.Lt:operator.lt,ast.LtE:operator.le,ast.Gt:operator.gt,ast.GtE:operator.ge}
def code_value(code):
    if not isinstance(code,str) or len(code)>600:raise ValueError('code length')
    fence=re.fullmatch(r'```(?:python)?\s*\n(.*?)\n```',code.strip(),re.S|re.I)
    if fence:code=fence[1]
    t=ast.parse(code,mode='exec'); env={}; budget=[160]; funcs={}; active=set()
    if len(list(ast.walk(t)))>120 or not t.body or not isinstance(t.body[-1],ast.Expr):raise ValueError('bounded code must end in expression')
    def bound(v):
        if type(v) in (bool,type(None)):return v
        if type(v) in (int,float) and abs(v)<=1e12 and math.isfinite(v):return v
        if type(v) in (list,tuple,str) and len(v)<=60:return v
        raise ValueError('unsupported value')
    def w(n):
        budget[0]-=1
        if budget[0]<0:raise ValueError('budget')
        if isinstance(n,ast.Constant):return bound(n.value)
        if isinstance(n,ast.Name) and n.id in env:return env[n.id]
        if isinstance(n,(ast.List,ast.Tuple)):return bound((list if isinstance(n,ast.List) else tuple)(w(x) for x in n.elts))
        if isinstance(n,ast.UnaryOp) and type(n.op) in (ast.UAdd,ast.USub,ast.Not):
            a=w(n.operand);return bound(+a if isinstance(n.op,ast.UAdd) else -a if isinstance(n.op,ast.USub) else not a)
        if isinstance(n,ast.BinOp) and type(n.op) in OPS:
            a,b=w(n.left),w(n.right)
            if type(a) not in (int,float) or type(b) not in (int,float):raise ValueError('numeric operator only')
            if isinstance(n.op,ast.Pow) and abs(b)>12:raise ValueError('power')
            return bound(OPS[type(n.op)](a,b))
        if isinstance(n,ast.BoolOp):
            for x in n.values:
                v=w(x)
                if (isinstance(n.op,ast.And) and not v) or (isinstance(n.op,ast.Or) and v):return v
            return v
        if isinstance(n,ast.Compare) and all(type(o) in CMP for o in n.ops):
            a=w(n.left)
            for o,b in zip(n.ops,n.comparators):
                b=w(b)
                if not CMP[type(o)](a,b):return False
                a=b
            return True
        if isinstance(n,ast.Subscript):
            a,i=w(n.value),w(n.slice)
            if type(a) in (list,tuple,str) and type(i)==int:return bound(a[i])
        if isinstance(n,ast.Call) and not n.keywords and isinstance(n.func,ast.Name) and n.func.id in ('len','abs') and len(n.args)==1:
            return bound((len if n.func.id=='len' else abs)(w(n.args[0])))
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in funcs and not n.keywords:
            name=n.func.id; params,body=funcs[name]
            if active or len(n.args)!=len(params):raise ValueError('nested or malformed function call')
            args=[w(x) for x in n.args]; saved=env.copy(); active.add(name)
            try:
                env.update(zip(params,args));return w(body)
            finally:env.clear();env.update(saved);active.remove(name)
        raise ValueError('unsupported code expression')
    for stmt in t.body[:-1]:
        if isinstance(stmt,ast.Assign) and len(stmt.targets)==1 and isinstance(stmt.targets[0],ast.Name) and not stmt.targets[0].id.startswith('_'):
            env[stmt.targets[0].id]=w(stmt.value)
        elif isinstance(stmt,ast.FunctionDef):
            a=stmt.args
            if (stmt.name.startswith('_') or stmt.name in ('len','abs','print') or stmt.decorator_list or a.posonlyargs or a.vararg or a.kwarg or a.kwonlyargs or a.defaults or stmt.returns or len(stmt.body)!=1 or not isinstance(stmt.body[0],ast.Return) or stmt.body[0].value is None or any(x.annotation or x.arg.startswith('_') for x in a.args)):
                raise ValueError('only simple pure return functions supported')
            funcs[stmt.name]=([x.arg for x in a.args],stmt.body[0].value)
        elif isinstance(stmt,ast.Expr) and isinstance(stmt.value,ast.Call):
            c=stmt.value
            if not isinstance(c.func,ast.Attribute) or c.func.attr!='append' or not isinstance(c.func.value,ast.Name) or type(env.get(c.func.value.id))!=list or len(c.args)!=1 or c.keywords:raise ValueError('unsupported mutation')
            v=env[c.func.value.id]; x=w(c.args[0]);
            if isinstance(x,(list,tuple)):raise ValueError('nested append unsupported')
            v.append(x);bound(v)
        else:raise ValueError('unsupported statement')
    final=t.body[-1].value
    if isinstance(final,ast.Call) and isinstance(final.func,ast.Name) and final.func.id=='print' and len(final.args)==1 and not final.keywords:
        result=w(final.args[0])
    else:result=w(final)
    # Bound the fully expanded value, including repeated references in nested lists.
    remaining=[256]
    def count(v,depth=0):
        remaining[0]-=1
        if remaining[0]<0 or depth>8:raise ValueError("expanded output too large")
        if isinstance(v,(list,tuple)):
            for x in v:count(x,depth+1)
    count(result)
    if len(repr(result))>450:raise ValueError("output too large")
    return result

def code_proof(code):return {'kind':'code','code':code,'value':repr(code_value(code)),'origin':'model_formalization_bounded_python','scope':'conditional_on_grounding'}
def display_numeric(p):return f'{p["value"]:.10g}'+(' '+p['unit'] if p['unit'] not in ('1','dimensionless') else '')
def matches(p,answer):
    try:
        if p['kind']=='numeric':
            if p['unit'] in ('1','dimensionless'):
                from scientific import number_text
                v,u=number_text(answer)
                if not u:return equal_num(v,p['value'])
            return equal_num(numeric_value(answer,p['unit']),p['value'])
        if p['kind']=='code':
            x=ast.literal_eval(answer.strip()); y=ast.literal_eval(p['value']);return type(x)==type(y) and x==y
    except Exception:return False
    return False

def proof_explanation(p,answer,lang):
    if p['kind']=='numeric':
        data=' ; '.join(f'{k} = {v[0]} {v[1]}' for k,v in p['bindings'].items())
        return {'fr':f'Avec {data}, le calcul {p["formula"]} donne {answer}.','en':f'With {data}, evaluating {p["formula"]} gives {answer}.','ar':f'باستخدام {data}، نحصل من {p["formula"]} على {answer}.'}[lang]
    return {'fr':f'En exécutant les instructions indiquées ({p["code"]}), on obtient {answer}.','en':f'Evaluating the stated instructions ({p["code"]}) gives {answer}.','ar':f'بتنفيذ التعليمات ({p["code"]}) نحصل على {answer}.'}[lang]

def explanation_conflict(text):
    """Only explicit, elementary false equalities, not vague style or approximations."""
    # e.g. 600 / 5 = 121; avoid partial matches in longer expressions and decimal commas.
    t=normalize_math(text).replace(',','.')
    pattern=r'(?<![\w.*/+\-])(-?\d+(?:\.\d+)?)\s*([+*/-])\s*(-?\d+(?:\.\d+)?)\s*=\s*(-?\d+(?:\.\d+)?)(?![\d*/+\-]|\.\d)'
    for m in re.finditer(pattern,t):
        prefix=t[:m.start()].rstrip(); suffix=t[m.end():].lstrip()
        if (prefix and prefix[-1] in '+-*/(') or (suffix and suffix[0] in '+-*/'):continue
        context=t[max(0,m.start()-50):m.end()+30].casefold()
        if re.search(r"\b(?:faux|incorrect|erron[ée]|wrong|false|not|n'est pas|ne vaut pas)\b",context):continue
        try:
            actual=formula_value(m[1]+m[2]+m[3],{}); claimed=float(m[4])
            # Accept ordinary rounding to the displayed precision, even with '='.
            precision=len(m[4].split('.')[-1]) if '.' in m[4] else 0
            if abs(actual-claimed)>0.5*10**(-precision)+1e-10:return 'false arithmetic equality: '+m[0]
        except (ValueError,ArithmeticError):continue
    if re.search(r'\b(?:défaut D[12]|distracteur D[12]|distractor D[12]|audit verdict)\b',text,re.I):return 'explanation refers to audit/distractors, not course reasoning'
    return None
