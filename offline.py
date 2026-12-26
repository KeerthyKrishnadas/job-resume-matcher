"""Private multi-account launcher. No cloud accounts or services."""
from pathlib import Path
from contextlib import closing
from urllib.parse import quote
import os,sys,time,sqlite3,secrets,subprocess,shutil,webbrowser,mimetypes
from wsgiref.simple_server import make_server,WSGIRequestHandler
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIServer

root=Path(__file__).resolve().parent
public=root/"public"

class Server(ThreadingMixIn,WSGIServer):
    daemon_threads=True
class Quiet(WSGIRequestHandler):
    def log_message(self,*args): pass

def database():
    directory=Path(os.getenv("LOCALAPPDATA",Path.home()))/"SoftroniicsOffline"
    directory.mkdir(mode=0o700,exist_ok=True)
    db=directory/"accounts.sqlite3"
    with closing(sqlite3.connect(db)) as c:
        c.executescript("""CREATE TABLE IF NOT EXISTS students(id TEXT PRIMARY KEY,name TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS reports(id INTEGER PRIMARY KEY,student TEXT,role TEXT,score INTEGER,created TEXT,result TEXT,pair_key TEXT,UNIQUE(student,pair_key));
        """)
    os.environ["DATABASE_URL"]="sqlite:///"+quote(db.as_posix(),safe="/:")
    for k in ["POSTGRES_URL","ADMIN_EMAILS","GEMINI_API_KEY","FIREBASE_PROJECT_ID"]: os.environ.pop(k,None)
    from api import portal
    import offline_accounts
    with closing(sqlite3.connect(db)) as c:
        c.executescript(offline_accounts.SCHEMA)
    from django.core.management import call_command
    call_command("migrate","registry",interactive=False,verbosity=0)
    return portal


def setup_admin():
    import getpass
    portal=database()
    if portal.query("SELECT 1 FROM accounts WHERE kind='admin'"):
        print("The offline administrator is already configured.")
        return
    print("Create the single statistics-only administrator. Use an ID separate from any student profile.")
    login_id=input("Admin ID: ")
    password=getpass.getpass("Choose a password (12+ characters, typing is hidden): ")
    if password!=getpass.getpass("Confirm password: "):
        raise ValueError("Passwords do not match.")
    from offline_accounts import create_account
    create_account("Admin",login_id,password,administrator=True)
    print("Administrator created. Open Softroniics Offline and select Admin.")

def launch(open_browser=True,lan=None):
    import local_model
    try: local_model.check()
    except Exception:
        binary=shutil.which("ollama")
        if not binary: raise RuntimeError("Install Ollama first.")
        subprocess.Popen([binary,"serve"],env=dict(os.environ,OLLAMA_HOST="127.0.0.1:11434",OLLAMA_NO_CLOUD="1"),
                         stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                         creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        for _ in range(15):
            time.sleep(1)
            try: local_model.check();break
            except Exception: pass
        else: raise RuntimeError("Start Ollama and ensure the local model is installed: "+local_model.MODEL)
    portal=database()
    token=secrets.token_urlsafe(32)

    def serve(env,start):
        def reply(status,data=b"",mime="text/plain"):
            start(status,[("Content-Type",mime),("Content-Length",str(len(data))),("Cache-Control","no-store"),
                ("Referrer-Policy","no-referrer"),("Content-Security-Policy","default-src 'self'; connect-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; worker-src 'self' blob:; frame-ancestors 'none'")])
            return [data]
        if env.get("HTTP_HOST")!=host: return reply("403 Forbidden")
        if lan:
            from ipaddress import IPv4Address
            if IPv4Address(env["REMOTE_ADDR"]) not in lan.network:
                return reply("403 Forbidden")
            env["softroniics.lan"]=True
        path=env["PATH_INFO"]
        if path=="/api/portal":
            if not lan and not secrets.compare_digest(env.get("HTTP_AUTHORIZATION","").encode(),("Bearer "+token).encode()):
                return reply("401 Unauthorized",b'{"detail":"Reopen the offline launcher."}',"application/json")
            env["softroniics.offline"]=True
            return portal.app(env,start)
        name=path[1:] or "index.html"
        if "/" in name or "\\" in name or ":" in name or not (public/name).is_file():return reply("404 Not Found")
        data=(public/name).read_bytes()
        if name=="index.html":
            data=data.replace(b'<link rel="preconnect" href="https://www.gstatic.com">',b'<meta name="offline" content="true">')
        mime="application/javascript" if name.endswith((".js",".mjs")) else mimetypes.guess_type(name)[0]
        return reply("200 OK",data,mime or "application/octet-stream")
    if lan:
        from lan import listener
        host=str(lan.ip)+":8443"
        server=listener(lan,serve)
        url="https://"+host+"/"
        if not open_browser:return server,url
        print("Students on the trusted Wi-Fi can open",url)
        print("Keep this window open. Press Ctrl+C to stop sharing.")
        try: server.start()
        except KeyboardInterrupt: pass
        finally: server.stop()
        return
    server=make_server("127.0.0.1",0,serve,server_class=Server,handler_class=Quiet)
    host="127.0.0.1:"+str(server.server_port)
    url="http://"+host+"/#"+token
    if not open_browser:return server,url
    print("Using",local_model.MODEL,"on this computer. Keep this window open. Press Ctrl+C to quit.")
    if not webbrowser.open(url): print("Open this private link:",url)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()

if __name__=="__main__":
    if "--setup-manager" in sys.argv:
        import getpass
        database()
        from offline_accounts import create_account
        identifier=input("New placement manager ID: ")
        password=getpass.getpass("Password (12+ characters): ")
        if password!=getpass.getpass("Confirm password: "):
            sys.exit("Passwords do not match.")
        try: create_account("Manager",identifier,password,manager=True)
        except ValueError as exc: sys.exit(str(exc))
        print("Manager created. Use Log in with your manager ID.")
    elif "--setup-admin" in sys.argv:
        try: setup_admin()
        except ValueError as exc: print(exc)
    elif "--lan" in sys.argv:
        from lan import interface
        launch(lan=interface(sys.argv[2]))
    else: launch()
