# backend/academics/rag/bm25.py
"""BM25 : classement lexicographique. Fonction pure, déterministe."""
from __future__ import annotations
import math
import re
import unicodedata

_STOP_WORDS_FR: frozenset[str] = frozenset({
    "le","la","les","un","une","des","de","du","au","aux","et","ou","mais","donc","car","ni",
    "que","qui","quoi","ce","ces","mon","ton","son","ma","ta","sa","mes","tes","ses",
    "nous","vous","ils","elles","eux","je","tu","il","elle","on","est","sont","a","ont",
    "ai","as","avons","avez","dans","sur","sous","avec","sans","pour","par","entre","vers",
    "chez","en","y","là","ici","si","non","pas","plus","moins","très","trop","aussi",
    "bien","mal","mieux","pire","à","été","être","fait","comme","quel","quelle",
    "quels","quelles","ne","n","d","l","s","c","qu",
})

def _remove_accents(text: str) -> str:
    text = unicodedata.normalize("NFD", text)
    return "".join(c for c in text if unicodedata.category(c) != "Mn")

def _tokenize(text: str) -> list[str]:
    text = text.lower()
    text = _remove_accents(text)
    return [w for w in re.findall(r"\w+", text, re.UNICODE) if w not in _STOP_WORDS_FR and len(w) > 1]

class BM25:
    def __init__(self, docs: list[str], k1: float = 1.5, b: float = 0.75) -> None:
        if k1 <= 0:
            raise ValueError("k1 doit être > 0")
        if not 0 <= b <= 1:
            raise ValueError("b doit être dans [0, 1]")
        self.k1 = k1
        self.b = b
        self.docs = list(docs)
        self.n = len(self.docs)
        self.tokenized_docs: list[list[str]] = [_tokenize(d) for d in self.docs]
        self.doc_lens: list[int] = [len(d) for d in self.tokenized_docs]
        self.avgdl = (sum(self.doc_lens) / self.n) if self.n else 0.0
        self.df: dict[str, int] = {}
        for doc in self.tokenized_docs:
            for term in set(doc):
                self.df[term] = self.df.get(term, 0) + 1

    def scores(self, query: str) -> list[float]:
        if self.n == 0:
            return []
        query_terms = _tokenize(query)
        if not query_terms:
            return [0.0] * self.n
        scores = [0.0] * self.n
        for term in query_terms:
            df = self.df.get(term, 0)
            if df == 0:
                continue
            idf = math.log((self.n - df + 0.5) / (df + 0.5) + 1.0)
            for i, doc in enumerate(self.tokenized_docs):
                tf = doc.count(term)
                if tf == 0:
                    continue
                dl = self.doc_lens[i]
                if self.avgdl == 0:
                    denom = tf + self.k1
                else:
                    denom = tf + self.k1 * (1.0 - self.b + self.b * dl / self.avgdl)
                scores[i] += idf * (tf * (self.k1 + 1.0)) / denom
        return scores
