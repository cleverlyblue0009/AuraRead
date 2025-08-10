# round1b.py
from .outline_core import extract_outline_blocks
from . import scoring 
from datetime import datetime
import os
import json

def build_sections_from_blocks(title_block, blocks, doc_name):
    sections=[]
    current=None
    current_text=[]
    current_pages=set()
    def flush():
        nonlocal current, current_text, current_pages
        if current:
            sections.append({"doc": doc_name, "heading": current.text, "page": min(current_pages) if current_pages else current.page, "text": " ".join(current_text).strip()})
        current=None
        current_text=[]
        current_pages=set()

    for b in blocks:
        if b.tag=="TITLE":
            continue
        if b.tag=="HEADING":
            flush()
            current=b
            current_text=[]
            current_pages={b.page}
        else:
            if current is not None:
                current_text.append(b.text)
                current_pages.add(b.page)
    flush()
    if not sections:
        text_all = " ".join([b.text for b in blocks if b.tag!="TITLE"]).strip()
        sections.append({"doc": doc_name, "heading": doc_name, "page": 1, "text": text_all})
    return sections

def extract_subsections(section, persona, job, max_snips=3):
    import re
    SNIP_SPLIT_RE = re.compile(r"(?<=[\.!?])\s+|[\r\n]+|•")
    txt = section.get("text","")
    if not txt:
        return []
    parts=[]
    for seg in SNIP_SPLIT_RE.split(txt):
        seg = seg.strip()
        if not seg: continue
        seg = re.sub(r"^[•\-\*\u2022●◦]\s*", "", seg)
        parts.append(seg)
    if not parts: return []
    query = scoring.build_query(persona, job)
    scores = scoring.tfidf_scores(query, parts)
    order = scores.argsort()[::-1]
    out=[]
    base_page = section.get("page",1)
    for idx in order[:max_snips]:
        out.append({"document": section["doc"], "refined_text": parts[int(idx)], "page_number": base_page})
    return out

def analyze_with_persona(pdf_path, persona, job, topk_sections=12, max_snips=3):
    doc_name = os.path.basename(pdf_path)
    title, blocks = extract_outline_blocks(str(pdf_path))
    sections = build_sections_from_blocks(title, blocks, doc_name)
    if not sections:
        return {"metadata":{"input_documents":[doc_name],"persona":persona,"job_to_be_done":job,"processing_timestamp":datetime.utcnow().isoformat()},"extracted_sections":[],"subsection_analysis":[]}
    headings = [s["heading"] for s in sections]
    texts = [s["text"] for s in sections]
    kw = scoring.build_keywords(persona, job)
    scores = scoring.combined_scores(scoring.build_query(persona, job), headings, texts, kw)
    ranked = []
    for s, sc in zip(sections, scores):
        ranked.append({**s, "score": float(sc)})
    ranked = sorted(ranked, key=lambda x: x["score"], reverse=True)
    for i, r in enumerate(ranked, start=1):
        r["importance_rank"] = i
    top = ranked[:min(len(ranked), topk_sections)]
    subs=[]
    for sec in top:
        subs += extract_subsections(sec, persona, job, max_snips)
    out = {"metadata":{"input_documents":[doc_name],"persona":persona,"job_to_be_done":job,"processing_timestamp":datetime.utcnow().isoformat()},"extracted_sections":[{"document":s["doc"],"section_title":s["heading"],"importance_rank":s["importance_rank"],"page_number":s["page"]} for s in top],"subsection_analysis":subs}
    return out
