"""Bounded, read-only specialist orchestration with a deterministic evidence board.

One optional LLM selection call, never tool execution or generated SQL.
The authenticated application boundary is the CLI, not this Python function.
"""
import argparse
import getpass
import json
import sqlite3
import tempfile
from pathlib import Path
from contextlib import closing
from datetime import datetime,timezone
from decimal import Decimal

from normalizer import require,ConfigurationError
from pipeline import complete
from oracle_local import SCREENS,TOPICS,tokens,collect,retrieve,select,request_local
from synchronization import sha,canonical
from connectors import read_json

ZERO=Decimal(0)
ROLES={"viewer","planner","finance","admin"}
EXTRA={"commercial":"comercial cliente clientes compromisso compromissos atendimento prazo shelf pedido firme",
       "quality":"qualidade quarentena refugo retrabalho validade lote fefo",
       "risk":"risco estresse choque incerteza interrupcao resiliencia",
       "dictionary":"sx3 dicionario metadados x3_context x3_campo",
       "demand":"forecast previsao demanda wmape bias fva",
       "lead_risk":"variabilidade lead prazo fornecedor probabilidade"}
SPECIALISTS=tuple(TOPICS)+tuple(EXTRA)+("knowledge",)
MAX_TASKS=10
MAX_PER_TASK=5

def route(question):
    q=tokens(question)
    tasks=[k for k,v in {**TOPICS,**EXTRA}.items() if q&tokens(v)]
    # A question about an exact field should reach the mapping specialist
    # even if the user has not said "tabela" or "campo".
    import re
    if any(re.fullmatch(r"[a-z][a-z0-9]{1,4}_[a-z0-9_]+",x) for x in q) and "mapping" not in tasks:
        tasks.append("mapping")
    if retrieve(question,1):
        tasks.append("knowledge")
    return tasks[:MAX_TASKS]

