"""Local CLI authentication. OS administrators control this database.

No web sessions, remote identity, or security boundary against OS admins.
"""
import argparse
import getpass
import hashlib
import hmac
import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from datetime import datetime,timezone
from normalizer import require,ConfigurationError

ROLES={"viewer","planner","finance","admin"}
ID=re.compile(r"[A-Za-z0-9_.-]{1,80}",re.ASCII)

def valid(value):
    require(isinstance(value,str) and ID.fullmatch(value) is not None and value not in (".",".."),"Identificador inválido")
    return value

def derive(password,salt):
    return hashlib.scrypt(password.encode("utf-8"),salt=salt,n=2**14,r=8,p=1,dklen=32)

class Access:
    def __init__(self,path,create=False):
        self.path=Path(path).resolve()
        if create:
            require(not self.path.exists(),"Banco de acesso já existe")
            self.path.parent.mkdir(parents=True,exist_ok=True)
            fd=os.open(self.path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
            os.close(fd)
            with closing(self.connect()) as db,db:
                db.executescript("""
                CREATE TABLE users (id TEXT PRIMARY KEY, salt BLOB NOT NULL, verifier BLOB NOT NULL, enabled INTEGER NOT NULL);
                CREATE TABLE grants (user TEXT NOT NULL REFERENCES users(id), company TEXT NOT NULL, role TEXT NOT NULL, PRIMARY KEY(user,company));
                CREATE TABLE audit (id INTEGER PRIMARY KEY, time TEXT NOT NULL,user TEXT NOT NULL,company TEXT NOT NULL,action TEXT NOT NULL,status TEXT NOT NULL);
                """)
        require(self.path.is_file(),"Banco de acesso não encontrado")
    def connect(self):
        db=sqlite3.connect(self.path,timeout=10)
        db.execute("PRAGMA foreign_keys=ON")
        return db
    def add_user(self,user,password):
        valid(user)
        require(isinstance(password,str) and 12<=len(password)<=256,"Senha deve ter 12 a 256 caracteres")
        salt=os.urandom(16)
        verifier=derive(password,salt)
        with closing(self.connect()) as db,db:
            require(db.execute("SELECT 1 FROM users WHERE id=?",(user,)).fetchone() is None,"Usuário existente")
            db.execute("INSERT INTO users VALUES (?,?,?,1)",(user,salt,verifier))
    def grant(self,user,company,role):
        valid(user);valid(company)
        require(role in ROLES,"Papel inválido")
        with closing(self.connect()) as db,db:
            require(db.execute("SELECT 1 FROM users WHERE id=?",(user,)).fetchone() is not None,"Usuário desconhecido")
            db.execute("INSERT INTO grants VALUES (?,?,?) ON CONFLICT(user,company) DO UPDATE SET role=excluded.role",(user,company,role))
    def disable(self,user):
        valid(user)
        with closing(self.connect()) as db,db:
            require(db.execute("UPDATE users SET enabled=0 WHERE id=?",(user,)).rowcount==1,"Usuário desconhecido")
    def authenticate(self,user,password,company,roles=ROLES):
        valid(user);valid(company)
        require(isinstance(password,str) and len(password)<=256,"Credencial inválida")
        with closing(self.connect()) as db,db:
            row=db.execute("SELECT u.salt,u.verifier,u.enabled,g.role FROM users u LEFT JOIN grants g ON u.id=g.user AND g.company=? WHERE u.id=?",(company,user)).fetchone()
            salt=row[0] if row else bytes(16)
            expected=row[1] if row else bytes(32)
            match=hmac.compare_digest(derive(password,salt),expected)
            ok=bool(row and match and row[2] and row[3] in roles)
            db.execute("INSERT INTO audit(time,user,company,action,status) VALUES (?,?,?,?,?)",(datetime.now(timezone.utc).isoformat(),user,company,"authenticate","accepted" if ok else "denied"))
        require(ok,"Acesso negado")
        return {"user":user,"company":company,"role":row[3]}

def main():
    p=argparse.ArgumentParser(description="FORJA | administração local por operador autorizado do SO")
    p.add_argument("--banco",type=Path,required=True)
    sub=p.add_subparsers(dest="action",required=True)
    sub.add_parser("init")
    for action in ("user","grant","disable"):
        a=sub.add_parser(action)
        a.add_argument("user")
        if action=="grant":
            a.add_argument("company")
            a.add_argument("role",choices=sorted(ROLES))
    args=p.parse_args()
    try:
        a=Access(args.banco,create=args.action=="init")
        if args.action=="user":
            password=getpass.getpass("Senha: ")
            require(password==getpass.getpass("Repita: "),"Senhas divergentes")
            a.add_user(args.user,password)
        elif args.action=="grant":
            a.grant(args.user,args.company,args.role)
        elif args.action=="disable":
            a.disable(args.user)
        print("Operação local concluída.")
    except (ConfigurationError,ValueError,OSError,sqlite3.Error) as exc:
        p.exit(2,"BLOQUEADO: "+str(exc)+"\n")
if __name__=="__main__":
    main()
