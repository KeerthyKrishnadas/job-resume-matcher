"""Run with a trusted adapter IP/prefix. Two clients, temporary accounts."""
import os, sys, tempfile, threading, requests
from concurrent.futures import ThreadPoolExecutor
from offline import launch
from lan import interface, certificates

address = interface(sys.argv[1])
with tempfile.TemporaryDirectory() as tmp:
    os.environ['LOCALAPPDATA'] = tmp
    server,url = launch(False,address)
    from offline_accounts import create_account
    password = os.urandom(16).hex()
    create_account("Admin","ADMIN01",password,administrator=True)
    ca = str(certificates(address.ip)[0])
    server.prepare()
    thread = threading.Thread(target=server.serve,daemon=True)
    thread.start()
    api = url+"api/portal?route="
    def client(user):
        with requests.Session() as c:
            c.trust_env = False
            c.verify = ca
            c.headers.update({"Origin":url.rstrip("/"),"X-Portal":"student"})
            assert 'name="offline"' in c.get(url).text
            data = dict(loginId=user,name=user,password=password)
            admin = user=="ADMIN01"
            if not admin:
                response = c.post(api+"register",json=data)
                assert response.status_code==201,(response.status_code,response.text[:100])
            for _ in range(2):
                token = c.post(api+("adminlogin" if admin else "login"),json=data).json()["session"]
                c.headers["X-Local-Session"]=token
                if admin:
                    assert c.get(api+"admin").json()==dict(students=2,reports=0,authors=0)
                    assert c.get(api+"history").status_code==403
                else:
                    assert c.get(api+"me").json()["name"]==user
                    assert c.get(api+"admin").status_code==403
                assert c.post(api+"logout",json={}).ok
                assert c.get(api+"me").status_code==401
    try:
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(client,["SFT01","SFT02"]))
        client("ADMIN01")
        print("HTTPS, concurrent students, re-login and admin isolation passed")
    finally:
        server.stop()
        thread.join(5)
        from django.db import connections
        connections.close_all()
