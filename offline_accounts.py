"""Local-only accounts. Imported only by the offline launcher and tests."""
import base64
import json
import secrets
import threading
import time
from dataclasses import dataclass
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from django.contrib.auth.hashers import check_password, make_password
import re
from django.db import IntegrityError, connection, transaction

# Retain the legacy email column for existing accounts. New accounts use IDs.
SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts(
    uid TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
    salt BLOB NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('student','admin')));
CREATE UNIQUE INDEX IF NOT EXISTS single_admin ON accounts(kind) WHERE kind='admin';
"""
sessions = {}
failures = {}
lock = threading.Lock()
TTL = 1800

@dataclass
class Account:
    uid: str
    login_id: str
    kind: str
    vault: object
    expires: float = 0

def create_account(name, login_id, password, *, administrator=False, manager=False):
    if not all(isinstance(v,str) for v in (name,login_id,password)):
        raise ValueError("Complete all fields.")
    name,login_id=name.strip(),login_id.strip().casefold()
    if not name or len(name)>80:
        raise ValueError("Enter your full name.")
    if not re.fullmatch(r"[a-z0-9][a-z0-9._/-]{1,47}",login_id):
        raise ValueError("Use 2–48 letters, digits, dots, underscores, slashes or hyphens. Start with a letter or digit.")
    if not 12<=len(password)<=256 or not password.strip() or password.casefold()==login_id:
        raise ValueError("Use a unique password of 12 to 256 characters.")
    uid=("manager:" if manager else "")+secrets.token_hex(16)
    hashed=make_password(password)
    try:
        with transaction.atomic(),connection.cursor() as c:
            c.execute("INSERT INTO accounts VALUES (%s,%s,%s,%s,%s)",
                      (uid,login_id,hashed,secrets.token_bytes(16),"admin" if administrator else "student"))
            if not administrator and not manager:
                c.execute("INSERT INTO students(id,name) VALUES(%s,%s)",(uid,name))
    except IntegrityError:
        raise ValueError("Account already exists. Sign in or choose another ID.")

def login(login_id,password,kind):
    if not isinstance(login_id,str) or not isinstance(password,str) or len(password)>256 or len(login_id)>320:
        raise ValueError("Check your ID and password.")
    login_id=login_id.strip().casefold()
    with lock:
        now=time.monotonic()
        for key in list(failures):
            if failures[key][1]<=now: del failures[key]
        count,until=failures.get(login_id,(0,now+60))
        if count>=5: raise ValueError("Too many attempts. Try again in one minute.")
        failures[login_id]=(count+1,until)
    with connection.cursor() as c:
        c.execute("SELECT uid,password_hash,salt,kind FROM accounts WHERE email=%s",(login_id,))
        row=c.fetchone()
    if not check_password(password,row[1] if row else None) or not row or row[3]!=kind:
        raise ValueError("Check the login type, ID and password.")
    vault=None
    if kind=="student":
        key=Scrypt(salt=bytes(row[2]),length=32,n=32768,r=8,p=1).derive(password.encode())
        vault=Fernet(base64.urlsafe_b64encode(key))
    token=secrets.token_urlsafe(32)
    with lock:
        failures.pop(login_id,None)
        sessions[token]=Account(row[0],login_id,kind,vault,time.monotonic()+TTL)
    return token

def session(token,logout=False):
    with lock:
        now=time.monotonic()
        for key in list(sessions):
            if sessions[key].expires<=now: del sessions[key]
        if logout: return sessions.pop(token,None)
        user=sessions.get(token)
        if user: user.expires=now+TTL
        return user

def encode(vault,content):
    return vault.encrypt(json.dumps(content).encode()).decode()

def decode(vault,content):
    return json.loads(vault.decrypt(content.encode()))

