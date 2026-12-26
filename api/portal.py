import os, re, json, hashlib, unicodedata, secrets
from pathlib import Path
import dj_database_url
import requests
from django.conf import settings

url=os.getenv("DATABASE_URL") or os.getenv("POSTGRES_URL")
if not settings.configured:
    settings.configure(
        SECRET_KEY=os.getenv("DJANGO_SECRET_KEY") or secrets.token_urlsafe(48),
        DEFAULT_AUTO_FIELD="django.db.models.AutoField",ROOT_URLCONF=__name__,ALLOWED_HOSTS=["*"],DEBUG=False,
        INSTALLED_APPS=["rest_framework","registry"],
        DATABASES={"default":dj_database_url.parse(url or "sqlite:///:memory:")},
        REST_FRAMEWORK={"DEFAULT_AUTHENTICATION_CLASSES":[],"UNAUTHENTICATED_USER":None,
         "DEFAULT_RENDERER_CLASSES":["rest_framework.renderers.JSONRenderer"]},
        DATA_UPLOAD_MAX_MEMORY_SIZE=4500000)
from django.core.wsgi import get_wsgi_application
app=get_wsgi_application()
from django.db import connection,transaction
from django.urls import path
from django.http import JsonResponse
from rest_framework.decorators import api_view
from google.oauth2.id_token import verify_firebase_token
from google.auth.transport.requests import Request
from roles import role_profile
from analysis import parse,generate,assemble,spec

def query(sql,*args):
    with connection.cursor() as c:
        c.execute(sql,args)
        return c.fetchall() if c.description else []

def respond(data,status=200):
    return JsonResponse(data,status=status,headers={"Cache-Control":"private, no-store"})

def fail(msg,status=400):
    return respond({"detail":msg},status)

