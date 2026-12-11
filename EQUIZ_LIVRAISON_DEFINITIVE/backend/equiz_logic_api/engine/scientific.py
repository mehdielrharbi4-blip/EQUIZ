"""Calcul borné et sûr, inspiré des AST de Claude. Pint pour les unités.
Jamais eval/exec/sympify sur des textes. Les comparaisons non prouvées restent inconnues.
"""
import ast, math, re, unicodedata, copy
from functools import lru_cache
from fractions import Fraction

class ScientificError(ValueError): pass
EQUIVALENT, DIFFERENT, UNKNOWN = 'EQUIVALENT','DIFFERENT','INCONNU'
FUNCS={'sin','cos','tan','sqrt','exp','log','ln','abs','asin','acos','atan'}
_SUP=dict(zip('⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺','0123456789-+'))
_DIGITS=str.maketrans('٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٫−','01234567890123456789.-')

def normalize_math(text):
    s=str(text).translate(_DIGITS)
    s=re.sub(r'[⁻⁺]?[⁰¹²³⁴⁵⁶⁷⁸⁹]+',lambda m:'**('+''.join(_SUP[x] for x in m[0])+')',s)
    s=unicodedata.normalize('NFKC',s)
    return s.replace('×','*').replace('·','*').replace('÷','/').replace('^','**').strip()

def comparison_text(text):
    """Unwrap simple, explicit math for existing safe numeric/polynomial parsers.
    Unknown LaTeX remains unknown. This never changes the displayed answer.
    """
    s = str(text).strip()
    for left, right in ((r"\(", r"\)"), (r"\[", r"\]"), ("$$", "$$"), ("$", "$")):
        if s.startswith(left) and s.endswith(right) and len(s) > len(left) + len(right):
            s = s[len(left):-len(right)].strip()
            break
    s = re.sub(r"\\(?:,|;|:|!)|\\(?:quad|qquad)\b", " ", s)
    s = re.sub(r"\\(?:mathrm|text)\{([A-Za-zµμΩ°/%0-9 .^+-]+)\}", r"\1", s)
    # Only standalone literal fractions, optionally followed by a simple unit.
    s = re.sub(r"^\\(?:frac|dfrac|tfrac)\{([+-]?\d+(?:[.,]\d+)?)\}\{([+-]?\d+(?:[.,]\d+)?)\}(?=\s*$|\s+[A-Za-zµμΩ°%])", r"\1/\2", s)
    s = re.sub(r"\^\{([+-]?\d+)\}", r"^\1", s)
    s = s.replace(r"\times", "*").replace(r"\cdot", "*").replace(r"\%", "%")
    return s

def exact_key(text):
    # Preserve accents, case, operators, code line boundaries. Never casefold physical units.
    return unicodedata.normalize('NFC',str(text)).strip()

def parse(expr):
    text=normalize_math(expr)
    if not text or len(text)>220:raise ScientificError('expression hors limite')
    try: tree=ast.parse(text,mode='eval')
    except (SyntaxError,ValueError,RecursionError) as e:raise ScientificError('expression invalide') from e
    if sum(1 for _ in ast.walk(tree))>70:raise ScientificError('expression trop complexe')
    return tree.body

def names(expr):
    root=parse(expr); funcs={id(n.func) for n in ast.walk(root) if isinstance(n,ast.Call)}
    return {n.id for n in ast.walk(root) if isinstance(n,ast.Name) and id(n) not in funcs and n.id not in ('pi',)}

