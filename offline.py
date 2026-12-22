"""Private single-user launcher. No cloud accounts or services."""
from pathlib import Path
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

def launch(open_browser=True):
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
    directory=Path(os.getenv("LOCALAPPDATA",Path.home()))/"SoftroniicsOffline"
    directory.mkdir(mode=0o700,exist_ok=True)
    db=directory/"reports.sqlite3"
    with sqlite3.connect(db) as c:
        c.executescript("""CREATE TABLE IF NOT EXISTS students(id TEXT PRIMARY KEY,name TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS reports(id INTEGER PRIMARY KEY,student TEXT,role TEXT,score INTEGER,created TEXT,result TEXT,pair_key TEXT,UNIQUE(student,pair_key));
        INSERT OR IGNORE INTO students VALUES('local','Offline user');""")
    os.environ["DATABASE_URL"]="sqlite:///"+db.as_posix()
    for k in ["POSTGRES_URL","ADMIN_EMAILS","GEMINI_API_KEY","FIREBASE_PROJECT_ID"]: os.environ.pop(k,None)
    from api import portal
    token=secrets.token_urlsafe(32)
    host="127.0.0.1:8766"
    def serve(env,start):
        def reply(status,data=b"",mime="text/plain"):
            start(status,[("Content-Type",mime),("Content-Length",str(len(data))),("Cache-Control","no-store"),
                ("Referrer-Policy","no-referrer"),("Content-Security-Policy","default-src 'self'; connect-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; worker-src 'self' blob:; frame-ancestors 'none'")])
            return [data]
        if env.get("HTTP_HOST")!=host: return reply("403 Forbidden")
        path=env["PATH_INFO"]
        if path=="/api/portal":
            if not secrets.compare_digest(env.get("HTTP_AUTHORIZATION","").encode(),("Bearer "+token).encode()):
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
    server=make_server("127.0.0.1",8766,serve,server_class=Server,handler_class=Quiet)
    url="http://"+host+"/#"+token
    if not open_browser:return server,url
    print("Using",local_model.MODEL,"on this computer. Keep this window open. Press Ctrl+C to quit.")
    if not webbrowser.open(url): print("Open this private link:",url)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()

if __name__=="__main__":launch()