def run(data,version,scenario,question,role,sku=None,tasks=None,finance_raw=None,dictionary_raw=None,stress_raw=None,model=None,requester=request_local,forecast_raw=None,lead_raw=None,weighted_stress=None):
    require(complete(data) and scenario in SCREENS,"Pipeline/cenário indisponível")
    require(role in ROLES,"Papel inválido")
    require(isinstance(version,str) and 1<=len(version)<=128,"Versão inválida")
    require(isinstance(question,str) and 1<=len(question.strip())<=500,"Pergunta inválida")
    selected=route(question) if tasks is None else tasks
    require(isinstance(selected,list) and len(selected)<=MAX_TASKS and all(isinstance(k,str) and k in SPECIALISTS for k in selected) and len(set(selected))==len(selected),"Plano de especialistas inválido")
    # Resolve SKU once, preserving the legacy ambiguity and existence checks.
    sku=collect(data,scenario,question,sku,topic_override=[],include_knowledge=False)["sku"]
    s=data["snapshot"]
    sc=data["analysis"]["screens"][scenario]
    unit=lambda k:s["data"]["products"][k]["unit"]
    finance_allowed=role in ("finance","admin")
    metadata_allowed=role=="admin"
    require(finance_raw is None or finance_allowed,"Papel sem acesso financeiro")
    require(dictionary_raw is None or metadata_allowed,"Papel sem acesso ao dicionário")
    agents=[]
    evidence=[]
    def agent(key):
        result={"specialist":key,"status":"calculated","facts":[],"warnings":[]}
        def add(value,source):
            if len(result["facts"])<MAX_PER_TASK:
                row={"id":"F"+str(len(evidence)+1),"topic":key,"text":value,"source":source}
                result["facts"].append(row)
                evidence.append(row)
        def warn(status,message):
            result["status"]=status
            result["warnings"].append(message)
        if key in TOPICS:
            if key=="financial" and not finance_allowed:
                warn("denied","Papel sem acesso a parâmetros e valores financeiros.")
            elif key=="mapping" and not metadata_allowed:
                warn("denied","Mapeamento físico restrito ao administrador.")
            elif key=="financial" and finance_raw is None:
                warn("missing_inputs","Premissas financeiras não fornecidas; nenhum valor inferido.")
            else:
                report=None
                if key=="financial":
                    from financial import evaluate_financial
                    report=evaluate_financial(data,finance_raw)
                result0=collect(data,scenario,question,sku,report,[key],False)
                for row in result0["facts"]:
                    add(row["text"],row["source"])
        elif key=="commercial":
            service=sc.get("commercial_service")
            if service is None:
                warn("missing_inputs","Política de atendimento por item não configurada.")
            else:
                violations=[x for x in service["mandatory_violations"] if sku is None or x["sku"]==sku]
                pending=service["mandatory_pending_beyond_horizon"]
                add(f"Gate comercial global: {'elegível' if service['eligible'] else 'inelegível'}; {len(service['mandatory_violations'])} violações obrigatórias e {len(pending)} compromissos não avaliados no horizonte.","capacity/commercial_service")
                for x in violations[:3]:
                    add(f"{x['id']}: falta no prazo {x['deadline']}: {x['quantity']} {unit(x['sku'])}.","capacity/commercial_service/"+x["id"])
                if not service["eligible"]:
                    result["warnings"].append("Cenário global inelegível pelo compromisso comercial; não aprovar por sugestão de IA.")
        elif key=="quality":
            events=sc.get("lot_events")
            if events is None:
                warn("missing_inputs","Controle de lotes não configurado; vencimento não calculado.")
            else:
                codes=[k for k in sorted(events) if sku is None or k==sku]
                if not codes:
                    warn("missing_inputs","SKU sem trilha de lote neste cenário.")
                for k in codes[:MAX_PER_TASK]:
                    expired=sum((x["quantity"] for x in events[k] if x["type"]=="expiry"),ZERO)
                    add(f"{k}: vencimento projetado {expired} {unit(k)}; quantidade em lotes não equivale a perda realizada.","capacity/lot_events/"+k)
        elif key=="risk":
            if stress_raw is None:
                warn("missing_inputs","Hipóteses de estresse não fornecidas; nenhuma probabilidade estimada.")
            else:
                from stress_testing import evaluate
                report=evaluate(data,stress_raw)
                row=report["worst"][scenario]
                add(f"{len(report['cases'])} choques explícitos; sem piora em todos: {row['no_worse_in_all']}; {len(row['lost_passing_orders'])} OPs antes viáveis perdidas em algum choque.","stress/worst/"+scenario)
                codes=[k for k in sorted(row["worst_end_backlog"]) if (sku is None and row["worst_end_backlog"][k]) or k==sku]
                for k in codes[:3]:
                    add(f"{k}: pior atraso final {row['worst_end_backlog'][k]} {unit(k)}; extremos por SKU podem vir de choques diferentes.","stress/worst/"+scenario+"/"+k)
                result["warnings"].append("Estresse determinístico, sem probabilidade, reotimização ou caixa sob choque.")
        elif key=="demand":
            if forecast_raw is None:
                warn("missing_inputs","Histórico de demanda irrestrita não fornecido.")
            else:
                from demand_forecast import evaluate
                report=evaluate(s,forecast_raw)
                for k,x in sorted(report["items"].items()):
                    if sku is None or sku==k:
                        add(f"{k}: modelo {x['selected_method']}; WMAPE holdout {x['holdout']['wmape']}; BIAS {x['holdout']['bias']}; FVA pp {x['fva_wmape_pp']}.","forecast/holdout/"+k)
                result["warnings"].append("Previsão proposta, não publicada; FVA contra naive, não contra plano comercial.")
        elif key=="lead_risk":
            if lead_raw is None and weighted_stress is None:
                warn("missing_inputs","Coorte de prazos ou pesos de estresse não fornecidos.")
            if lead_raw is not None:
                from supply_uncertainty import lead_times
                report=lead_times(s,lead_raw)
                for x in report["groups"][:MAX_PER_TASK]:
                    if sku is None or sku==x["sku"]:
                        add(f"{x['sku']}: {x['sample_count']} recebimentos; média {x['mean_days']} dias; P90 {x['p90_transit_days']}; frequência observada de atraso {x['observed_late_fraction']}.","lead/cohort/"+x["sku"])
            if weighted_stress is not None:
                from supply_uncertainty import weighted_risk
                require(stress_raw is not None,"Estresse não fornecido")
                report=weighted_risk(data,stress_raw,weighted_stress)
                for k,x in sorted(report["scenarios"][scenario]["by_sku"].items()):
                    if sku==k or (sku is None and x["probability_end_backlog"]):
                        add(f"{k}: risco condicional de atraso final {x['probability_end_backlog']}; saldo esperado {x['expected_end_backlog']} {unit(k)}.","weighted_stress/"+scenario+"/"+k)
                result["warnings"].append("Pesos hipotéticos fornecidos, não probabilidade calibrada.")
        elif key=="dictionary":
            if not metadata_allowed:
                warn("denied","Dicionário da instalação restrito ao administrador.")
            elif dictionary_raw is None:
                warn("missing_inputs","Extrato SX3 da versão não fornecido.")
            else:
                from sx3_catalog import audit
                out=audit(data,dictionary_raw,version)
                result["fingerprint"]=out["fingerprint"]
                add(f"SX3: {out['dictionary_fields']} campos no extrato; {out['required_fields']} requeridos; cobertura de metadados: {out['mapping_metadata_covered']}.","sx3/"+out["fingerprint"])
                q=tokens(question)
                for x in [x for x in out["records"] if x["alias"].lower() in q or x["logical_field"].lower() in q or (x["metadata"] and x["metadata"]["field"].lower() in q)][:4]:
                    meta=x["metadata"]
                    description="" if meta is None else f"; tipo {meta['type']}, tamanho {meta['length']}, contexto {meta['context']}"
                    add(f"{x['alias']}.{x['logical_field']}: {x['status']}{description}.","sx3/"+out["fingerprint"]+"/"+x["alias"]+"/"+x["logical_field"])
                result["warnings"].append("Cobertura SX3 não comprova semântica nem existência física.")
        elif key=="knowledge":
            for x in retrieve(question,MAX_PER_TASK):
                add(x["title"]+": "+x["body"],x["source"])
        if not result["facts"] and result["status"]=="calculated":
            warn("no_evidence","Nenhuma evidência encontrada no escopo.")
        return result
    for key in selected:
        # Inputs that fail validation must not be passed to the model as
        # fabricated evidence. Return a bounded, safe error status instead.
        try:
            agents.append(agent(key))
        except (ConfigurationError,ValueError,KeyError,TypeError,ArithmeticError) as exc:
            evidence=[x for x in evidence if x["topic"]!=key]
            agents.append({"specialist":key,"status":"blocked","facts":[],"warnings":["Entrada ou trilha inválida; revisar dados no motor especialista."],"error_type":type(exc).__name__})
    # IDs must remain unique even after an agent rolls back partial evidence.
    evidence=[]
    for a in agents:
        for x in a["facts"]:
            x["id"]="F"+str(len(evidence)+1)
            evidence.append(x)
    # Round-robin ensures each specialist has a chance in the model context.
    pool=[a["facts"][i] for i in range(MAX_PER_TASK) for a in agents if len(a["facts"])>i][:16]
    ids,metrics=select(question,pool,model,requester)
    by_id={x["id"]:x for x in pool}
    return {"company":s["company_id"],"version":version,"as_of":s["snapshot_date"],"profile_hash":s["profile_hash"],
            "scenario":scenario,"sku":sku,"topics":selected,"agents":agents,"highlights":[by_id[k] for k in ids],"metrics":metrics,
            "evidence_sha256":sha({"agents":agents,"version":version,"scenario":scenario,"sku":sku}),
            "limitations":["Especialistas executados em sequência, sem autonomia, SQL livre ou escrita ERP.",
                           "O modelo destaca IDs; o painel completo e todos os avisos permanecem visíveis. Não autoriza decisão.",
                           "Consultas limitadas à versão, parâmetros fornecidos e catálogo inicial; nenhuma cobertura universal."]}

