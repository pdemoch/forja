"""Volatile loopback web sessions, backed by the existing local identity store."""
import hashlib
import hmac
import re
import secrets
import threading
import time
from collections import deque
from contextlib import closing
from local_access import Access,valid,ROLES
from normalizer import ConfigurationError

TOKEN=re.compile(r"[A-Za-z0-9_-]{43}",re.ASCII)

class HTTPError(Exception):
    def __init__(self,status,message):
        super().__init__(message)
        self.status=status

def fail(status,message):
    raise HTTPError(status,message)

def digest(token):
    return hashlib.sha256(token.encode("ascii")).hexdigest()

class Sessions:
    def __init__(self,path,companies,clock=time.monotonic,idle_seconds=900,absolute_seconds=28800):
        self.access=Access(path)
        self.companies=frozenset(companies)
        self.clock=clock
        self.idle=idle_seconds
        self.absolute=absolute_seconds
        self.rows={}
        self.attempts=deque()
        self.lock=threading.RLock()
    def expire(self,now):
        for key,row in list(self.rows.items()):
            if now-row["created"]>=self.absolute or now-row["seen"]>=self.idle:
                del self.rows[key]
    def attempt(self):
        with self.lock:
            now=self.clock()
            while self.attempts and now-self.attempts[0]>=60:
                self.attempts.popleft()
            if len(self.attempts)>=20:
                fail(429,"Limite temporário de autenticação. Tente novamente mais tarde.")
            self.attempts.append(now)
    def login(self,user,password,company):
        self.attempt()
        try:
            valid(user);valid(company)
            if company not in self.companies:
                raise ConfigurationError("Escopo inválido")
            actor=self.access.authenticate(user,password,company)
        except ConfigurationError:
            fail(401,"Credenciais ou empresa inválidas.")
        token=secrets.token_urlsafe(32)
        csrf=secrets.token_urlsafe(32)
        now=self.clock()
        with self.lock:
            self.expire(now)
            # One session per user/company, replace on login.
            for k,row in list(self.rows.items()):
                if row["actor"]["user"]==user and row["actor"]["company"]==company:
                    del self.rows[k]
            if len(self.rows)>=256:
                fail(503,"Limite de sessões atingido.")
            self.rows[digest(token)]={"actor":actor,"csrf":csrf,"created":now,"seen":now}
        return token,{**actor,"csrf":csrf}
    def get(self,token,csrf=None,post=False):
        if not isinstance(token,str) or TOKEN.fullmatch(token) is None:
            fail(401,"Sessão necessária.")
        key=digest(token)
        with self.lock:
            now=self.clock()
            self.expire(now)
            row=self.rows.get(key)
            if row is None:
                fail(401,"Sessão expirada ou inválida.")
            if post and (not isinstance(csrf,str) or not csrf.isascii() or not hmac.compare_digest(csrf,row["csrf"])):
                fail(403,"Verificação CSRF inválida.")
            a=row["actor"]
            with closing(self.access.connect()) as db:
                grant=db.execute("SELECT u.enabled,g.role FROM users u JOIN grants g ON u.id=g.user WHERE u.id=? AND g.company=?",(a["user"],a["company"])).fetchone()
            if grant is None or not grant[0] or grant[1]!=a["role"] or grant[1] not in ROLES:
                del self.rows[key]
                fail(401,"Permissão alterada. Entre novamente.")
            row["seen"]=now
            return {**a,"csrf":row["csrf"]}
    def revoke(self,token):
        if isinstance(token,str) and TOKEN.fullmatch(token):
            with self.lock:
                self.rows.pop(digest(token),None)
    def reauthenticate(self,actor,password):
        self.attempt()
        try:
            self.access.authenticate(actor["user"],password,actor["company"],{actor["role"]})
        except ConfigurationError:
            fail(401,"Reautenticação inválida.")