def formula_value(expr,values):
    root=parse(expr) if isinstance(expr,str) else expr
    def bounded(value):
        x=getattr(value,'magnitude',value)
        try: n=float(x)
        except (TypeError,ValueError,OverflowError) as e:raise ScientificError('valeur non réelle') from e
        if not math.isfinite(n) or abs(n)>1e100:raise ScientificError('valeur hors limite')
        return value
    def dimensionless(x):
        if hasattr(x,'to'):return float(x.to('dimensionless').magnitude)
        return float(x)
    def walk(t,depth=0):
        if depth>15:raise ScientificError('expression trop profonde')
        w=lambda n:walk(n,depth+1)
        if isinstance(t,ast.Constant) and type(t.value) in (int,float) and abs(t.value)<=1e12:return bounded(t.value)
        if isinstance(t,ast.Name):
            if t.id in values:return bounded(values[t.id])
            if t.id=='pi':return math.pi
        if isinstance(t,ast.UnaryOp) and isinstance(t.op,(ast.UAdd,ast.USub)):return bounded(w(t.operand)*(1 if isinstance(t.op,ast.UAdd) else -1))
        if isinstance(t,ast.BinOp):
            a,b=w(t.left),w(t.right)
            if isinstance(t.op,ast.Add):return bounded(a+b)
            if isinstance(t.op,ast.Sub):return bounded(a-b)
            if isinstance(t.op,ast.Mult):return bounded(a*b)
            if isinstance(t.op,ast.Div):return bounded(a/b)
            if isinstance(t.op,ast.Pow):
                # Literal signed integer or fraction, no variable-dependent exponents.
                if any(isinstance(x,(ast.Name,ast.Call,ast.Pow)) for x in ast.walk(t.right)):raise ScientificError('exposant non autorisé')
                b=dimensionless(b)
                if abs(b)>12:raise ScientificError('exposant hors limite')
                return bounded(a**b)
        if isinstance(t,ast.Call) and isinstance(t.func,ast.Name) and t.func.id in FUNCS and len(t.args)==1 and not t.keywords:
            name=t.func.id; x=w(t.args[0])
            if name=='sqrt':return bounded(x**0.5)
            if name=='abs':return bounded(abs(x))
            if name in ('sin','cos','tan') and hasattr(x,'to'):x=float(x.to('radian').magnitude)
            else:x=dimensionless(x)
            return bounded(getattr(math,'log' if name=='ln' else name)(x))
        raise ScientificError('opération non autorisée')
    try:return walk(root)
    except ScientificError:raise
    except (ArithmeticError,TypeError,ValueError,OverflowError) as e:raise ScientificError(str(e)) from e

@lru_cache(maxsize=1)
def registry():
    import pint
    return pint.UnitRegistry()

# Numeric grammar, not a general parser for model code. Units retain case.
_NUM=r'[+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)'
_VALUE=re.compile(r'^\s*('+_NUM+r'(?:[eE][+-]?\d+|\s*\*\s*10\s*\*\*\s*\(?[+-]?\d+\)?|\s*/\s*'+_NUM+r')?)\s*(.*?)\s*$')

def number_text(text):
    s=normalize_math(comparison_text(text))
    s=re.sub(r'(?<=\d)[ \u202f\xa0](?=\d{3}(?:\D|$))','',s)
    m=_VALUE.fullmatch(s)
    if not m:raise ScientificError('nombre non reconnu')
    expr=m[1].replace(',','.').replace(' ','')
    if len(expr)>65:raise ScientificError('nombre trop long')
    if 'e' in expr.lower():
        exp=int(re.split('[eE]',expr)[1]);
        if abs(exp)>100:raise ScientificError('exposant hors limite')
    if '**' in expr:
        base,exp=expr.split('*10**'); power=int(exp.strip('()'))
        if abs(power)>100:raise ScientificError('exposant hors limite')
        val=float(base)*10.0**power
    elif '/' in expr:
        a,b=expr.split('/');val=float(Fraction(a)/Fraction(b))
    else:val=float(expr)
    if not math.isfinite(val):raise ScientificError('non fini')
    unit=m[2].strip()
    if unit.startswith('[') and unit.endswith(']'):unit=unit[1:-1].strip()
    # normalize Unicode Greek ohm/micro but preserve SI prefix case
    unit=unit.replace('Ω','ohm').replace('μ','u').replace('µ','u').replace('°C','degC')
    if unit:check_unit(unit)
    return val,unit