class RunLog:
    """Local scoped usage ledger, no raw question, password or fact text."""
    def __init__(self,path):
        self.path=Path(path)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("CREATE TABLE IF NOT EXISTS runs(id INTEGER PRIMARY KEY,time TEXT,user TEXT,company TEXT,version TEXT,sku TEXT,scenario TEXT,agents TEXT,evidence_sha256 TEXT,metrics TEXT)")
    def record(self,actor,result):
        require(actor["company"]==result["company"],"Telemetria de outro escopo")
        states={x["specialist"]:x["status"] for x in result["agents"]}
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("INSERT INTO runs(time,user,company,version,sku,scenario,agents,evidence_sha256,metrics) VALUES(?,?,?,?,?,?,?,?,?)",
                       (datetime.now(timezone.utc).isoformat(),actor["user"],actor["company"],result["version"],result["sku"],result["scenario"],canonical(states),result["evidence_sha256"],canonical(result["metrics"])))

def show(r):
    print("FORJA | ORQUESTRAÇÃO |",r["company"],r["version"],r["scenario"])
    if not r["agents"]:
        print("Nenhum especialista reconhecido; informe o assunto.")
    for a in r["agents"]:
        print("\n",a["specialist"],"|",a["status"])
        for msg in a["warnings"]:
            print(" AVISO:",msg)
        for x in a["facts"]:
            print(" ",x["id"],x["text"],"[",x["source"],"]")
    print("DESTAQUES:",[x["id"] for x in r["highlights"]],"|",r["metrics"])
    print("EVIDÊNCIAS:",r["evidence_sha256"])
    for x in r["limitations"]:
        print("-",x)

