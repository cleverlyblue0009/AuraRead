# scoring.py
import re, math
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

STOPWORDS = {"a","an","the","of","to","and","in","on","for","with","by","is","are","be","was","were","as","at","from","or","that","this","it","its","into","about","your","their","his","her","our","we","you","i"}
WORD_RE = re.compile(r"[A-Za-z0-9_]+")

def tokenize(text: str):
    if not text: return []
    return [w.lower() for w in WORD_RE.findall(text)]

def keyword_set(text: str):
    return {w for w in tokenize(text) if w not in STOPWORDS and len(w) > 2}

def build_query(persona: str, job: str):
    return f"{persona} {job}".strip()

def build_keywords(persona: str, job: str):
    return keyword_set(persona) | keyword_set(job)

def tfidf_scores(query: str, sections):
    if not sections:
        return np.array([])
    try:
        vec = TfidfVectorizer(lowercase=True, stop_words=list(STOPWORDS), max_features=20000)
        docs = [query] + list(sections)
        mat = vec.fit_transform(docs)
        sims = cosine_similarity(mat[0], mat[1:]).flatten()
        return sims
    except Exception:
        # fallback: simple token overlap
        qkw = set(tokenize(query))
        scores = []
        for s in sections:
            toks = set(tokenize(s))
            inter = qkw & toks
            denom = max(1, len(toks))
            scores.append(len(inter) / denom)
        return np.array(scores)

def heading_overlap_score(heading: str, kw: set):
    if not heading: return 0.0
    hkw = {w for w in tokenize(heading) if w not in STOPWORDS}
    if not hkw: return 0.0
    return len(hkw & kw) / len(hkw)

def domain_boost_score(text: str, kw: set):
    toks = {w for w in tokenize(text) if w not in STOPWORDS}
    if not toks: return 0.0
    overlap = len(toks & kw)
    return math.log1p(overlap) / 5.0

def combined_scores(query: str, headings, texts, kw:set, w_tfidf=0.6, w_head=0.25, w_domain=0.15):
    tf = tfidf_scores(query, texts)
    head = np.array([heading_overlap_score(h, kw) for h in headings]) if headings else np.zeros(len(texts))
    domain = np.array([domain_boost_score(t, kw) for t in texts]) if texts else np.zeros(len(texts))
    # align lengths
    n = max(len(tf), len(head), len(domain))
    if len(tf) < n: tf = np.pad(tf, (0, n - len(tf)), 'constant')
    if len(head) < n: head = np.pad(head, (0, n - len(head)), 'constant')
    if len(domain) < n: domain = np.pad(domain, (0, n - len(domain)), 'constant')
    score = w_tfidf*tf + w_head*head + w_domain*domain
    return score