def check_unit(unit):
    unit=str(unit)
    if not unit or len(unit)>55 or not re.fullmatch(r'[\w /.*^%°()+-]+',unit):raise ScientificError('unité invalide')
    for digits in re.findall(r'\d+',unit):
        if int(digits)>12:raise ScientificError('exposant d’unité hors limite')
    if '__' in unit:raise ScientificError('unité invalide')
    return unit

def numeric_value(text,unit):
    v,u=number_text(text)
    if not u and unit not in ('','1','dimensionless'):raise ScientificError('unité requise')
    out=registry().Quantity(v,u or 'dimensionless').to(check_unit(unit) if unit else 'dimensionless').magnitude
    if not math.isfinite(float(out)):raise ScientificError('non fini')
    return float(out)

def equal_num(a,b):
    # Preserve distinctions at small scales; compare rounded displayed values with tight relative tolerance.
    return math.isclose(a,b,rel_tol=1e-8,abs_tol=0.0)

def equivalence(a,b):
    if exact_key(a)==exact_key(b):return EQUIVALENT
    try:
        av,au=number_text(a);bv,bu=number_text(b)
        if au in ('','%','percent') and bu in ('','%','percent'):
            av=av/100 if au else av;bv=bv/100 if bu else bv
            return EQUIVALENT if equal_num(av,bv) else DIFFERENT
        # Percent/dimensionless conversion is legitimate, missing dimensional unit is unknown.
        r=registry();qa=r.Quantity(av,au or 'dimensionless');qb=r.Quantity(bv,bu or 'dimensionless')
        if qa.dimensionality!=qb.dimensionality:return DIFFERENT if au and bu else UNKNOWN
        return EQUIVALENT if equal_num(float(qa.to(qb.units).magnitude),float(qb.magnitude)) else DIFFERENT
    except Exception:pass
    a,b=comparison_text(a),comparison_text(b)
    # Small, bounded symbolic algebra: polynomial/rational operations only, no samples as proof.
    # Equivalence of expressions with singular domains is deliberately unknown unless identical.
    if not all(re.fullmatch(r'[A-Za-z0-9_+*(). /-]+',normalize_math(t)) and re.search(r'[+*/-]',normalize_math(t)) for t in (a,b)):return UNKNOWN
    try:
        import sympy as sp
        def polynomial(t):
            root=parse(t); syms={}
            def walk(n):
                if isinstance(n,ast.Constant) and type(n.value) in (int,float) and abs(n.value)<=1e6:return sp.Rational(str(n.value))
                if isinstance(n,ast.Name) and re.fullmatch(r'[A-Za-z][A-Za-z_0-9]{0,9}',n.id):
                    syms.setdefault(n.id,sp.Symbol(n.id));return syms[n.id]
                if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.USub,ast.UAdd)):return (-1 if isinstance(n.op,ast.USub) else 1)*walk(n.operand)
                if isinstance(n,ast.BinOp):
                    x,y=walk(n.left),walk(n.right)
                    if isinstance(n.op,ast.Add):return x+y
                    if isinstance(n.op,ast.Sub):return x-y
                    if isinstance(n.op,ast.Mult):return x*y
                    if isinstance(n.op,ast.Div) and y.is_Rational and y!=0:return x/y
                    if isinstance(n.op,ast.Pow) and isinstance(n.right,ast.Constant) and type(n.right.value)==int and 0<=n.right.value<=4 and x.is_Symbol:return x**n.right.value
                raise ScientificError('hors polynômes bornés')
            def bound(n):
                if isinstance(n,ast.Name):return 1
                if isinstance(n,ast.Constant):return 0
                if isinstance(n,ast.UnaryOp):return bound(n.operand)
                if isinstance(n,ast.BinOp):
                    if isinstance(n.op,(ast.Add,ast.Sub)):return max(bound(n.left),bound(n.right))
                    if isinstance(n.op,ast.Mult):return bound(n.left)+bound(n.right)
                    if isinstance(n.op,ast.Div):return bound(n.left)
                    if isinstance(n.op,ast.Pow) and isinstance(n.right,ast.Constant) and type(n.right.value)==int and 0<=n.right.value<=4:return bound(n.left)*n.right.value
                raise ScientificError('hors polynômes bornés')
            if bound(root)>8:raise ScientificError('degré trop grand')
            x=walk(root)
            if len(syms)>4:raise ScientificError('trop de symboles')
            if syms and sp.Poly(x,*syms.values()).total_degree()>8:raise ScientificError('degré trop grand')
            return x
        x,y=polynomial(a),polynomial(b)
        return EQUIVALENT if sp.expand(x-y)==0 else DIFFERENT
    except Exception:return UNKNOWN


