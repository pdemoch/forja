"""Read-only local decision center. Synthetic data only; Python standard library."""
import argparse
import html
import tempfile
from collections import defaultdict
from datetime import date
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

from strategy_demo import build_strategy
from normalizer import normalize
from constraints import read_capacity, screen
from supply_scenarios import evaluate
from history import reconcile
from order_review import lifecycle, review, LABELS

COMPANIES={"empresa_a":"Indústria Alfa · MTS","empresa_b":"Indústria Beta · MTO"}
VIEWS={"overview":"Visão geral","purchases":"Compras","production":"PCP","stock":"Estoque","history":"Histórico","settings":"Configuração"}
SCENARIOS={"confirmed_only":"Somente compras confirmadas","new_purchases_only":"Novas compras (hipótese)","negotiation_only":"Negociação (hipótese)","negotiation_and_residual_new":"Negociação + compras (hipótese)"}
STATUS={"passes_fixed_date_screen":"Passou na triagem","blocked":"Bloqueada","outside_horizon":"Fora do horizonte",
        "production_open":"Liberada / aberta","production_planned":"Planejada sem explosão","purchase_confirmed":"Compra confirmada",
        "purchase_pending":"Compra pendente","closed":"Encerrada","cancelled":"Cancelada",
        "insufficient_evidence":"Amostra insuficiente","review":"Revisar parâmetro","no_difference":"Sem diferença observada"}
ISSUES={"material_shortage":"Falta de material","capacity_shortage":"Falta de capacidade","missing_route":"Roteiro ausente",
        "missing_calendar":"Calendário ausente","start_before_snapshot":"Início vencido","intraday_or_invalid_dates":"Datas não suportadas",
        "commitments_not_on_start_day":"Empenhos fora do início","no_remaining_material_evidence":"Sem evidência de materiais",
        "output_before_current_planned_start":"Apontamento anterior à programação atual","movement_total_differs_from_order":"Movimentos divergem da ordem",
        "unmapped_movement_type":"Tipo de movimento não mapeado","posting_at_or_after_snapshot":"Movimento fora do corte histórico",
        "movement_sku_or_location_mismatch":"Produto ou armazém divergente","receipt_before_issue":"Entrada anterior à emissão",
        "unknown_supplier":"Fornecedor desconhecido","unlinked_movement":"Movimento sem vínculo"}

def load_company(company):
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"decision.sqlite"
        profile=build_strategy(company,path)
        snapshot=normalize(profile,path)
        routes,calendar=read_capacity(profile,path,snapshot)
        analysis=evaluate(snapshot,profile["planning_schedule"]["day_basis"],routes,calendar)
        historical=reconcile(profile,path,snapshot)
        orders=review(snapshot,analysis["original_plan"],lifecycle(profile,path),analysis["screens"]["confirmed_only"])
    return {"profile":profile,"snapshot":snapshot,"analysis":analysis,"history":historical,"orders":orders}

def esc(x):
    return html.escape(str(x),quote=True)

def fmt(x):
    if x is None:
        return "—"
    if isinstance(x,(Decimal,int,float)) and not isinstance(x,bool):
        return format(Decimal(str(x)).normalize(),"f").replace(".",",")
    return str(x)

def dt(x):
    return date.fromisoformat(x).strftime("%d/%m/%Y") if x else "—"

def table(headers,rows):
    body="".join("<tr>"+"".join("<td>"+esc(fmt(v))+"</td>" for v in row)+"</tr>" for row in rows)
    if not body:
        body='<tr><td colspan="'+str(len(headers))+'">Nenhum registro nesta visão.</td></tr>'
    return '<div class="tablewrap"><table><thead><tr>'+"".join("<th>"+esc(h)+"</th>" for h in headers)+"</tr></thead><tbody>"+body+"</tbody></table></div>"

def section(title,body,description=""):
    return '<section><h2>'+esc(title)+'</h2>'+('<p class="muted">'+esc(description)+'</p>' if description else "")+body+"</section>"

def cards(items):
    return '<div class="metrics">'+"".join('<article><small>'+esc(label)+'</small><strong>'+esc(fmt(value))+'</strong><span>'+esc(note)+'</span></article>' for label,value,note in items)+"</div>"

def query(company,view,scenario,sku):
    return "/?"+urlencode({"company":company,"view":view,"scenario":scenario,"sku":sku})

def options(mapping,selected):
    return "".join('<option value="'+esc(k)+'"'+(" selected" if k==selected else "")+'>'+esc(v)+"</option>" for k,v in mapping.items())

