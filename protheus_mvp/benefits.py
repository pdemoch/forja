"""Local, audited benefit register; no ERP writes or automatic accounting proof."""
import argparse
import json
import sqlite3
import tempfile
from contextlib import closing
from datetime import date,datetime,timezone
from decimal import Decimal
from pathlib import Path
from normalizer import ConfigurationError,require,qty,text
from financial import money

ZERO=Decimal(0)
CENT=Decimal(".01")
# Only comparable, net incremental earnings categories enter ROI.
ROI_KINDS={"cost_reduction","incremental_contribution"}
KINDS=ROI_KINDS|{"purchase_commitment","revenue_exposure","margin_exposure","inventory_exposure","cash_recovery","capital_opportunity"}
STATES=("identified","approved","executed","verified","rejected")
TRANSITIONS={"identified":{"approved","rejected"},"approved":{"executed","rejected"},"executed":{"verified"}}

def stamp():
    return datetime.now(timezone.utc).isoformat()

def iso(value):
    return date.fromisoformat(value).isoformat()

def amount(value,label):
    n=qty(value,label)
    require(n==n.quantize(CENT),label+": use centavos de BRL")
    return n

def nonempty(value,label):
    return text(value,label).strip()

def canonical(obj):
    return json.dumps(obj,sort_keys=True,ensure_ascii=False,default=str)

def scenario_opportunities(report):
    """Read-only candidate list. Exposures are explicitly excluded from ROI."""
    c=report["comparison"]
    mapping=(("new_purchase_avoidance_vs_buy_only","purchase_commitment","Novas compras evitáveis"),
             ("revenue_risk_reduction_vs_confirmed","revenue_exposure","Receita em risco reduzida"),
             ("margin_risk_reduction_vs_confirmed","margin_exposure","Margem em risco reduzida"))
    rows=[{"metric":k,"kind":kind,"label":label,"estimate":c[k],"roi_eligible":False} for k,kind,label in mapping if c[k] is not None and c[k]>ZERO]
    if c["average_stock_change_vs_buy_only"] is not None and c["average_stock_change_vs_buy_only"]<ZERO:
        rows.append({"metric":"average_stock_change_vs_buy_only","kind":"inventory_exposure","label":"Redução de estoque médio","estimate":-c["average_stock_change_vs_buy_only"],"roi_eligible":False})
    adv=report.get("advanced")
    if adv:
        v=adv["reductions_vs_buy_only"]["capital_cost"]
        if v is not None and v>ZERO:
            rows.append({"metric":"capital_cost","kind":"capital_opportunity","label":"Custo de oportunidade reduzido","estimate":v,"roi_eligible":False})
    return rows