def numeric_candidates(rhs, values, target_unit, expected, rng, explicit=()):
    """Propose errors with actual computed results. No arbitrary values invented by an LLM.
    Prefer dimensionally valid mutations; dimensional mistakes are computed on SI magnitudes
    and explicitly treated as student errors (not physical equations)."""
    root=parse(rhs); variants=[]
    for expr,label in explicit:
        try:variants.append((parse(expr),label))
        except ScientificError:continue
    # Mutate one AST operation at a time. Error labels are hypotheses, not diagnoses.
    for idx,node in enumerate(ast.walk(root)):
        replacements=[]
        if isinstance(node,ast.BinOp):
            if isinstance(node.op,ast.Add):replacements.append((ast.BinOp(node.left,ast.Sub(),node.right),'addition remplacée par une soustraction'))
            if isinstance(node.op,ast.Sub):replacements.extend([(ast.BinOp(node.left,ast.Add(),node.right),'erreur de signe'),(ast.BinOp(node.right,ast.Sub(),node.left),'ordre de soustraction inversé')])
            if isinstance(node.op,ast.Mult):
                replacements.extend([(ast.BinOp(node.left,ast.Add(),node.right),'multiplication remplacée par une addition'),(ast.BinOp(node.left,ast.Div(),node.right),'division au lieu de multiplication')])
                for factor,keep in ((node.left,node.right),(node.right,node.left)):
                    if isinstance(factor,ast.Constant) and type(factor.value) in (int,float):replacements.append((keep,'oubli du facteur '+str(factor.value)))
            if isinstance(node.op,ast.Div):replacements.extend([(ast.BinOp(node.left,ast.Mult(),node.right),'multiplication au lieu de division'),(ast.BinOp(node.right,ast.Div(),node.left),'rapport inversé')]);
            if isinstance(node.op,ast.Div) and isinstance(node.right,ast.Constant):replacements.append((node.left,'oubli du diviseur'))
            if isinstance(node.op,ast.Pow):replacements.append((node.left,'oubli de la puissance'))
        if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id in ('sin','cos'):
            replacements.append((ast.Call(ast.Name('sin' if node.func.id=='cos' else 'cos',ast.Load()),node.args,[]),'confusion sinus / cosinus'))
        for replacement,label in replacements:
            tree=copy.deepcopy(root); target=list(ast.walk(tree))[idx]
            if idx==0:tree=copy.deepcopy(replacement)
            else:
                for parent in ast.walk(tree):
                    for field,child in ast.iter_fields(parent):
                        if child is target:setattr(parent,field,copy.deepcopy(replacement))
                        elif isinstance(child,list):
                            for k,v in enumerate(child):
                                if v is target:child[k]=copy.deepcopy(replacement)
            variants.append((tree,label))
    # Prefer structurally meaningful errors over arbitrary arithmetic changes.
    def priority(v):
        label=v[1]
        if 'oubli' in label:return 0
        if 'signe' in label or 'sinus' in label:return 1
        if 'rapport' in label or 'soustraction' in label:return 2
        return 3
    variants.sort(key=priority)
    # Two universal arithmetic mistakes as reserves, not asserted as observed misconceptions.
    variants.extend([(ast.BinOp(copy.deepcopy(root),ast.Mult(),ast.Constant(2)), 'facteur deux ajouté'),(ast.BinOp(copy.deepcopy(root),ast.Div(),ast.Constant(2)), 'division supplémentaire par deux')])
    r=registry(); unit=r.Unit(target_unit); base=(1*unit).to_base_units(); si={k:(float(v.to_base_units().magnitude) if hasattr(v,'to_base_units') else float(v)) for k,v in values.items()}
    result=[]
    for node,label in variants:
        try:
            try:
                y=formula_value(node,values); v=float((y if hasattr(y,'to') else r.Quantity(y,'dimensionless')).to(target_unit).magnitude); kind='erreur de formule'
            except Exception:
                y=float(formula_value(node,si));v=float(r.Quantity(y,base.units).to(target_unit).magnitude);kind='erreur de calcul ou de dimensions'
            if not math.isfinite(v) or equal_num(v,expected)  or abs(v)>max(abs(expected)*100,1) or any(equal_num(v,x[0]) for x in result):continue
            option=f'{v:.10g} {target_unit}'
            if equal_num(numeric_value(option,target_unit),expected):continue
            result.append((v,{'option':option,'error':label,'derivation':ast.unparse(node),'origin':kind}))
        except Exception:continue
    # Prefer explicit/real operation mutations over generic scale variants; diversify order within source.
    return [x[1] for x in result]

