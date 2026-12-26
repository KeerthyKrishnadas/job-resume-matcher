import json, unittest, os, sqlite3
from pathlib import Path
from unittest.mock import patch
os.environ["DATABASE_URL"]="sqlite:///:memory:"
from api import portal
from django.test import Client
from analysis import spec
from django.db import connection

sample=json.loads(Path("examples/report.json").read_text(encoding="utf8"))
def model(*args):
    return dict(score=sample["score"],role=sample["role"],summary=sample["summary"],
        ratings=[dict(area=k,reason=sample["reasons"][k],score=v if v!=None else -1) for k,v in sample["metrics"].items()],
        questions=[dict(question=q,guidance=g) for group in sample["questions"].values() for q,g in group],
        tips=list(sample["tips"].values()),own=sample["own"],keywords=sample["keywords"],
        skills=[dict(name=x,status="missing",preferred=False) for x in ["Power BI","Django"]],
        resumeFacts=[sample["sections"][k] for k in spec["resumeFields"]],
        jobFacts=[sample["job"][k] for k in spec["jobFields"]])

class TestPortal(unittest.TestCase):
    def setUp(self):
        connection.ensure_connection()
        connection.connection.executescript("DROP TABLE IF EXISTS reports;DROP TABLE IF EXISTS students;"+Path("schema.sql").read_text().replace("SERIAL PRIMARY KEY","INTEGER PRIMARY KEY").replace("ALTER TABLE reports ADD COLUMN IF NOT EXISTS pair_key TEXT;","ALTER TABLE reports ADD COLUMN pair_key TEXT;"))
        import offline_accounts
        offline_accounts.sessions.clear()
        offline_accounts.failures.clear()
        connection.connection.executescript("DROP TABLE IF EXISTS accounts;"+offline_accounts.SCHEMA)
        self.c=Client(HTTP_ORIGIN="https://testserver",HTTP_X_PORTAL="student")
        self.doc=dict(zip(["resume","job"],spec["library"]["sample"]))
    def post(self,route,data):
        return self.c.post("/api/portal?route="+route,data,content_type="application/json")
    def get(self,route):
        return self.c.get("/api/portal?route="+route)
    @patch.dict(os.environ,{"MANAGER_UIDS":"staff","ADMIN_EMAILS":"admin@example.org"})
    @patch("api.portal.identity")
    def test_registry(self,auth):
        from django.core.management import call_command
        from registry.models import Assessment
        call_command("migrate","registry",verbosity=0)
        auth.return_value=("firebase:other","other@example.org")
        self.assertEqual(self.get("registry").status_code,403)
        auth.return_value=("firebase:staff","admin@example.org")
        self.assertEqual(self.get("registry").status_code,403)
        auth.return_value=("firebase:staff","manager@example.org")
        self.assertEqual(self.get("history").status_code,403)
        self.assertTrue(self.get("me").json()["manager"])
        c=dict(domain="Python",batch="B1",start="2026-01-01",expected="2026-04-01",
               status="Active",trainer="Arya",coordinator="Amal",category="A",eligibility="Eligible")
        body=dict(name="Asha",student_id="s-123",email="asha@example.org",phone="+91 9876543210",
                  branch="Kochi",courses=[c,dict(c,domain="Analytics",batch="B2",category="B",eligibility="Pending")])
        for change in [dict(email="bad"),dict(courses=[]),dict(courses=[c,c]),dict(courses=[dict(c,expected="2025-01-01")])]:
            self.assertEqual(self.post("registry",{**body,**change}).status_code,400)
        res=self.post("registry",body)
        self.assertEqual(res.status_code,201,res.content)
        self.assertEqual(self.post("registry",dict(body,student_id="S-123")).status_code,409)
        row=res.json()
        route="registry/"+str(row["id"])
        path="/api/portal?route="+route
        self.assertEqual(self.get("registry&q=asha&branch=Kochi&domain=Python&batch=B1&status=Active").json()["count"],1)
        self.assertEqual(self.get("registry"+"&domain=Python&batch=B2").json()["count"],0)
        self.assertEqual(self.get("registry&q=S-123").json()["count"],1)
        a=Assessment.objects.create(course_id=row["courses"][0]["id"],kind="Oral test",date="2026-03-01",score=75)
        row["name"]="Asha K"
        updated=self.c.put(path,row,content_type="application/json")
        self.assertEqual(updated.status_code,200,updated.content)
        self.assertEqual(self.c.put(path,row,content_type="application/json").status_code,409)
        result=self.get(route).json()
        self.assertEqual(result["name"],"Asha K")
        self.assertEqual([len(c["assessments"]) for c in result["courses"]],[1,0])
        self.assertEqual(self.c.delete(path,result,content_type="application/json").status_code,409)
        a.delete()
        self.assertEqual(self.c.delete(path,result,content_type="application/json").status_code,200)
        self.assertEqual(self.get(route).status_code,404)

    def test_auth(self):
        self.assertEqual(Client(HTTP_SOFTRONIICS_OFFLINE="true").get("/api/portal?route=me").status_code,401)
        self.assertEqual(self.get("health").status_code,200)
        self.assertEqual(self.get("history").status_code,401)
        self.assertEqual(Client().post("/api/portal?route=profile").status_code,403)
    @patch("api.portal.identity",return_value=("firebase:a","a@example.com"))
    @patch("api.portal.generate",side_effect=model)
    def test_portal(self,gen,auth):
        self.assertEqual(self.get("history").status_code,403)
        self.post("profile",{"name":"Asha"})
        self.assertEqual(self.get("me").json()["name"],"Asha")
        for suffix in ["pdf","docx"]:
            with open("examples/resume."+suffix,"rb") as f:
                response=self.c.post("/api/portal?route=extract",{"file":f})
                self.assertIn("Python",response.json()["text"])
        self.assertEqual(self.post("analyse",{}).status_code,400)
        result=self.post("analyse",self.doc).json()
        self.assertEqual(result["missing"],["Power BI"])
        self.assertEqual(result["score"],sample["score"])
        for i in range(10):
            repeated=self.post("analyse",dict(self.doc,job=self.doc["job"]+" \n")).json()
            self.assertTrue(repeated["reused"])
            self.assertEqual(repeated["score"],result["score"])
        self.assertEqual(gen.call_count,1)
        self.assertEqual(self.get("sample").json()["date"],"Sample report")
        self.assertEqual(len(self.get("history").json()["rows"]),1)
        self.assertEqual(self.get("report/1").json(),result)
        auth.return_value=("firebase:b","b@example.com")
        self.post("profile",{"name":"B"})
        self.assertEqual(self.get("history").json()["rows"],[])
        self.assertEqual(self.get("report/1").status_code,404)
        self.assertEqual(self.c.delete("/api/portal?route=report/1").status_code,404)
        gen.side_effect=ValueError
        self.assertEqual(self.post("analyse",self.doc).status_code,503)
        auth.return_value=("firebase:a","a@example.com")
        self.assertEqual(self.c.delete("/api/portal?route=report/1").status_code,200)
        self.assertEqual(self.get("history").json()["rows"],[])
    @patch("api.portal.identity",return_value=("firebase:a","a@example.com"))
    @patch.dict(os.environ,{"ADMIN_EMAILS":""})
    def test_permissions(self,auth):
        self.post("profile",{"name":"Asha","admin":True})
        self.assertFalse(self.get("me").json()["admin"])
        self.assertEqual(self.get("admin").status_code,403)
        with patch.dict(os.environ,{"ADMIN_EMAILS":"a@example.com"}):
            self.assertTrue(self.get("me").json()["admin"])
            self.assertEqual(self.get("admin").json(),dict(students=1,reports=0,authors=0))
            self.assertEqual(self.post("admin",{}).status_code,403)
            for route in ["history","report/1","sample"]:
                self.assertEqual(self.get(route).status_code,403)
            for route in ["profile","analyse","answer","role","extract","interview"]:
                self.assertEqual(self.post(route,self.doc).status_code,403)
            self.assertEqual(self.c.delete("/api/portal?route=report/1").status_code,403)
        self.assertEqual(self.post("role",{"title":""}).status_code,400)
        with patch("api.portal.role_profile",return_value={"text":"Python web developer","links":[]}) as gen:
            self.assertEqual(self.post("role",{"title":"Python developer"}).json()["text"],"Python web developer")
            gen.assert_called_once_with("Python developer")
    @patch("api.portal.identity",return_value=("firebase:a","a@example.com"))
    @patch.dict(os.environ,dict(GEMINI_API_KEY='test'))
    def test_answers_and_custom_roles(self,auth):
        self.assertEqual(self.post("answer",{}).status_code,403)
        self.post("profile",{"name":"Asha"})
        self.assertEqual(self.post("answer",{}).status_code,400)
        with patch("answers.requests.post") as call:
            call.return_value.json.return_value={"candidates":[{"content":{"parts":[{"text":"I used SQL to reconcile retail sales."}]}}]}
            response=self.post("answer",dict(self.doc,role="Analyst",question="Tell me about your project"))
            self.assertEqual(response.json()["answer"],"I used SQL to reconcile retail sales.")
            prompt=str(call.call_args.kwargs["json"])
            self.assertIn("Retail sales dashboard",prompt)
            self.assertNotIn("asha@example.com",prompt)
        title="Children-s Book Editor & Illustrator"
        with patch("api.portal.role_profile",return_value={"text":"Custom role"}) as gen:
            self.assertEqual(self.post("role",{"title":title}).status_code,200)
            gen.assert_called_once_with(title)

    @patch.dict(os.environ,{"FIREBASE_PROJECT_ID":"demo","ADMIN_EMAILS":"owner@example.org"})
    @patch("api.portal.verify_firebase_token")
    def test_online_providers(self,verify):
        self.c.defaults["HTTP_AUTHORIZATION"]="Bearer test"
        def use(uid,provider,email,verified=True):
            verify.return_value=dict(iss="https://securetoken.google.com/demo",sub=uid,email=email,
                                     email_verified=verified,firebase={"sign_in_provider":provider})
        use("u1","password","student@example.org",False)
        self.assertEqual(self.post("profile",{"name":"Fake"}).status_code,401)
        use("u1","password","student@example.org")
        self.assertFalse(self.post("profile",{"name":"Student","admin":True}).json()["admin"])
        with patch("api.portal.generate",side_effect=model):
            first=self.post("analyse",self.doc).json()
        use("u1","google.com","student@example.org")
        self.assertEqual(self.get("report/1").json(),first)
        use("u2","password","other@example.org")
        self.post("profile",{"name":"Other"})
        self.assertEqual(self.get("report/1").status_code,404)
        self.assertEqual(self.get("admin").status_code,403)
        use("u3","password","owner@example.org",False)
        self.assertEqual(self.get("admin").status_code,401)
        for provider in ["password","google.com"]:
            use("u3",provider,"owner@example.org")
            self.assertEqual(self.get("admin").json(),dict(students=2,authors=1,reports=1))
            self.assertEqual(self.get("history").status_code,403)
            self.assertEqual(self.get("report/1").status_code,403)
            self.assertEqual(self.post("profile",{"name":"Owner"}).status_code,403)
        use("u3","anonymous","owner@example.org")
        self.assertEqual(self.get("admin").status_code,401)

    def local_client(self):
        return Client(HTTP_ORIGIN="http://testserver",HTTP_X_PORTAL="student",**{"softroniics.offline":True})

    def student_login(self,loginId,register=False):
        credentials=dict(name="Example",loginId=loginId,password="Fictional!12345",admin=True)
        if register:
            self.assertEqual(self.post("register",credentials).status_code,201)
        response=self.post("login",credentials)
        self.assertEqual(response.status_code,200)
        self.c.defaults["HTTP_X_LOCAL_SESSION"]=response.json()["session"]
        self.assertFalse(self.get("me").json()["admin"])

    def test_offline_isolation(self):
        import offline_accounts
        self.c=self.local_client()
        self.assertEqual(self.get("history").status_code,401)
        self.assertEqual(self.post("register",dict(name="Demo",loginId="test@example.com",password="LongEnoughPassword")).status_code,400)
        self.assertEqual(self.post("register",dict(name="Demo",loginId="demo-001",password="tiny")).status_code,400)
        self.student_login("a-001",True)
        self.assertEqual(self.post("register",dict(name="A",loginId="A-001",password="AnotherLongPassword")).status_code,400)
        self.assertEqual(self.get("admin").status_code,403)
        with patch("local_model.generate",side_effect=model):
            first=self.post("analyse",self.doc).json()
        db=portal.query("SELECT result,role FROM reports")[0]
        self.assertNotIn(first["role"],db[1])
        self.assertNotIn("Retail",db[0])
        self.assertNotIn("Fictional",portal.query("SELECT password_hash FROM accounts")[0][0])
        self.assertEqual(self.get("report/1").json(),first)
        self.post("logout",{})
        self.assertEqual(self.get("report/1").status_code,401)
        self.assertEqual(self.post("login",dict(loginId="a-001",password="Wrong password")).status_code,400)
        self.student_login("b-001",True)
        self.assertEqual(self.get("history").json()["rows"],[])
        self.assertEqual(self.get("report/1").status_code,404)
        self.assertEqual(self.c.delete("/api/portal?route=report/1").status_code,404)
        self.assertEqual(self.post("interview",self.doc).status_code,404)
        with patch("local_model.generate",side_effect=model):
            second=self.post("analyse",self.doc).json()
        self.assertNotIn("reused",second)
        self.post("logout",{})
        for loginId,index,expected in [("A-001",1,first),("b-001",2,second)]:
            self.student_login(loginId)
            self.assertEqual([row[0] for row in self.get("history").json()["rows"]],[index])
            self.assertEqual(self.get("report/"+str(index)).json(),expected)
            self.assertEqual(self.get("report/"+str(3-index)).status_code,404)
            self.assertTrue(self.post("analyse",self.doc).json()["reused"])
            self.post("logout",{})
        offline_accounts.create_account("Owner","admin-001","SamplePassword123",administrator=True)
        creds=dict(loginId="admin-001",password="SamplePassword123")
        self.assertEqual(self.post("login",creds).status_code,400)
        self.c.defaults["HTTP_X_LOCAL_SESSION"]=self.post("adminlogin",creds).json()["session"]
        self.assertEqual(self.get("admin").json(),dict(students=2,reports=2,authors=2))
        for route in ["history","report/1","report/2","sample"]:
            self.assertEqual(self.get(route).status_code,403)
        for route in ["profile","analyse","answer","interview","role","extract"]:
            self.assertEqual(self.post(route,self.doc).status_code,403)
        self.assertEqual(self.c.delete("/api/portal?route=report/1").status_code,403)
        self.post("logout",{})
        self.assertEqual(self.get("admin").status_code,401)


    def test_offline_interview_cache(self):
        self.c=self.local_client()
        self.student_login("test-001",True)
        with patch("local_model.generate",side_effect=model),patch("local_model.interview",return_value=sample["questions"]) as prep:
            report=self.post("analyse",self.doc).json()
            self.assertTrue(report["pendingInterview"])
            self.assertFalse(prep.called)
            self.assertEqual(self.post("interview",self.doc).json(),sample["questions"])
            self.assertEqual(self.post("interview",self.doc).json(),sample["questions"])
            prep.assert_called_once()
            saved=self.get("report/1").json()
            self.assertFalse(saved["pendingInterview"])
            self.assertEqual(saved["score"],report["score"])
            self.assertEqual(saved["questions"],sample["questions"])
            body=dict(self.doc,role="Data Analyst",question=sample["questions"]["Technical"][0][0])
            with patch("answers.answer",return_value="I used SQL.") as reply:
                for i in range(2):
                    self.assertEqual(self.post("answer",body).json()["answer"],"I used SQL.")
                reply.assert_called_once()
            self.assertEqual(self.post("interview",dict(self.doc,job="Different role")).status_code,404)

    def test_offline_evidence(self):
        import local_model
        docs=local_model.evidence("Designed SQL sales reports.","Required skills: SQL, Power BI")
        checks={"SQL":{"quote":"SQL sales reports","status":"matched"},
                "Power BI":{"quote":"Built Power BI dashboard","status":"matched"}}
        with patch("local_model.ask",side_effect=[dict(role="Analyst",own=["SQL"],checks=checks),dict(score=68,summary="SQL experience")]) as infer:
            result=local_model.evaluate(docs)
            self.assertEqual(result["missing"],["Power BI"])
            self.assertEqual(infer.call_args.args[1]["missing_required"],["Power BI"])
            self.assertEqual(result["score"],68)
        self.assertIn("Power BI",local_model.read_sections(self.doc["job"],"jobFields")[0])
        self.assertIsNone(local_model.read_sections("Some unstructured text","resumeFields"))

if __name__=="__main__": unittest.main()
