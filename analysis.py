import json, os, re, io, zipfile
from pathlib import Path
from datetime import datetime, timezone
from functools import lru_cache
import requests

spec=json.loads(Path(__file__).with_name("analysis.json").read_text(encoding="utf8"))

def parse(file):
    if file.size>4_000_000:
        raise ValueError
    raw=file.read()
    if file.name.lower().endswith(".pdf") and b"%PDF" in raw[:1024]:
        import pymupdf
        with pymupdf.open(stream=raw,filetype="pdf") as pdf:
            if len(pdf)>100 or pdf.needs_pass: raise ValueError
            return "\n".join(page.get_text() for page in pdf)
    if file.name.lower().endswith(".docx"):
        import docx
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            if sum(f.file_size for f in archive.infolist())>24_000_000: raise ValueError
        document=docx.Document(io.BytesIO(raw))
        return "\n".join([p.text for p in document.paragraphs]+
             [cell.text for t in document.tables for row in t.rows for cell in row.cells])
    raise ValueError

@lru_cache(maxsize=1)
def tokenizer():
    from spacy.lang.en import English
    return English().tokenizer

def terms(text):
    return " "+" ".join(t.lower_ for t in tokenizer()(text) if not t.is_space and not t.is_punct)+" "

contacts=r"\b[\w.+-]+@[\w.-]+\.\w+\b|https?://\S+|\+?\d[\d ().-]{8,}\d"
def generate(resume,job):
    docs={k:re.sub(contacts,"[private]",v) for k,v in dict(resume=resume,job=job).items()}
    prompt=spec["prompt"]+"\n"+json.dumps(docs,ensure_ascii=False)
    r=requests.post("https://generativelanguage.googleapis.com/v1beta/models/"+spec["model"]+":generateContent",
        headers={"x-goog-api-key":os.environ["GEMINI_API_KEY"]},
        json={"contents":[{"role":"user","parts":[{"text":prompt}]}],"generationConfig":spec["config"]},timeout=(5,55))
    r.raise_for_status()
    parts=r.json()["candidates"][0]["content"]["parts"]
    return json.loads("".join(p["text"] for p in parts if not p.get("thought")))

def assemble(o,resume,job,defer_interview=False):
    def score(n):
        if type(n)!=int or not 0<=n<=100: raise ValueError
        return n
    def text(s):
        if not isinstance(s,str) or not s.strip() or len(s)>4000: raise ValueError
        return s
    def fields(keys,values):
        return dict(zip(spec[keys],map(text,o[values]),strict=True))
    result=dict(ai=True,model=spec["model"],scoring="semantic-v1",date=datetime.now(timezone.utc).isoformat(),
        score=score(o["score"]),role=text(o["role"])[:120],summary=text(o["summary"]),
        sections=dict(fields("resumeFields","resumeFacts"),Resume=resume,Contact=" · ".join(re.findall(contacts,resume)) or "Not detected"),
        job=dict(fields("jobFields","jobFacts"),Description=job),tips=fields("tipNames","tips"),
        own=list(map(text,o["own"])),keywords=list(map(text,o["keywords"])),metrics={},reasons={},questions={},
        required=[],preferred=[],matched=[],partial=[],missing=[])
    ratings={item["area"]:item for item in o["ratings"]}
    for area in spec["dimensions"]:
        item=ratings[area]
        result["metrics"][area]=None if item["score"]==-1 else score(item["score"])
        result["reasons"][area]=text(item["reason"])
    jd=terms(job)
    seen=set()
    for s in o["skills"]:
        name=text(s["name"]).strip()
        status=s["status"]
        if status not in ("matched","missing","partial"): raise ValueError
        if name.lower() in seen or (status!="matched" and terms(name) not in jd): continue
        seen.add(name.lower())
        result["required"].append(name)
        result[status].append(name)
        if s["preferred"]: result["preferred"].append(name)
    if defer_interview:
        result["pendingInterview"]=True
        return result
    questions=[[text(q["question"]),text(q["guidance"])] for q in o["questions"]]
    if len(questions)!=20: raise ValueError
    for key,count in spec["counts"].items():
        result["questions"][key],questions=questions[:count],questions[count:]
    return result