def reasons(row):
    parts=[]
    for r in row["reasons"]:
        label=ISSUES.get(r["type"],r["type"])
        if r["type"]=="material_shortage":
            label+=": "+r["sku"]+" (falta "+fmt(r["shortage"])+")"
        elif r["type"]=="capacity_shortage":
            label+=": "+r["resource"]+" ("+fmt(r["needed_minutes"])+" min necessários; "+fmt(r["available_minutes"])+" livres)"
        parts.append(label)
    return "; ".join(parts) or "—"

def stock_chart(rows):
    series=[("baseline","#8298a8","Carteira atual"),("exposure","#e58c78","Exposição do plano"),("ideal","#cba46a","Ideal teórico")]
    values=[Decimal(r[k]) for k,_,_ in series for r in rows]+[Decimal(0)]
    low,high=min(values),max(values)
    if low==high:
        high=low+1
    def x(i): return 68+710*i/max(1,len(rows)-1)
    def y(v): return 18+190*float((high-Decimal(v))/(high-low))
    svg=['<svg viewBox="0 0 800 248" role="img" aria-label="Projeção diária de estoque; valores detalhados na tabela">']
    for v in (high,Decimal(0),low):
        yy=y(v)
        svg.append(f'<line x1="68" x2="778" y1="{yy:.2f}" y2="{yy:.2f}" stroke="#494b45" stroke-dasharray="4 4"/><text x="60" y="{yy+4:.2f}" text-anchor="end" fill="#c7c7bf" font-size="11">{esc(fmt(v))}</text>')
    for k,color,label in series:
        points=" ".join(f"{x(i):.2f},{y(r[k]):.2f}" for i,r in enumerate(rows))
        svg.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2.6"/>')
    svg.append(f'<text x="68" y="235" fill="#c7c7bf" font-size="12">{esc(dt(rows[0]["date"]))}</text><text x="778" y="235" text-anchor="end" fill="#c7c7bf" font-size="12">{esc(dt(rows[-1]["date"]))}</text></svg>')
    return "".join(svg)+'<div class="legend">'+"".join(f'<span style="color:{c}">● {esc(label)}</span>' for _,c,label in series)+"</div>"