def same_equation_relation(a,b):
    """Conservative distractor guard for explicit algebraic equalities only.
    Equal residual polynomials up to a nonzero constant imply the same
    relation wherever both expressions are defined. Never approves a distractor.
    No textual extraction, eval, or unbounded symbolic parsing.
    """
    try:
        import sympy as sp
        syms={}
        def residual(text):
            text=normalize_math(text)
            if len(text)>140 or text.count('=')!=1:raise ScientificError('not one explicit equality')
            left,right=text.split('=')
            def walk(n,depth=0):
                if depth>9:raise ScientificError('depth')
                w=lambda x:walk(x,depth+1)
                if isinstance(n,ast.Name) and re.fullmatch(r'[A-Za-z][A-Za-z_0-9]{0,9}',n.id):
                    if n.id not in syms:syms[n.id]=sp.Symbol(n.id)
                    if len(syms)>5:raise ScientificError('too many symbols')
                    return syms[n.id],1
                if isinstance(n,ast.Constant) and type(n.value) in (int,float) and abs(n.value)<=1e6:
                    return sp.Rational(str(n.value)),0
                if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.UAdd,ast.USub)):
                    v,k=w(n.operand);return (-v if isinstance(n.op,ast.USub) else v),k
                if isinstance(n,ast.BinOp):
                    x,k=w(n.left);y,l=w(n.right)
                    if isinstance(n.op,(ast.Add,ast.Sub)):
                        if k+l>6:raise ScientificError('degree')
                        return (x+y if isinstance(n.op,ast.Add) else x-y),k+l
                    if isinstance(n.op,ast.Mult):
                        if k+l>6:raise ScientificError('degree')
                        return x*y,k+l
                    if isinstance(n.op,ast.Div) and y!=0 and (y.is_Rational or y.is_Symbol):
                        if k+l>6:raise ScientificError('degree')
                        return x/y,k+l
                    if isinstance(n.op,ast.Pow) and type(getattr(n.right,'value',None)) is int and 0<=n.right.value<=3 and x.is_Symbol:
                        return x**n.right.value,n.right.value
                raise ScientificError('unsupported expression')
            x,k=walk(parse(left));y,l=walk(parse(right))
            if k+l>8:raise ScientificError('degree')
            return sp.together(x-y).as_numer_denom()[0]
        x,y=residual(a),residual(b)
        if not syms:return False
        px,py=sp.Poly(x,*syms.values()),sp.Poly(y,*syms.values())
        return (not px.is_zero and not py.is_zero and px.total_degree()>0
                and py.total_degree()>0 and px.monic()==py.monic())
    except Exception:
        return False
