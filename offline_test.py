"""Run with local Ollama installed. Uses an isolated folder, never real reports."""
import tempfile,os,threading,requests,time
from offline import launch
from analysis import spec
with tempfile.TemporaryDirectory() as tmp:
    os.environ["LOCALAPPDATA"]=tmp
    server,url=launch(False)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    origin,token=url.split("/#")
    client=requests.Session()
    client.trust_env=False
    api=origin+"/api/portal?route="
    assert client.get(api+"history").status_code==401
    client.headers.update({"Authorization":"Bearer "+token,"X-Portal":"student","Origin":origin})
    credentials={"email":"tester@example.com","name":"Demo","password":os.urandom(24).hex()}
    reg=client.post(api+"register",json=credentials)
    assert reg.status_code==201,(reg.status_code,reg.text[:200])
    client.headers["X-Local-Session"]=client.post(api+"login",json=credentials).json()["session"]
    assert client.get(api+"me").json()["name"]=="Demo"
    def post(path,body):
        t=time.time()
        r=client.post(api+path,json=body,timeout=600)
        print(path,r.status_code,round(time.time()-t),r.text[:120],flush=True)
        r.raise_for_status()
        return r.json()
    body=dict(zip(("resume","job"),spec["library"]["sample"]))
    post("role",dict(title="Supply Chain Coordinator"))
    post("answer",dict(role="Data analyst",resume=body["resume"],question="Tell me about your dashboard project."))
    report=post("analyse",body)
    print(report["reasons"]["Skills"],report["tips"]["Technical skills"],flush=True)
    assert report["pendingInterview"]
    questions=post("interview",body)
    assert sum(map(len,questions.values()))==20
    assert post("interview",body)==questions
    report.update(questions=questions,pendingInterview=False)
    assert post("analyse",body)["reused"]
    assert client.get(api+"history").json()["rows"][0][2]==report["score"]
    assert client.get(api+"report/1").json()==report
    assert client.delete(api+"report/1").ok
    server.shutdown()
    server.server_close()
    print("Offline checks passed")
