"""One foreground validation run. Retain full logs; failures do not stop later checks."""
import argparse
import os
import json
import platform
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

ROOT=Path(__file__).resolve().parent

def commands(work,scale_pairs=500,model=None):
    jobs=[("regression",["-m","unittest","discover","-v"])]
    for file in ("lot_demo.py","yield_demo.py","procurement_demo.py"):
        for company in ("empresa_a","empresa_b"):
            jobs.append((file+"/"+company,[file,company]))
    jobs.append(("lot_tradeoff",["lot_tradeoff.py","demo"]))
    for file in ("industrial_integrated.py","service_demo.py","unit_demo.py","transfer_demo.py","economic_demo.py",
                 "lot_cost_demo.py","manufacturing_cost_demo.py","document_finance_demo.py","fiscal_demo.py","fiscal_sources_demo.py","acquisition_demo.py","industrial_loss_demo.py",
                 "resource_demo.py","stress_demo.py","quality_recovery_demo.py","recovery_finance_demo.py","demand_forecast_demo.py"):
        jobs.append((file,[file,"all"]))
    jobs.append(("dynamic_safety",["dynamic_safety_demo.py"]))
    jobs.append(("planning_risk",["planning_risk_demo.py"]))
    jobs.append(("master_preview",["master_preview_demo.py"]))
    jobs.extend([("cash_zero",["economic_demo.py","empresa_a","--caixa","0"]),
                 ("benefits",["benefits.py","demo"]),
                 ("branches",["branch_demo.py"]),
                 ("branch_finance",["branch_finance_demo.py"]),
                 ("decision_registry",["decision_registry_demo.py"]),
                 ("sx3_catalog",["sx3_demo.py"]),
                 ("service_api",["web_service_demo.py"]),
                 ("scale",["scale_demo.py","all","--pares",str(scale_pairs)]),
                 ("sync",["synchronization.py","demo","empresa_a","--raiz",str(work)]),
                 ("active",["active_workspace.py","empresa_a","--raiz",str(work)]),
                 ("oracle_deterministic",["oracle_local.py","empresa_a","estoque e compras MP-RES","--demo"]),
                 ("orchestrator_deterministic",["orchestrator.py","empresa_a","estoque e compras MP-RES","--demo"])])
    if model:
        jobs.append(("orchestrator_real_model",["orchestrator.py","empresa_a","estoque e compras MP-RES","--demo","--modelo",model,"--exigir-modelo"]))
        jobs.append(("oracle_real_model",["oracle_local.py","empresa_a","estoque e compras MP-RES","--demo","--modelo",model,"--exigir-modelo"]))
    return jobs

def provenance():
    def git(*args):
        try:
            p=subprocess.run(["git",*args],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                             text=True,encoding="utf-8",errors="replace",timeout=15,check=False)
            return p.stdout.strip() if p.returncode==0 else None
        except (OSError,subprocess.TimeoutExpired):
            return None
    commit=git("rev-parse","HEAD")
    status=git("status","--porcelain","--untracked-files=normal")
    from synchronization import engine_hash
    return {"git_commit":commit,"git_clean":None if status is None else not bool(status),
            "engine_sha256":engine_hash(),"python":platform.python_version(),"platform":platform.system()}

def execute(jobs,log):
    env={**os.environ,"PYTHONUTF8":"1","PYTHONIOENCODING":"utf-8","PYTHONDONTWRITEBYTECODE":"1"}
    rows=[]
    for name,args in jobs:
        command=[sys.executable,"-B",*args]
        print("Executando:",name,flush=True)
        log.write("\n"+"="*72+"\n"+name+" | "+repr(command)+"\n")
        log.flush()
        t=time.perf_counter()
        try:
            proc=subprocess.run(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,env=env,check=False)
            status=proc.returncode
        except OSError as exc:
            log.write("Falha ao iniciar: "+str(exc)+"\n")
            status=127
        duration=round(time.perf_counter()-t,3)
        rows.append({"name":name,"returncode":status,"seconds":duration})
        log.write("\nRESULTADO "+repr(rows[-1])+"\n")
        log.flush()
        print("OK" if status==0 else "FALHOU",name,"|",duration,"s",flush=True)
    return rows

def main():
    p=argparse.ArgumentParser(description="FORJA | validação acumulada em primeiro plano")
    p.add_argument("--log",type=Path,default=None,help="Novo arquivo; nunca sobrescreve")
    p.add_argument("--escala-pares",type=int,default=500)
    p.add_argument("--modelo",help="Opcional: testar Ollama real; fallback conta como falha")
    args=p.parse_args()
    if not 1<=args.escala_pares<=2500:
        p.error("Escala deve ter 1 a 2500 pares")
    log_path=args.log or Path(tempfile.gettempdir())/("forja-validacao-"+datetime.now().strftime("%Y%m%d-%H%M%S-%f")+".log")
    try:
        with tempfile.TemporaryDirectory(prefix="forja-validation-") as tmp,log_path.open("x",encoding="utf-8",newline="\n") as log:
            print("LOG:",log_path.resolve(),flush=True)
            before=provenance()
            log.write("PROVENIENCIA INICIAL "+json.dumps(before,sort_keys=True)+"\n")
            log.flush()
            rows=execute(commands(Path(tmp)/"registry",args.escala_pares,args.modelo),log)
            after=provenance()
            log.write("\nPROVENIENCIA FINAL "+json.dumps(after,sort_keys=True)+"\n")
            consistent=before==after and before["git_commit"] is not None and before["git_clean"] is True
            log.write("CORTE DE CODIGO VERIFICADO: "+str(consistent)+"\n")
            if not consistent:
                print("AVISO: commit/árvore não comprovados ou alterados; resultados não qualificam um SHA limpo.")
            failed=[r for r in rows if r["returncode"]!=0]
            line=f"{len(rows)-len(failed)}/{len(rows)} etapas passaram; falhas: "+", ".join(r["name"] for r in failed)
            log.write("\n"+line+"\n")
            print(line)
            print("LOG COMPLETO:",log_path.resolve())
            return 1 if failed else 0
    except OSError as exc:
        p.exit(2,"Falha no arquivo de log: "+str(exc)+"\n")
if __name__=="__main__":
    raise SystemExit(main())
