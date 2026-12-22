"""Local-only accounts. Imported only by the loopback launcher and tests."""
import base64
import json
import secrets
import threading
import time
from dataclasses import dataclass
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from django.contrib.auth.hashers import check_password, make_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, connection, transaction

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
    email: str
    kind: str
    vault: object
    expires: float = 0

def create_account(name, email, password, *, administrator=False):
    if not all(isinstance(v,str) for v in (name,email,password)):
        raise ValueError("Complete all fields.")
    name,email=name.strip(),email.strip().casefold()
    if not name or len(name)>80:
        raise ValueError("Enter your full name.")
    try:
        validate_email(email)
    except ValidationError:
        raise ValueError("Enter a valid email address.")
    if not 12<=len(password)<=256 or not password.strip() or password.casefold()==email:
        raise ValueError("Use a unique password of 12 to 256 characters.")
    uid=secrets.token_hex(16)
    hashed=make_password(password)
    try:
        with transaction.atomic(),connection.cursor() as c:
            c.execute("INSERT INTO accounts VALUES (%s,%s,%s,%s,%s)",
                      (uid,email,hashed,secrets.token_bytes(16),"admin" if administrator else "student"))
            if not administrator:
                c.execute("INSERT INTO students(id,name) VALUES(%s,%s)",(uid,name))
    except IntegrityError:
        raise ValueError("Account already exists. Sign in or choose another email.")

def login(email,password,kind):
    if not isinstance(email,str) or not isinstance(password,str) or len(password)>256 or len(email)>320:
        raise ValueError("Check your email and password.")
    email=email.strip().casefold()
    with lock:
        now=time.monotonic()
        for key in list(failures):
            if failures[key][1]<=now: del failures[key]
        count,until=failures.get(email,(0,now+60))
        if count>=5: raise ValueError("Too many attempts. Try again in one minute.")
        failures[email]=(count+1,until)
    with connection.cursor() as c:
        c.execute("SELECT uid,password_hash,salt,kind FROM accounts WHERE email=%s",(email,))
        row=c.fetchone()
    if not check_password(password,row[1] if row else None) or not row or row[3]!=kind:
        raise ValueError("Check the login type, email and password.")
    vault=None
    if kind=="student":
        key=Scrypt(salt=bytes(row[2]),length=32,n=32768,r=8,p=1).derive(password.encode())
        vault=Fernet(base64.urlsafe_b64encode(key))
    token=secrets.token_urlsafe(32)
    with lock:
        failures.pop(email,None)
        sessions[token]=Account(row[0],email,kind,vault,time.monotonic()+TTL)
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

