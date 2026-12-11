"""Conservative syntax checks. A semantic auditor is still mandatory."""
import re
import unicodedata

_MATH = re.compile(r'\\\[([\s\S]*?)\\\]|\\\(([\s\S]*?)\\\)|\$\$([\s\S]*?)\$\$|(?<![\\$])\$([^$\r\n]+?)(?<!\\)\$(?!\$)')
_BROKEN = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ufffd]|\t(?:imes|ext|heta|au|frac)\b|\n(?:abla|eq|otin)\b')
_BARE = re.compile(r'(?<![\w\\])(?:frac|dfrac|tfrac|mathbb|mathcal|mathbf|mathrm|sqrt|displaystyle)\s*\{|\\(?:frac|mathbb|mathcal|sqrt|int|sum|displaystyle)\b')
def notation_ok(text):
    if _BROKEN.search(text):
        return False
    def balanced(formula):
        level=0
        for m in re.finditer(r'(?<!\\)[{}]',formula):
            level += 1 if m.group()=='{' else -1
            if level<0:return False
        return level==0 and len(formula)<=1500
    for m in _MATH.finditer(text):
        if not balanced(next(v for v in m.groups() if v is not None)):
            return False
    rest=_MATH.sub('',text)
    return not _BARE.search(rest) and not re.search(r'\\[\[\]()]|(?<!\\)\$',rest)

def check_presentation(question, context, choices, orientation, *, verbatim_context=False):
    from simple import Rejected
    if orientation!='algo' and any(not notation_ok(s) for s in [question,context,*choices]):
        raise Rejected('corrupted notation or missing math delimiters')
    norm=lambda x:' '.join(unicodedata.normalize('NFC',x).casefold().split())
    answer=norm(choices[0])
    # High-confidence lexical leakage only; avoid rejecting a short numeral/word in a given.
    if orientation!='comprehension' and not verbatim_context and len(answer)>=16 and answer in norm(context):
        raise Rejected('answer revealed in context')