class Ledger:
    def __init__(self,path,company,synthetic=False):
        self.path=Path(path)
        self.company=nonempty(company,"Empresa")
        require(type(synthetic) is bool,"Ambiente inválido")
        self.synthetic=int(synthetic)
        with closing(self.connect()) as db,db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS opportunity(
              company TEXT NOT NULL, synthetic INTEGER NOT NULL, id TEXT NOT NULL,
              scope TEXT NOT NULL, kind TEXT NOT NULL, payload TEXT NOT NULL,
              state TEXT NOT NULL, PRIMARY KEY(company,synthetic,id),
              UNIQUE(company,synthetic,scope));
            CREATE TABLE IF NOT EXISTS events(
              seq INTEGER PRIMARY KEY, company TEXT NOT NULL, synthetic INTEGER NOT NULL,
              opportunity_id TEXT NOT NULL, state TEXT NOT NULL, actor TEXT NOT NULL,
              event_date TEXT NOT NULL, recorded_at TEXT NOT NULL, payload TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS evidence(
              company TEXT NOT NULL, synthetic INTEGER NOT NULL, reference TEXT NOT NULL,
              owner TEXT NOT NULL, PRIMARY KEY(company,synthetic,reference));
            CREATE TABLE IF NOT EXISTS investment(
              company TEXT NOT NULL, synthetic INTEGER NOT NULL, id TEXT NOT NULL,
              cost_date TEXT NOT NULL, amount TEXT NOT NULL, payload TEXT NOT NULL,
              PRIMARY KEY(company,synthetic,id));
            """)
    def connect(self):
        return sqlite3.connect(self.path,timeout=30)
    def event(self,db,key,state,actor,event_date,payload):
        db.execute("INSERT INTO events(company,synthetic,opportunity_id,state,actor,event_date,recorded_at,payload) VALUES (?,?,?,?,?,?,?,?)",
                   (self.company,self.synthetic,key,state,actor,event_date,stamp(),canonical(payload)))
    def claim(self,db,reference,owner):
        reference=nonempty(reference,"Documento de comprovação")
        require(db.execute("SELECT 1 FROM evidence WHERE company=? AND synthetic=? AND reference=?",(self.company,self.synthetic,reference)).fetchone() is None,"Documento já utilizado: "+reference)
        db.execute("INSERT INTO evidence VALUES (?,?,?,?)",(self.company,self.synthetic,reference,owner))
    def register(self,row):
        key=nonempty(row["id"],"Oportunidade")
        scope=nonempty(row["scope"],"Escopo econômico exclusivo")
        kind=row["kind"]
        require(kind in KINDS,"Tipo de impacto inválido")
        when=iso(row["identified_date"])
        start,end=iso(row["period_start"]),iso(row["period_end"])
        require(when<=end and start<=end,"Período de mensuração inválido")
        actor=nonempty(row["actor"],"Responsável")
        payload={"id":key,"scope":scope,"kind":kind,"estimate":str(amount(row["estimate"],"Estimativa")),
                 "identified_date":when,"period_start":start,"period_end":end,"actor":actor,
                 "baseline_ref":nonempty(row["baseline_ref"],"Referência congelada do cenário-base"),
                 "action_ref":nonempty(row["action_ref"],"Referência da ação"),
                 "method":nonempty(row["method"],"Método e fronteira da mensuração")}
        with closing(self.connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            require(db.execute("SELECT 1 FROM opportunity WHERE company=? AND synthetic=? AND (id=? OR scope=?)",(self.company,self.synthetic,key,scope)).fetchone() is None,"Oportunidade ou escopo já registrado")
            db.execute("INSERT INTO opportunity VALUES (?,?,?,?,?,?,?)",(self.company,self.synthetic,key,scope,kind,canonical(payload),"identified"))
            self.event(db,key,"identified",actor,when,payload)
        return key
    def transition(self,key,target,row):
        actor=nonempty(row["actor"],"Responsável pela etapa")
        when=iso(row["event_date"])
        ref=nonempty(row["reference"],"Referência da etapa")
        with closing(self.connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            record=db.execute("SELECT kind,payload,state FROM opportunity WHERE company=? AND synthetic=? AND id=?",(self.company,self.synthetic,key)).fetchone()
            require(record is not None,"Oportunidade inexistente")
            kind,raw,state=record
            original=json.loads(raw)
            require(target in TRANSITIONS.get(state,set()),"Transição não permitida: "+state+" -> "+target)
            prior=db.execute("SELECT state,actor,event_date FROM events WHERE company=? AND synthetic=? AND opportunity_id=? ORDER BY seq",(self.company,self.synthetic,key)).fetchall()
            require(when>=prior[-1][2],"Data anterior à etapa anterior")
            payload={"reference":ref}
            if target=="approved":
                require(actor.casefold()!=original["actor"].casefold(),"Aprovação exige responsável diferente do proponente")
                payload["approved_estimate"]=str(amount(row["approved_estimate"],"Estimativa aprovada"))
            elif target=="verified":
                require(actor.casefold() not in {original["actor"].casefold(),prior[-1][1].casefold()},"Validação exige responsável distinto do proponente e executor")
                require(when>=original["period_end"],"Mensuração deve ocorrer após fechamento do período")
                require(row.get("comparable_scope") is True and row.get("no_overlap") is True,"Conciliação de escopo e ausência de dupla contagem obrigatórias")
                # Cost or contribution comparison is comparable and net of
                # incremental action costs. Other categories are non-ROI.
                baseline=amount(row["baseline_amount"],"Valor base conciliado")
                actual=amount(row["actual_amount"],"Valor efetivo conciliado")
                action_cost=amount(row["action_cost"],"Custo incremental da ação")
                direction=row["direction"]
                require(direction in ("increase","decrease"),"Direção de benefício inválida")
                if kind=="cost_reduction":
                    require(direction=="decrease","Redução de custo requer base menos realizado")
                if kind=="incremental_contribution":
                    require(direction=="increase","Margem incremental requer realizado menos base")
                evidence=nonempty(row["evidence"],"Evidência financeira única")
                self.claim(db,evidence,key)
                net=(baseline-actual if direction=="decrease" else actual-baseline)-action_cost
                payload.update(baseline_amount=str(baseline),actual_amount=str(actual),action_cost=str(action_cost),
                               direction=direction,evidence=evidence,net=str(net),comparable_scope=True,no_overlap=True,
                               reconciliation=nonempty(row["reconciliation"],"Memória de cálculo e conciliação"))
            self.event(db,key,target,actor,when,payload)
            db.execute("UPDATE opportunity SET state=? WHERE company=? AND synthetic=? AND id=?",(target,self.company,self.synthetic,key))
    def record_investment(self,row):
        key=nonempty(row["id"],"Custo do programa")
        when=iso(row["date"])
        cost=amount(row["amount"],"Custo do programa")
        require(cost>ZERO,"Custo deve ser positivo")
        evidence=nonempty(row["evidence"],"Documento do custo")
        payload={"actor":nonempty(row["actor"],"Responsável financeiro"),"evidence":evidence,
                 "description":nonempty(row["description"],"Natureza do custo do programa")}
        with closing(self.connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            require(db.execute("SELECT 1 FROM investment WHERE company=? AND synthetic=? AND id=?",(self.company,self.synthetic,key)).fetchone() is None,"Custo já registrado")
            self.claim(db,evidence,"investment/"+key)
            db.execute("INSERT INTO investment VALUES (?,?,?,?,?,?)",(self.company,self.synthetic,key,when,str(cost),canonical(payload)))
    def report(self,start,end,costs_complete=False):
        start,end=iso(start),iso(end)
        require(start<=end,"Período de relatório inválido")
        require(type(costs_complete) is bool,"Conciliação de custos inválida")
        # A single consistent read across opportunities, events and costs.
        with closing(self.connect()) as db:
            db.execute("BEGIN")
            rows=db.execute("SELECT id,kind,payload,state FROM opportunity WHERE company=? AND synthetic=? ORDER BY id",(self.company,self.synthetic)).fetchall()
            events=db.execute("SELECT opportunity_id,state,actor,event_date,recorded_at,payload FROM events WHERE company=? AND synthetic=? ORDER BY seq",(self.company,self.synthetic)).fetchall()
            costs=db.execute("SELECT id,cost_date,amount,payload FROM investment WHERE company=? AND synthetic=? AND cost_date BETWEEN ? AND ? ORDER BY cost_date,id",(self.company,self.synthetic,start,end)).fetchall()
        audit={}
        for key,state,actor,when,recorded,payload in events:
            audit.setdefault(key,[]).append({"state":state,"actor":actor,"event_date":when,"recorded_at":recorded,**json.loads(payload)})
        details=[]
        total=ZERO
        verified=0
        by_kind={}
        for key,kind,payload,state in rows:
            o=json.loads(payload)
            if o["period_end"]<start or o["period_start"]>end:
                continue
            history=audit[key]
            # Report as of end; future business-dated transitions not counted.
            visible=[x for x in history if x["event_date"]<=end]
            if not visible:
                continue
            state=visible[-1]["state"]
            approval=next((x for x in visible if x["state"]=="approved"),None)
            # Realization attributed to measurement closing period, after
            # verification exists by report end. No partial period allocation.
            verification=next((x for x in visible if x["state"]=="verified"),None)
            eligible=verification is not None and start<=o["period_start"]<=o["period_end"]<=end
            realized=Decimal(verification["net"]) if eligible else None
            bucket=by_kind.setdefault(kind,{"identified":ZERO,"approved":ZERO,"verified":ZERO,"verified_count":0})
            if state!="rejected":
                bucket["identified"]+=Decimal(o["estimate"])
                if approval:
                    bucket["approved"]+=Decimal(approval["approved_estimate"])
            if realized is not None:
                bucket["verified"]+=realized
                bucket["verified_count"]+=1
                if kind in ROI_KINDS:
                    total+=realized
                    verified+=1
            details.append({**o,"state":state,"approved_estimate":Decimal(approval["approved_estimate"]) if approval else None,
                            "verified_net":realized,"roi_eligible":kind in ROI_KINDS,"audit":visible})
        investment=sum((Decimal(x[2]) for x in costs),ZERO)
        # Explicit completeness assertion is required; actual zero benefit
        # without any validated measurement is unknown, not zero.
        roi=(total-investment)/investment*100 if costs_complete and investment>ZERO and verified else None
        return {"company_id":self.company,"synthetic":bool(self.synthetic),"period_start":start,"period_end":end,
                "by_kind":by_kind,"opportunities":details,"program_costs":investment,"costs_complete_declared":costs_complete,
                "verified_roi_benefits":total if verified else None,"verified_roi_count":verified,"roi_percent":roi,
                "program_cost_details":[{"id":x[0],"date":x[1],"amount":Decimal(x[2]),**json.loads(x[3])} for x in costs],
                "limitations":["Somente reduções de custo e margem incremental líquidas conciliadas entram no ROI.",
                               "Exposição, compras evitáveis, estoque, recuperação de caixa e custo de oportunidade ficam separados.",
                               "Identificadores e documentos exclusivos não provam ausência de sobreposição econômica; Controladoria homologa o escopo.",
                               "Identidades declaradas, sem autenticação, assinatura digital ou validação contábil automática."]}

def demo(ledger):
    base={"identified_date":"2027-01-04","period_start":"2027-01-04","period_end":"2027-04-03",
          "actor":"PCP DEMO","baseline_ref":"BASE-FICTICIA-001","method":"Mesmo escopo e período, custo líquido conciliado fictício"}
    ledger.register({**base,"id":"CUSTO-01","scope":"fretes-extra-jan-mar","kind":"cost_reduction","estimate":1500,"action_ref":"Negociar entregas"})
    ledger.transition("CUSTO-01","approved",{"actor":"COO DEMO","event_date":"2027-01-05","reference":"AP-001","approved_estimate":1200})
    ledger.transition("CUSTO-01","executed",{"actor":"COMPRAS DEMO","event_date":"2027-01-06","reference":"EXEC-001"})
    ledger.transition("CUSTO-01","verified",{"actor":"CONTROLADORIA DEMO","event_date":"2027-04-03","reference":"VAL-001",
        "baseline_amount":2000,"actual_amount":800,"action_cost":100,"direction":"decrease","evidence":"DOC-FICTICIO-001",
        "comparable_scope":True,"no_overlap":True,"reconciliation":"Exemplo sintético, não documento real"})
    ledger.register({**base,"id":"EXPOSICAO-01","scope":"compras-jan-mar","kind":"purchase_commitment","estimate":5000,"action_ref":"Revisar carteira"})
    ledger.record_investment({"id":"FORJA-01","date":"2027-01-04","amount":500,"actor":"CFO DEMO","evidence":"CUSTO-FICTICIO-001","description":"Custo fictício do programa"})
    return ledger.report("2027-01-04","2027-04-03",True)

def show(r):
    print("FORJA | GOVERNANÇA DE BENEFÍCIOS |",r["company_id"],"|",r["period_start"],"a",r["period_end"])
    print("DEMONSTRAÇÃO FICTÍCIA" if r["synthetic"] else "Registros declarados; validar com Controladoria")
    for k,v in sorted(r["by_kind"].items()):
        print(k,"| Identificado:",money(v["identified"]),"| Aprovado:",money(v["approved"]),
              "| Verificado:",money(v["verified"]) if v["verified_count"] else "Não comprovado")
    print("Benefícios elegíveis ao ROI:",money(r["verified_roi_benefits"]))
    print("Custos do programa registrados:",money(r["program_costs"]))
    print("ROI:",str(r["roi_percent"].quantize(CENT))+"%" if r["roi_percent"] is not None else "Não calculado")
    for r0 in r["opportunities"]:
        print(r0["id"],"|",r0["state"],"|",r0["scope"])
    for line in r["limitations"]:
        print("-",line)

def main():
    p=argparse.ArgumentParser(description="FORJA — registro de benefícios")
    sub=p.add_subparsers(dest="action",required=True)
    d=sub.add_parser("demo")
    for action in ("registrar","aprovar","executar","verificar","rejeitar","custo","relatorio"):
        q=sub.add_parser(action)
        q.add_argument("--banco",required=True,type=Path)
        q.add_argument("--empresa",required=True)
        q.add_argument("--ficticio",action="store_true")
        if action=="relatorio":
            q.add_argument("--inicio",required=True)
            q.add_argument("--fim",required=True)
            q.add_argument("--custos-conciliados",action="store_true")
        else:
            q.add_argument("--dados",required=True,type=Path)
            if action not in ("registrar","custo"):
                q.add_argument("--id",required=True)
    args=p.parse_args()
    try:
        if args.action=="demo":
            with tempfile.TemporaryDirectory() as tmp:
                show(demo(Ledger(Path(tmp)/"benefits.sqlite","empresa_a",True)))
            return
        ledger=Ledger(args.banco,args.empresa,args.ficticio)
        if args.action=="relatorio":
            show(ledger.report(args.inicio,args.fim,args.custos_conciliados))
            return
        row=json.loads(args.dados.read_text(encoding="utf-8"))
        if args.action=="registrar":
            ledger.register(row)
        elif args.action=="custo":
            ledger.record_investment(row)
        else:
            ledger.transition(args.id,{"aprovar":"approved","executar":"executed","verificar":"verified","rejeitar":"rejected"}[args.action],row)
        print("Registro local gravado; ERP não alterado.")
    except (ConfigurationError,ValueError,TypeError,KeyError,OSError,sqlite3.Error) as exc:
        p.exit(2,"BLOQUEADO: "+str(exc)+"\n")
if __name__=="__main__":
    main()