def render(data,company,view,scenario,sku):
    s,a,h=data["snapshot"],data["analysis"],data["history"]
    selected=a["screens"][scenario]
    original=a["original_plan"]
    plan=a["scenario_plan"] if scenario in ("negotiation_only","negotiation_and_residual_new") else original
    products=s["data"]["products"]
    if view=="overview":
        counts=lambda r:sum(o["status"]=="blocked" for o in r["orders"])
        body=cards([("OPs bloqueadas",counts(selected),"No cenário selecionado"),
                    ("Materiais com déficit",sum(r["max_exposure_deficit"]>0 for k,r in original["inventory"].items() if products[k]["kind"]=="raw"),"Exposição original, sem novas entradas"),
                    ("OPs mestre",len(s["data"].get("planned_production",[])),"Sem explosão no ERP"),
                    ("Divergências históricas",sum(bool(r["issues"]) for r in h["orders"]),"Ordens para reconciliação")])
        body+=section("Comparação das alternativas",table(["Cenário","OPs bloqueadas","Demanda final não atendida por SKU"],
            [(SCENARIOS[k],counts(r),"; ".join(sku+" "+fmt(q)+" "+products[sku]["unit"] for sku,q in sorted(r["inventory"][-1]["commercial_backlog"].items()) if q) or "Nenhum saldo final") for k,r in a["screens"].items()]),
            "Saldo final zero não significa atendimento no prazo. Cenários de compra são condicionais.")
        body+=section("Necessidades de novas compras",table(["Material","UM","Original","Após hipótese","Diferença"],[(r["sku"],r["unit"],r["original"],r["remaining"],r["difference"]) for r in a["new_purchase_comparison"]]))
        body+=section("Prioridades de acompanhamento",table(["SKU","Primeira insuficiência","Déficit máximo","UM"],[(k,dt(r["exposure_first_shortage"]),r["max_exposure_deficit"],r["unit"]) for k,r in sorted(original["inventory"].items()) if r["exposure_first_shortage"]]),"Exposição original do plano, não estoque físico realizado.")
    elif view=="purchases":
        body=section("Negociar antes de comprar",table(["Pedido","Material","Quantidade","Entrega atual","Entrega a negociar"],
            [(r["order_id"],r["sku"],r["quantity"],dt(r["original_due"]),dt(r["due"])) for r in a["allocations"]]),"Hipótese integrada; compras confirmadas preservadas. Negociar com fornecedor antes de alterar pedidos.")
        body+=section("Saldo da carteira pendente",table(["Pedido","Material","Original","Alocado na hipótese","Saldo para revisão"],[(r["order_id"],r["sku"],r["original"],r["allocated"],r["unallocated"]) for r in a["pending_balances"]]),"Saldo sem alocação não é autorização para cancelar.")
        body+=section("Novas necessidades de compra",table(["Material","Quantidade","UM","Emitir até","Receber até","Prazo"],[(r["sku"],r["quantity"],r["unit"],dt(r["release_date"]),dt(r["receipt_date"]),"Vencido" if r["timing"]=="past_due" else "Teórico") for r in plan["proposals"] if r["kind"]=="purchase"]),"MRP do cenário selecionado; não representa pedido emitido.")
        body+=section("Carteira de compras · exceções individuais",table(["Pedido","SKU","Status","Saldo ativo","Entrega","Ação isolada","Data alvo"],[(r["id"],r["sku"],STATUS.get(r["status"],r["status"]),r["remaining"] if r["status"] not in ("closed","cancelled") else 0,dt(r["due"]),LABELS.get(r["action"],r["action"]),dt(r["suggested_due"])) for r in data["orders"] if r["kind"]=="purchase"]),"Não combinar com a negociação integrada sem recálculo. Postergação e encerramento requerem aprovação.")
    elif view=="production":
        body=section("Ordens de produção · triagem do cenário",table(["OP","Produto","Quantidade","Início","Fim","Situação","Motivo"],
            [(r["id"],r["sku"],r["quantity"],dt(r["start"]),dt(r["finish"]),STATUS.get(r["status"],r["status"]),reasons(r)) for r in selected["orders"]]),"Ordens existentes, planejadas e propostas. Passar na triagem não equivale a liberação real da fábrica.")
        body+=section("Capacidade por recurso e dia",table(["Recurso","Dia","Carga alvo (min)","Disponível","Alocada","Sobrecarga"],[(r["resource"],dt(r["date"]),r["target_minutes"],r["available_minutes"],r["allocated_minutes"],r["overload_minutes"]) for r in selected["capacity"] if r["target_minutes"] or r["allocated_minutes"]]))
        body+=section("Exceções da carteira de OPs",table(["OP","SKU","Status","Saldo ativo","Fim","Ação isolada"],[(r["id"],r["sku"],STATUS.get(r["status"],r["status"]),r["remaining"] if r["status"] not in ("closed","cancelled") else 0,dt(r["due"]),LABELS.get(r["action"],r["action"])) for r in data["orders"] if r["kind"]=="manufacture"]),"Revisão humana; OP mestre não é reprogramada automaticamente.")
    elif view=="stock":
        inv=plan["inventory"][sku]
        rows=inv["days"]
        body=cards([("Estoque físico elegível",fmt(s["data"]["stock"][sku]["physical"])+" "+inv["unit"],"Posição inicial"),
                    ("Estoque de segurança",fmt(inv["safety_stock"])+" "+inv["unit"],"Parâmetro"),
                    ("Primeiro saldo negativo",dt(inv["exposure_first_shortage"]),"Exposição teórica"),
                    ("Déficit máximo",fmt(inv["max_exposure_deficit"])+" "+inv["unit"],"Exposição teórica")])
        body+=section(sku+" · "+products[sku]["name"],stock_chart(rows),"Projeção MRP do cenário selecionado; entradas alvo e hipóteses não são confirmações. Ideal inclui propostas mesmo quando o prazo é vencido.")
        body+=section("Razão diário de estoque",table(["Data","Demanda atual","Demanda nova/virtual","Entradas firmes¹","Entradas planejadas","Entradas condicionais","Entradas propostas","Carteira atual","Exposição","Ideal"],[(dt(r["date"]),r["existing_demand"],r["dependent_new_demand"],r["confirmed_receipts"],r.get("planned_receipts",0),r["conditional_receipts"],r["proposed_receipts"],r["baseline"],r["exposure"],r["ideal"]) for r in rows]),"¹ Inclui recebimentos alvo de OPs liberadas; a triagem verifica materiais e capacidade.")
        body+=section("Rastreabilidade das necessidades",table(["Data","Origem","Referência","Quantidade"],[(dt(r["date"]),{"commercial":"Demanda comercial","existing_op_commitment":"Empenho SD4","planned_parent":"OP mestre / SG1","proposed_parent":"OP sugerida / SG1"}.get(ev["origin"],ev["origin"]),ev["ref"],ev["quantity"]) for r in rows for ev in r["demand_sources"]]))
    elif view=="history":
        body=section("Indicadores históricos conciliados",table(["Tipo","SKU","Fornecedor","Encerradas","Completas","Completas no prazo atual","Lead mediano","Lead cadastro","Amostras","Revisão"],[("Compra" if r["kind"]=="purchase" else "Produção",r["sku"],r["supplier"],r["eligible_closed"],r["full"],r["on_time_full"],r["observed_lead_median"],r["configured_supplier_lead"],r["lead_samples"],STATUS.get(r["parameter_review"],r["parameter_review"])) for r in h["indicators"]]),"Não representa OTIF contratual. Datas atuais podem ter sido reprogramadas; movimentos não são tempo real de fabricação.")
        body+=section("Conciliação de ordens e movimentos",table(["Ordem","SKU","Status","Quantidade","Apontado","Movimentos","Prazo atual","Conclusão registrada","Divergências"],[(r["id"],r["sku"],STATUS.get(r["status"],r["status"]),r["quantity"],r["completed"],r["movement_total"],dt(r["due"]),dt(r["full_posting_date"]),"; ".join(ISSUES.get(i,i) for i in r["issues"]) or "—") for r in h["orders"]]))
        body+=section("Movimentos sem vínculo ou fora do corte",table(["Documento","Ordem","Motivo"],[(r["document"],r["order_id"],ISSUES.get(r["type"],r["type"])) for r in h["unlinked_or_future_movements"]]))
    else:
        p=data["profile"]
        body=section("Perfil empresarial · somente leitura",table(["Parâmetro","Valor"],[("Estratégia",s["planning_strategy"]),("Horizonte em dias",p["horizon_days"]),("Fonte de parâmetros",p["roles"]["product_parameters_source"]),("Base de dias",p["planning_schedule"]["day_basis"]),("Amostra mínima histórica",p["history_policy"]["min_complete_purchase_samples"])]),"Configuração sintética; edição, revisão e publicação de perfis ainda pendentes.")
        for label,key in (("Papéis dos armazéns","warehouses"),("Tipos de produto","product_types"),("Status","states")):
            body+=section(label,table(["Papel lógico","Códigos configurados"],[(k,", ".join(v)) for k,v in p["roles"][key].items()]))
        body+=section("Mapeamentos de tabelas",table(["Tabela lógica","Fonte física","Campo filial","Filial","Campos mapeados"],[(k,v["source"],v["branch_field"],", ".join(v["branch_values"]),len(v["fields"])) for k,v in sorted(p["tables"].items())]))
    nav="".join('<a class="'+("active" if k==view else "")+'" href="'+esc(query(company,k,scenario,sku))+'">'+esc(v)+"</a>" for k,v in VIEWS.items())
    return ('<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>FORJA | Central de decisões</title><style>'+CSS+'</style></head><body><aside><div class="brand"><span class="mark">F</span><div>FORJA<small>INTELIGÊNCIA INDUSTRIAL</small></div></div><nav>'+nav+'</nav><p class="sidefoot">MVP · SOMENTE LEITURA<br>Dados sintéticos Protheus</p></aside>'
            '<main><header><div><p class="eyebrow">CENTRAL DE DECISÕES</p><h1>'+esc(VIEWS[view])+'</h1><p class="muted">'+esc(COMPANIES[company])+' · '+esc(dt(s["snapshot_date"]))+' a '+esc(dt(s["horizon_end"]))+'</p></div><span class="tag">AMBIENTE DE SIMULAÇÃO</span></header>'
            '<form method="get" action="/"><input type="hidden" name="view" value="'+esc(view)+'"><label>Empresa<select name="company">'+options(COMPANIES,company)+'</select></label><label>Cenário<select name="scenario">'+options(SCENARIOS,scenario)+'</select></label>'
            +('<label>Produto<select name="sku">'+options({k:k for k in products},sku)+'</select></label>' if view=="stock" else '<input type="hidden" name="sku" value="'+esc(sku)+'">')+
            '<button type="submit">Aplicar filtros</button></form><div class="notice">Dados fictícios e hipóteses de planejamento. Nenhuma ação altera o Protheus. Cenário: '+esc(SCENARIOS[scenario])+'.</div>'+body+
            '<footer>FORJA · Motor determinístico · Sem conexão com ERP ou LLM nesta versão.</footer></main></body></html>')