def pair_key(uid,*texts):
    items=[uid]+[" ".join(unicodedata.normalize("NFC",s).split()) for s in texts]
    return hashlib.sha256(json.dumps(items,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()

def identity(header,project):
    if not project or not header.startswith("Bearer "): raise ValueError
    token=verify_firebase_token(header[7:],Request(),audience=project)
    if (token["iss"]!="https://securetoken.google.com/"+project or not token["sub"]
        or token.get("email_verified") is not True or not token.get("email")
        or token["firebase"]["sign_in_provider"] not in ("google.com","password")):
        raise ValueError
    return "firebase:"+token["sub"],token["email"]

def analyse(uid,body,sample,offline=False,vault=None):
    if offline:
        from offline_accounts import encode,decode
        if vault is None: return fail("Sign in again.",401)
        if sample:
            fixture = Path(__file__).resolve().parents[1] / "examples" / "report.json"
            preview = json.loads(fixture.read_text(encoding="utf8"))
            return respond(dict(preview,date="Sample report",model="Offline example"))
    resume,job=spec["library"]["sample"] if sample else (body.get("resume"),body.get("job"))
    for s in [resume,job]:
        if not isinstance(s,str) or len(s)>60000 or len(s.split())<3:
            return fail("Provide 3 or more words and up to 60,000 characters per document.")
    key=pair_key(uid,resume,job)
    def find():
        rows=query("SELECT result FROM reports WHERE student=%s AND pair_key=%s",uid,key)
        if rows: return respond(dict(decode(vault,rows[0][0]) if offline else json.loads(rows[0][0]),reused=True))
    if not sample:
        cached=find()
        if cached: return cached
        for rid,raw in query("SELECT id,result FROM reports WHERE student=%s AND pair_key IS NULL ORDER BY id DESC",uid):
            old=decode(vault,raw) if offline else json.loads(raw)
            if old.get("scoring")=="semantic-v1" and pair_key(uid,old["sections"]["Resume"],old["job"]["Description"])==key:
                return respond(dict(old,reused=True))
    try:
        if offline:
            import local_model
            result=assemble(local_model.generate(resume,job),resume,job,defer_interview=True)
            result["model"]=local_model.MODEL
        else: result=assemble(generate(resume,job),resume,job)
    except requests.HTTPError as e:
        if offline: return fail("Check that Ollama is running with the selected model.",503)
        return fail("AI unavailable. Please retry later. No report was saved.",429 if e.response.status_code==429 else 503)
    except Exception:
        if offline: return fail("The local model could not complete this report. Try shorter documents or a larger local model.",503)
        return fail("AI could not finish this report. Please retry later. No report was saved.",503)
    if sample: return respond(dict(result,date="Sample report"))
    saved=query("INSERT INTO reports(student,role,score,created,result,pair_key) VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT(student,pair_key) DO NOTHING RETURNING id",
        uid,encode(vault,[result["role"],result["score"]]) if offline else result["role"],
        0 if offline else result["score"],result["date"],encode(vault,result) if offline else json.dumps(result),key)
    return respond(result) if saved else find() or fail("Report removed. Retry.",409)

@api_view(["GET","POST","PUT","DELETE"])
def portal(request):
    route=request.GET.get("route","")
    method=request.method
    offline=request.META.get("softroniics.offline") is True
    project=os.getenv("FIREBASE_PROJECT_ID")
    if method!="GET" and (request.headers.get("X-Portal")!="student" or request.headers.get("Origin")!=("http://" if offline and not request.META.get("softroniics.lan") else "https://")+request.get_host()):
        return fail("Invalid request.",403)
    if route=="config" and method=="GET":
        if not project: return fail("Firebase unavailable.",503)
        return respond(dict(projectId=project,apiKey=os.getenv("FIREBASE_API_KEY"),appId=os.getenv("FIREBASE_APP_ID"),authDomain=project+".firebaseapp.com"))
    if route=="health":
        try:
            query("SELECT student,pair_key FROM reports JOIN students ON students.id=student LIMIT 0")
            return respond(dict(database="ready",backend="Django REST Framework"))
        except Exception: return fail("Database unavailable.",503)
    vault=None
    if offline:
        from offline_accounts import create_account,login,session,encode,decode
        token=request.headers.get("X-Local-Session","")
        if method=="POST" and route in ("register","login","adminlogin"):
            body=request.data
            if not isinstance(body,dict): return fail("Invalid request.")
            try:
                if route=="register":
                    create_account(body.get("name"),body.get("loginId"),body.get("password"))
                    return respond({"registered":True},201)
                return respond({"session":login(body.get("loginId"),body.get("password"),
                                              "admin" if route=="adminlogin" else "student")})
            except ValueError as exc: return fail(str(exc))
        if method=="POST" and route=="logout":
            session(token,logout=True)
            return respond({})
        account=session(token)
        if not account: return fail("Please sign in again.",401)
        uid,email,vault=account.uid,account.login_id,account.vault
        admin=account.kind=="admin"
    else:
        try: uid,email=identity(request.headers.get("Authorization",""),project)
        except Exception: return fail("Sign in with a verified email or Google account.",401)
        admin=email.casefold() in {e.strip().casefold() for e in os.getenv("ADMIN_EMAILS","").split(",") if e.strip()}
    manager = uid.startswith("manager:") if offline else uid.removeprefix("firebase:") in {
        value.strip() for value in os.getenv("MANAGER_UIDS","").split(",") if value.strip()
    }
    if manager and not admin:
        if route=="me" and method=="GET":
            return respond(dict(name="Placement manager",manager=True,admin=False))
        if route=="registry" or route.startswith("registry/"):
            from registry.views import manage
            return manage(request,route,respond,fail)
        return fail("Student management only.",403)
    if route=="registry" or route.startswith("registry/"):
        return fail("Manager access required.",403)
    if method=="PUT": return fail("Unsupported method.",405)
    if admin:
        if route=="me" and method=="GET": return respond(dict(name="Administrator",admin=True))
        if route!="admin" or method!="GET": return fail("Statistics only.",403)
    if route=="admin" and method=="GET":
        if not admin: return fail("Admin access required.",403)
        totals=query("SELECT (SELECT COUNT(*) FROM students),COUNT(*),COUNT(DISTINCT student) FROM reports")[0]
        return respond(dict(students=totals[0],reports=totals[1],authors=totals[2]))
    rows=query("SELECT name FROM students WHERE id=%s",uid)
    if offline and route=="me" and method=="GET":
        import local_model
        return respond(dict(name=rows[0][0],loginId=email,admin=False,model=local_model.MODEL))
    if route=="me" and method=="GET": return respond(dict(name=rows[0][0] if rows else None,email=email,admin=admin))
    if route=="profile" and method=="POST":
        name=request.data.get("name")
        if not isinstance(name,str) or not name.strip() or len(name)>80: return fail("Enter your full name.")
        query("INSERT INTO students(id,name) VALUES(%s,%s) ON CONFLICT(id) DO UPDATE SET name=excluded.name",uid,name.strip())
        return respond(dict(name=name.strip(),email=email,admin=admin))
    if not rows: return fail("Complete your student profile first.",403)
    if offline and route=="interview" and method=="POST":
        from local_model import interview
        if request.data.get("sample") is True:
            resume,job=spec["library"]["sample"]
            old=None
        else:
            resume,job=request.data.get("resume"),request.data.get("job")
            if not isinstance(resume,str) or not isinstance(job,str): return fail("Missing report.")
            key=pair_key(uid,resume,job)
            records=query("SELECT result FROM reports WHERE student=%s AND pair_key=%s",uid,key)
            if not records: return fail("Report no longer available.",404)
            old=records[0][0]
            record=decode(vault,old)
            if record.get("questions"): return respond(record["questions"])
            resume,job=record["sections"]["Resume"],record["job"]["Description"]
        try: groups=interview(resume,job)
        except Exception: return fail("Could not prepare questions. Check Ollama and retry.",503)
        if old:
            record.update(questions=groups,pendingInterview=False)
            query("UPDATE reports SET result=%s WHERE student=%s AND pair_key=%s AND result=%s",
                encode(vault,record),uid,key,old)
        return respond(groups)
    if route=="answer" and method=="POST":
        from answers import answer
        try:
            if offline and request.data.get("job"):
                key=pair_key(uid,request.data["resume"],request.data["job"])
                records=query("SELECT result FROM reports WHERE student=%s AND pair_key=%s",uid,key)
                if records:
                    record=decode(vault,records[0][0])
                    entry=next((item for group in record["questions"].values() for item in group if item[0]==request.data["question"]),None)
                    if entry:
                        if len(entry)>2:return respond({"answer":entry[2]})
                        reply=answer(dict(request.data,missing=record["missing"]),True)
                        entry.append(reply)
                        query("UPDATE reports SET result=%s WHERE student=%s AND pair_key=%s AND result=%s",
                              encode(vault,record),uid,key,records[0][0])
                        return respond({"answer":reply})
            return respond({"answer":answer(request.data,offline)})
        except ValueError: return fail("Check the question and resume length.")
        except Exception: return fail("Could not generate an answer. Please try again.",503)
    if route=="role" and method=="POST":
        title=request.data.get("title")
        if not isinstance(title,str) or not 2<=len(title.strip())<=100 or not title.isprintable() or not any(c.isalpha() for c in title):
            return fail("Enter a job title, for example Junior Data Analyst.")
        try:
            if offline:
                from local_model import role
                return respond(role(title.strip()))
            return respond(role_profile(" ".join(title.split())))
        except ValueError: return fail("Try a more specific job title.")
        except Exception: return fail("Could not generate a role description. Try again or paste one.",503)
    if route=="extract" and method=="POST":
        try:
            text=parse(request.FILES["file"])
            if not text.strip() or len(text)>60000: raise ValueError
            return respond(dict(text=text))
        except Exception: return fail("Cannot read this document.")
    if route=="history" and method=="GET":
        if offline:
            rows=query("SELECT id,role,created FROM reports WHERE student=%s ORDER BY id DESC",uid)
            return respond(dict(rows=[[rid,*decode(vault,meta),created] for rid,meta,created in rows],ai=True))
        return respond(dict(rows=query("SELECT id,role,score,created FROM reports WHERE student=%s ORDER BY id DESC",uid),ai=bool(os.getenv("GEMINI_API_KEY"))))
    if (route,method) in [("sample","GET"),("analyse","POST")]:
        return analyse(uid,request.data,route=="sample",offline,vault)
    if re.fullmatch(r"report/\d{1,10}",route):
        rid=int(route.split("/")[1])
        if method=="DELETE" and query("DELETE FROM reports WHERE student=%s AND id=%s RETURNING id",uid,rid):
            return respond({})
        if method=="GET":
            rows=query("SELECT result FROM reports WHERE student=%s AND id=%s",uid,rid)
            if rows: return respond(decode(vault,rows[0][0]) if offline else json.loads(rows[0][0]))
    return fail("Report unavailable.",404)

urlpatterns=[path("api/portal",portal),path("",portal),path("api/portal.py",portal)]
