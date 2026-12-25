"""Operator-run offline backup of a dedicated FORJA state directory.

No live snapshot, automatic overwrite, encryption or remote storage.
Stop all writers and protect copies with OS access controls.
"""
import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import stat
from contextlib import closing
from pathlib import Path
from datetime import datetime,timezone
from normalizer import require,ConfigurationError

MANIFEST="forja-backup-manifest.json"

def plain(path, directory=False):
    info=path.lstat()
    require(not stat.S_ISLNK(info.st_mode) and not getattr(info,"st_file_attributes",0)&0x400,
            "Links e pontos de redirecionamento não permitidos")
    require(stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode),
            "Tipo de arquivo não permitido")

def root(path):
    path=Path(path).absolute()
    plain(path,True)
    return path.resolve()

def scan(base, manifest=False):
    files={}; dirs=[]
    def visit(folder):
        for p in sorted(folder.iterdir(),key=lambda x:x.name):
            rel=p.relative_to(base).as_posix()
            if rel==MANIFEST:
                require(manifest,"Nome de manifesto reservado")
                plain(p)
                continue
            info=p.lstat()
            if stat.S_ISDIR(info.st_mode):
                plain(p,True)
                dirs.append(rel);visit(p)
            else:
                plain(p)
                require(not p.name.lower().endswith(("-wal","-shm","-journal")),"Banco com arquivo auxiliar: encerre todos os escritores")
                files[rel]=p
    visit(base)
    return sorted(dirs),files

def fingerprint(path):
    h=hashlib.sha256();size=0
    with path.open("rb") as fd:
        for block in iter(lambda:fd.read(1024*1024),b""):
            h.update(block);size+=len(block)
    return {"size":size,"sha256":h.hexdigest()}

def sqlite_check(path):
    if path.suffix.lower() not in (".sqlite",".db",".sqlite3"):
        return
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1",uri=True)) as db:
        require(db.execute("PRAGMA integrity_check").fetchall()==[("ok",)],"Banco SQLite inconsistente")

def snapshot(base,manifest=False,check_databases=True):
    dirs,files=scan(base,manifest)
    result={}
    for rel,p in files.items():
        if check_databases:
            sqlite_check(p)
        result[rel]=fingerprint(p)
    return {"directories":dirs,"files":result}

def destination(path,source):
    path=Path(path).absolute()
    require(path.parent.is_dir(),"Diretório pai do destino inexistente")
    resolved=path.resolve()
    require(resolved!=source and source not in resolved.parents and resolved not in source.parents,
            "Origem e destino não podem se sobrepor")
    require(not path.exists() and not path.is_symlink(),"Destino já existe; nunca sobrescrever")
    # mkdir is exclusive; cleanup is limited to a directory we created.
    path.mkdir(mode=0o700)
    return path.resolve()

def copy_tree(source,target,expected):
    for rel in expected["directories"]:
        (target/rel).mkdir(mode=0o700,parents=True,exist_ok=True)
    for rel in sorted(expected["files"]):
        src=source/rel
        plain(src)
        dest=target/rel
        with src.open("rb") as a,dest.open("xb") as b:
            shutil.copyfileobj(a,b,1024*1024)
        os.chmod(dest,0o600)

def backup(source,target,offline=False):
    require(offline is True,"Confirme parada de todos os processos que escrevem na origem")
    source=root(source)
    expected=snapshot(source)
    require(bool(expected["files"]),"Origem vazia")
    target=destination(target,source)
    try:
        copy_tree(source,target,expected)
        require(snapshot(target)==expected and snapshot(source)==expected,"Origem ou cópia alterada durante backup")
        doc={"format":1,"created_utc":datetime.now(timezone.utc).isoformat(),**expected}
        with (target/MANIFEST).open("x",encoding="utf-8") as fd:
            json.dump(doc,fd,ensure_ascii=False,sort_keys=True,indent=2)
        os.chmod(target/MANIFEST,0o600)
        return verify(target)
    except BaseException:
        shutil.rmtree(target)
        raise

def verify(source):
    source=root(source)
    manifest=source/MANIFEST
    plain(manifest)
    with manifest.open(encoding="utf-8") as fd:
        doc=json.load(fd)
    require(isinstance(doc,dict) and set(doc)=={"format","created_utc","directories","files"} and doc["format"]==1,
            "Manifesto inválido")
    actual=snapshot(source,True)
    require(actual=={"directories":doc["directories"],"files":doc["files"]},"Integridade do backup divergente")
    return doc

def restore(source,target):
    source=root(source)
    doc=verify(source)
    expected={"directories":doc["directories"],"files":doc["files"]}
    target=destination(target,source)
    try:
        copy_tree(source,target,expected)
        require(snapshot(target)==expected and verify(source)==doc,"Cópia restaurada ou backup alterado")
        return {"status":"restored_to_new_directory","files":len(expected["files"])}
    except BaseException:
        shutil.rmtree(target)
        raise

def main():
    p=argparse.ArgumentParser(description="FORJA | cópia offline e restauração em diretório novo")
    sub=p.add_subparsers(dest="action",required=True)
    a=sub.add_parser("backup");a.add_argument("source");a.add_argument("target");a.add_argument("--offline",action="store_true")
    a=sub.add_parser("verify");a.add_argument("source")
    a=sub.add_parser("restore");a.add_argument("source");a.add_argument("target")
    args=p.parse_args()
    try:
        if args.action=="backup":
            result=backup(args.source,args.target,args.offline)
            print("Backup verificado:",len(result["files"]),"arquivos.")
        elif args.action=="verify":
            print("Backup íntegro:",len(verify(args.source)["files"]),"arquivos.")
        else:
            print(restore(args.source,args.target))
    except (ConfigurationError,ValueError,OSError,sqlite3.Error) as exc:
        p.exit(2,"BLOQUEADO: "+str(exc)+"\n")

if __name__=="__main__":
    main()