CSS="""*{box-sizing:border-box}html{color-scheme:dark}body{margin:0;background:#131510;color:#e8e7df;font:15px system-ui,sans-serif;line-height:1.5}aside{position:fixed;width:230px;inset:0 auto 0 0;background:#1b1e17;border-right:1px solid #34392f;padding:28px 18px;display:flex;flex-direction:column}.brand{display:flex;align-items:center;gap:12px;font-size:23px;font-weight:800;letter-spacing:4px;margin-bottom:38px;color:#e8c58c}.brand small{display:block;font-size:9px;letter-spacing:1px;color:#a6aa9e}.mark{display:grid;place-items:center;width:42px;height:42px;border:1px solid #cba46a;border-radius:9px;letter-spacing:0;background:#30291c}nav{display:grid;gap:6px}nav a{color:#b8beb0;text-decoration:none;padding:12px;border-radius:7px}nav a:hover,nav a.active{background:#323025;color:#f3ce93}nav a.active{border-left:3px solid #cba46a}.sidefoot{margin-top:auto;color:#a0a397;font-size:11px;letter-spacing:.7px}main{margin-left:230px;padding:34px;max-width:1700px}header{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}h1{font-size:32px;margin:0;letter-spacing:-1px}h2{font-size:18px;margin:0 0 10px}.eyebrow{font-size:11px;color:#cba46a;letter-spacing:2px;margin:0}.muted{color:#b0b6a8;margin:6px 0 15px;font-size:13px}.tag{font-size:10px;letter-spacing:1px;border:1px solid #79613c;border-radius:5px;padding:7px;color:#e8c58c}form{display:flex;flex-wrap:wrap;gap:12px;align-items:end;margin:20px 0}label{display:grid;gap:5px;color:#b0b6a8;font-size:12px}select,button{font:inherit;border:1px solid #474c40;border-radius:6px;padding:10px 13px;background:#24291f;color:#f0efe8}button{background:#d1ac73;color:#20190e;font-weight:700;cursor:pointer}a:focus-visible,button:focus-visible,select:focus-visible{outline:2px solid #f5d59e;outline-offset:3px}.notice{border-left:3px solid #cba46a;background:#24231c;padding:11px 14px;color:#ded1b7;font-size:13px;margin-bottom:22px}.metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(185px,1fr));gap:12px;margin-bottom:18px}.metrics article,section{border:1px solid #363b30;background:#1c2019;border-radius:10px;padding:18px}.metrics small,.metrics span{display:block;color:#b1b7a9;font-size:12px}.metrics strong{font-size:27px;font-weight:650;color:#efd2a0;display:block;margin:4px 0}section{margin:16px 0}.tablewrap{overflow:auto}table{border-collapse:collapse;width:100%;font-size:13px;font-variant-numeric:tabular-nums;text-align:left}th{font-size:11px;text-transform:uppercase;letter-spacing:.4px;color:#c3b08e;background:#24291f}td,th{padding:10px 12px;border-bottom:1px solid #32382d;vertical-align:top}td{min-width:70px}tr:hover td{background:#23281f}svg{width:100%;height:auto;max-height:340px}.legend{display:flex;gap:20px;flex-wrap:wrap;font-size:12px}footer{color:#a0a397;font-size:12px;margin:24px 0}@media(max-width:800px){aside{position:static;width:auto;padding:14px}.brand{margin-bottom:12px}.sidefoot{display:none}nav{display:flex;overflow:auto}nav a{white-space:nowrap}main{margin:0;padding:16px}h1{font-size:26px}select{max-width:100%}}"""

def handler(datasets):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            target=urlsplit(self.path)
            if target.path!="/":
                self.send_error(404)
                return
            q=parse_qs(target.query)
            company=q.get("company",["empresa_a"])[0]
            view=q.get("view",["overview"])[0]
            scenario=q.get("scenario",["confirmed_only"])[0]
            if company not in datasets or view not in VIEWS or scenario not in SCENARIOS:
                self.send_error(400,"Filtro invalido")
                return
            sku=q.get("sku",["MP-RES"])[0]
            if sku not in datasets[company]["snapshot"]["data"]["products"]:
                self.send_error(400,"SKU invalido")
                return
            payload=render(datasets[company],company,view,scenario,sku).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type","text/html; charset=utf-8")
            self.send_header("Content-Length",str(len(payload)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Content-Security-Policy","default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(payload)
    return Handler

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=8501)
    args=parser.parse_args()
    datasets={company:load_company(company) for company in COMPANIES}
    with ThreadingHTTPServer(("127.0.0.1",args.port),handler(datasets)) as server:
        print("FORJA | Central de decisões: http://127.0.0.1:"+str(server.server_port),flush=True)
        print("Dados sintéticos; Ctrl+C para encerrar.",flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass

if __name__=="__main__":
    main()