def main():
    p=argparse.ArgumentParser(description="FORJA | orquestração de especialistas")
    p.add_argument("company");p.add_argument("question")
    p.add_argument("--cenario",choices=SCREENS,default="negotiation_and_residual_new")
    p.add_argument("--sku");p.add_argument("--especialistas",nargs="+",choices=SPECIALISTS)
    p.add_argument("--demo",action="store_true")
    p.add_argument("--raiz",type=Path);p.add_argument("--acessos",type=Path);p.add_argument("--usuario")
    p.add_argument("--financeiro",type=Path);p.add_argument("--sx3",type=Path);p.add_argument("--estresse",type=Path)
    p.add_argument("--modelo");p.add_argument("--exigir-modelo",action="store_true")
    p.add_argument("--telemetria",type=Path)
    a=p.parse_args()
    try:
        require(not a.exigir_modelo or a.modelo is not None,"Informe o modelo local")
        if a.demo:
            require(a.company in ("empresa_a","empresa_b") and not any((a.raiz,a.acessos,a.usuario,a.financeiro,a.sx3,a.estresse,a.telemetria)),"Modo demo isolado")
            from sx3_demo import build_demo
            from financial import demo_inputs
            with tempfile.TemporaryDirectory() as tmp:
                data,raw=build_demo(a.company,Path(tmp)/"fixture.sqlite")
                result=run(data,"demo",a.cenario,a.question,"admin",a.sku,a.especialistas,demo_inputs(a.company),raw,model=a.modelo)
        else:
            require(a.raiz is not None and a.acessos is not None and a.usuario is not None,"Modo ativo exige autenticação")
            from local_access import Access
            from active_workspace import load
            actor=Access(a.acessos).authenticate(a.usuario,getpass.getpass("Senha: "),a.company)
            require(a.financeiro is None or actor["role"] in ("finance","admin"),"Papel sem acesso financeiro")
            require(a.sx3 is None or actor["role"]=="admin","Papel sem acesso ao SX3")
            w=load(a.raiz,a.company)
            result=run(w["data"],w["version"],a.cenario,a.question,actor["role"],a.sku,a.especialistas,
                       read_json(a.financeiro) if a.financeiro else None,read_json(a.sx3) if a.sx3 else None,
                       read_json(a.estresse) if a.estresse else None,a.modelo)
            if a.telemetria:
                RunLog(a.telemetria).record(actor,result)
        show(result)
        require(not a.exigir_modelo or result["metrics"]["status"]=="local_selection","Modelo local não validado")
    except (ConfigurationError,ValueError,KeyError,TypeError,OSError,sqlite3.Error) as exc:
        p.exit(2,"BLOQUEADO: "+str(exc)+"\n")
if __name__=="__main__":
    main()
