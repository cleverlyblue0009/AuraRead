# processor.py
import re
import json
from collections import defaultdict
from pathlib import Path
from langdetect import detect
import fitz  # PyMuPDF
from .utils import file_hash

def extract_text_with_metadata(pdf_path: str):
    doc = fitz.open(pdf_path)
    text_blocks = []
    for page_num in range(doc.page_count):
        page = doc.load_page(page_num)
        blocks = page.get_text("dict")["blocks"]
        for b in blocks:
            if b.get("type", 0) != 0:
                continue
            for line in b.get("lines", []):
                spans = line.get("spans", [])
                if not spans:
                    continue
                full_line_text = " ".join([s.get("text", "") for s in spans]).strip()
                if not full_line_text:
                    continue
                first_span = spans[0]
                text_blocks.append({
                    "text": full_line_text,
                    "page": page_num + 1,            # use 1-based pages for UI
                    "font_size": float(first_span.get("size", 0)),
                    "bbox": line.get("bbox", (0,0,0,0))
                })
    doc.close()
    return text_blocks

def get_heading_hierarchy(text_blocks):
    font_size_counts = defaultdict(int)
    for b in text_blocks:
        font_size_counts[round(b["font_size"], 2)] += 1
    if not font_size_counts:
        return {}
    sizes = sorted(font_size_counts.keys(), reverse=True)
    # approximate body size = most common font size
    body_size = sorted(font_size_counts.items(), key=lambda x: x[1], reverse=True)[0][0]
    heading_candidates = [s for s in sizes if s > body_size * 1.08]
    levels = ["H1","H2","H3","H4"]
    return {s: levels[i] for i,s in enumerate(heading_candidates[:len(levels)])}

def get_pdf_title(text_blocks):
    if not text_blocks:
        return ""
    first_page = [b for b in text_blocks if b["page"] == 1]
    if not first_page:
        return ""
    first_page.sort(key=lambda x: (-x["font_size"], x["bbox"][1]))
    max_sz = first_page[0]["font_size"]
    candidates = [b for b in first_page if b["font_size"] >= max_sz * 0.9 and b["bbox"][1] < 400]
    candidates.sort(key=lambda x: x["bbox"][1])
    lines=[]
    last_y=None
    for c in candidates:
        t = c["text"].strip()
        if len(t) < 5: continue
        if not lines or (last_y is not None and abs(c["bbox"][1]-last_y) < 30):
            lines.append(t)
            last_y = c["bbox"][3]
        else:
            break
    return " ".join(lines).strip()

def detect_headings(text_blocks, title):
    if not text_blocks:
        return []
    size_to_level = get_heading_hierarchy(text_blocks)
    font_counts = defaultdict(int)
    for b in text_blocks:
        font_counts[round(b["font_size"], 2)] += 1
    body_size = sorted(font_counts, key=font_counts.get, reverse=True)[0] if font_counts else 0

    outline=[]
    seen=set()
    for b in text_blocks:
        txt = b["text"].strip()
        if not txt: continue
        if txt == title or txt in title: continue
        if re.match(r'^\s*Page\s+\d+\s*$', txt, re.IGNORECASE): continue
        font_size = round(b["font_size"],2)
        level=None

        # numeric headings
        if re.match(r'^\d+\.\d+\.\d+\.\d+', txt): level="H4"
        elif re.match(r'^\d+\.\d+\.\d+', txt): level="H3"
        elif re.match(r'^\d+\.\d+', txt): level="H2"
        elif re.match(r'^\d+\.\s', txt) and len(txt.split())>1: level="H1"

        # font-based rules
        if level is None and font_size in size_to_level:
            cand = txt
            if len(cand) < 120 and cand.count('.') < 3 and len(cand.split()) < 15:
                level = size_to_level[font_size]
        if level is None and font_size > body_size * 1.12 and len(txt.split()) <= 8:
            # uppercase bias
            if sum(1 for ch in txt if ch.isupper()) / max(1, sum(1 for ch in txt if ch.isalpha())) > 0.45:
                level = "H1"
            else:
                level = "H2"

        if not level: 
            continue

        key = (txt, b["page"])
        if key in seen: 
            continue
        seen.add(key)
        outline.append({"level": level, "text": txt.rstrip(" ."), "page": b["page"]})
    return outline

def analyze_pdf_file(pdf_path: str):
    pdf_p = Path(pdf_path)
    # caching by file hash (fast for re-uploads)
    h = file_hash(pdf_p)
    cache_dir = pdf_p.parent / "._r1a_cache"
    cache_dir.mkdir(exist_ok=True)
    cache_file = cache_dir / f"{h}.json"
    if cache_file.exists():
        return json.loads(cache_file.read_text(encoding="utf-8"))

    blocks = extract_text_with_metadata(str(pdf_p))
    try:
        sample = " ".join([b["text"] for b in blocks[:40]])
        language = detect(sample) if sample else "unknown"
    except Exception:
        language = "unknown"
    title = get_pdf_title(blocks)
    outline = detect_headings(blocks, title)
    out = {"title": title, "language": language, "outline": outline}
    cache_file.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return out
