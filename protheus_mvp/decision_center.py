"""Read-only local decision center. Synthetic data only; Python standard library."""
import argparse
import html
import tempfile
import secrets
from threading import RLock
from collections import defaultdict
from datetime import date
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

from strategy_demo import build_strategy
from normalizer import normalize, ROOT, ConfigurationError
from complements import Store, changes_from_form, merge, apply
from constraints import read_capacity, screen
from supply_scenarios import evaluate
from history import reconcile
from order_review import lifecycle, review, LABELS
from manual import CHAPTERS, REFERENCES, TABLES, catalog
from oracle import answer
from process_flow import STEPS, readiness, trace
from route_sources import describe as describe_routes
from financial import evaluate_financial, demo_inputs, money, METRICS
from financial_advanced import METRICS as ADVANCED_METRICS
from local_routing import candidate as routing_candidate, serialize_lines
from pipeline import run_pipeline, unavailable, complete, EXPECTED, STAGE_NAMES

COMPANIES={"empresa_a":"Indústria Alfa · MTS","empresa_b":"Indústria Beta · MTO"}
VIEWS={"overview":"Visão geral","financial":"Impacto financeiro","tradeoffs":"Trade-offs de lotes","diagnostic":"Diagnóstico","flow":"Fluxo do processo","purchases":"Compras","production":"Produção","stock":"Estoque","history":"Histórico","settings":"Origem dos dados","complements":"Cadastros FORJA","manual":"Manual","oracle":"Oráculo"}
SCENARIOS={"confirmed_only":"Somente compras confirmadas","new_purchases_only":"Novas compras (hipótese)","negotiation_only":"Negociação (hipótese)","negotiation_and_residual_new":"Negociação + compras (hipótese)"}
STATUS={"passes_fixed_date_screen":"Passou na triagem","blocked":"Bloqueada","outside_horizon":"Fora do horizonte",
        "production_open":"Liberada / aberta","production_planned":"Planejada sem explosão","purchase_confirmed":"Compra confirmada",
        "purchase_pending":"Compra pendente","closed":"Encerrada","cancelled":"Cancelada",
        "insufficient_evidence":"Amostra insuficiente","review":"Revisar parâmetro","no_difference":"Sem diferença observada"}
ISSUES={"routing_window_unavailable":"Operação sem tempo disponível na janela da OP","material_shortage":"Falta de material","capacity_shortage":"Falta de capacidade","missing_route":"Roteiro ausente",
        "missing_calendar":"Calendário ausente","start_before_snapshot":"Início vencido","intraday_or_invalid_dates":"Datas não suportadas",
        "commitments_not_on_start_day":"Empenhos fora do início","no_remaining_material_evidence":"Sem evidência de materiais",
        "output_before_current_planned_start":"Apontamento anterior à programação atual","movement_total_differs_from_order":"Movimentos divergem da ordem",
        "unmapped_movement_type":"Tipo de movimento não mapeado","posting_at_or_after_snapshot":"Movimento fora do corte histórico",
        "movement_sku_or_location_mismatch":"Produto ou armazém divergente","receipt_before_issue":"Entrada anterior à emissão",
        "unknown_supplier":"Fornecedor desconhecido","unlinked_movement":"Movimento sem vínculo"}

def load_company(company,entries=(),local=None):
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"decision.sqlite"
        try:
            profile=build_strategy(company,path)
        except EXPECTED as exc:
            return unavailable(company,str(exc))
        return run_pipeline(profile,path,entries,local)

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

def chapter_html(key):
    title,body,refs=CHAPTERS[key]
    links="".join('<li><a rel="noreferrer" href="'+esc(REFERENCES[r][1])+'">'+esc(REFERENCES[r][0])+'</a></li>' for r in refs)
    return '<article class="chapter" id="'+esc(key)+'"><h3>'+esc(title)+'</h3><p>'+esc(body)+'</p>'+("<ul>"+links+"</ul>" if links else "")+"</article>"

def source_panel(profile,keys,company,scenario,sku):
    rows=[]
    for alias in keys:
        if alias=="SBZ" and profile["roles"]["product_parameters_source"]!="SBZ":
            continue
        info=TABLES[alias]
        cfg=profile["tables"][alias]
        rows.append((info[0],cfg["source"],info[2],info[1],info[3]))
    return section("De onde veio esta informação?",table(["Origem","Tabela física da demonstração","Uso","Quem confere","Onde conferir"],rows)+
        '<p><a href="'+esc(query(company,"settings",scenario,sku))+'">Ver todos os campos e requisitos</a> · <a href="'+esc(query(company,"manual",scenario,sku))+'">Ler o manual</a></p>',
        "Confira na rotina autorizada do ERP; nunca corrija diretamente a tabela.")

def bars(rows,maximum=None):
    maximum=max([Decimal(str(v)) for _,v,_ in rows]+[Decimal(1)]) if maximum is None else max(Decimal(str(maximum)),Decimal(1))
    return '<div class="bars">'+"".join('<div class="barlabel"><span>'+esc(label)+'</span><strong>'+esc(fmt(v))+'</strong></div><div class="track"><div class="fill '+esc(style)+'" style="width:'+str(float(min(Decimal(100),max(Decimal(0),Decimal(str(v))*100/maximum))))+'%"></div></div>' for label,v,style in rows)+"</div>"

def scenario_bars(screens):
    return bars([(SCENARIOS[k],sum(o["status"]=="blocked" for o in r["orders"]),"risk") for k,r in screens.items()])

def purchase_bars(rows):
    return "".join('<h3>'+esc(r["sku"]+" · "+r["unit"])+'</h3>'+bars([("Sem negociação",r["original"],"neutral"),("Se negociar",r["remaining"],"good")]) for r in rows)

def order_bars(screen_result):
    orders=screen_result["orders"]
    return bars([("Não podem começar",sum(r["status"]=="blocked" for r in orders),"risk"),("Passaram na verificação",sum(r["status"]=="passes_fixed_date_screen" for r in orders),"good"),("Fora do horizonte",sum(r["status"]=="outside_horizon" for r in orders),"neutral")],len(orders))

def capacity_bars(screen_result):
    rows=[r for r in screen_result["capacity"] if r["target_minutes"] or r["allocated_minutes"]]
    return "".join('<h3>'+esc(r["resource"]+" · "+dt(r["date"])+" · minutos")+'</h3>'+bars([("Tempo necessário",r["target_minutes"],"risk" if r["overload_minutes"] else "neutral"),("Tempo disponível",r["available_minutes"],"good")]) for r in rows)

def history_bars(h):
    return "".join('<h3>'+esc(r["sku"]+" · "+(r["supplier"] or "Produção"))+'</h3>'+bars([("Ordens analisadas",r["eligible_closed"],"neutral"),("Completas no prazo",r["on_time_full"],"good")],r["eligible_closed"]) for r in h["indicators"])

def stock_chart(rows):
    series=[("baseline","#8298a8","Saldo com carteira atual"),("exposure","#e58c78","Saldo com consumo do plano"),("ideal","#cba46a","Saldo se as sugestões chegarem")]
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

def render(data,company,view,scenario,sku,question="",token="",audit=(),message=""):
    if view=="diagnostic" or not complete(data):
        return render_diagnostic(data,company,view,scenario,sku,token,audit,message)
    s,a,h=data["snapshot"],data["analysis"],data["history"]
    selected=a["screens"][scenario]
    original=a["original_plan"]
    plan=a["scenario_plan"] if scenario in ("negotiation_only","negotiation_and_residual_new") else original
    products=s["data"]["products"]
    if view=="tradeoffs":
        from industrial_cases import cases
        from lot_tradeoff import evaluate as evaluate_tradeoff
        body=section("Laboratório industrial — lote mínimo e descarte","<p>Casos fictícios independentes de Alfa e Beta. Comparam opções sem assumir que atender toda a demanda maximiza valor.</p>")
        for raw in cases():
            result=evaluate_tradeoff(raw)
            body+=section(result["company"]+" · "+result["sku"],table(["Demanda","Alternativa","Novo lote","Falta firme","Falta previsão","Vencido","Baixa + descarte","Compromisso novo","Resultado econômico","Serviço obrigatório"],[(name,x["id"],x["received"],x["unserved_firm"],x["unserved_forecast"],x["expired_opening"]+x["expired_new"],money(x["expiry_book_cost"]+x["disposal_cost"]),money(x["new_commitment_reference"]),money(x["economic_result"]),"OK" if x["eligible"] else "Não atende") for name,v in result["views"].items() for x in v["alternatives"]]),"Melhor resultado condicionado: "+ "; ".join(name+": "+(", ".join(v["best_ids"]) or "nenhuma opção atende") for name,v in result["views"].items()))
        body+=section("Limites","".join("<p>"+esc(x)+"</p>" for x in result["limitations"]))
    elif view=="financial":
        body=financial_page(data,company)
    elif view=="flow":
        body=flow_page(data,company,scenario,sku)
    elif view=="complements":
        body=complement_page(data,company,scenario,sku,token,audit,message)
    elif view=="manual":
        body=section("Comece aqui","".join(chapter_html(k) for k in CHAPTERS),"Manual da demonstração, com referências oficiais e limites da integração.")
    elif view=="oracle":
        title,facts,key=answer(data,scenario,sku,question)
        fields="".join('<input type="hidden" name="'+esc(k)+'" value="'+esc(v)+'">' for k,v in {"company":company,"view":"oracle","scenario":scenario,"sku":sku}.items())
        form='<form method="get" action="/">'+fields+'<label>O que você quer saber?<input name="question" maxlength="500" value="'+esc(question)+'" placeholder="Quando falta MP-RES?"></label><button type="submit">Perguntar</button></form>'
        examples="".join('<a class="pill" href="'+esc(query(company,"oracle",scenario,sku)+"&"+urlencode({"question":q}))+'">'+esc(q)+'</a>' for q in ("O que preciso fazer?","O que comprar?","Quando falta MP-RES?","De onde vêm os dados?","Como funciona a OP prevista?","O que diz o histórico?"))
        body=section("Pergunte à FORJA",form+'<div class="examples">'+examples+'</div>',"Assistente de regras, sem modelo de linguagem nesta versão. Responde com o manual e os cálculos.")
        body+=section(title,"".join("<p>"+esc(f)+"</p>" for f in facts)+chapter_html(key), "Consulte a origem dos dados antes de corrigir qualquer informação.")
    elif view=="overview":
        counts=lambda r:sum(o["status"]=="blocked" for o in r["orders"])
        body=cards([("OPs bloqueadas",counts(selected),"No cenário selecionado"),
                    ("Materiais com déficit",sum(r["max_exposure_deficit"]>0 for k,r in original["inventory"].items() if products[k]["kind"]=="raw"),"Exposição original, sem novas entradas"),
                    ("OPs mestre",len(s["data"].get("planned_production",[])),"Sem explosão no ERP"),
                    ("Divergências históricas",sum(bool(r["issues"]) for r in h["orders"]),"Ordens para reconciliação")])
        body+=section("O que muda se eu negociar?",scenario_bars(a["screens"]),"Cada barra mostra quantas ordens ficam bloqueadas. Menor é melhor.")
        body+=section("Comparação das alternativas",table(["Cenário","OPs bloqueadas","Demanda final não atendida por SKU"],
            [(SCENARIOS[k],counts(r),"; ".join(sku+" "+fmt(q)+" "+products[sku]["unit"] for sku,q in sorted(r["inventory"][-1]["commercial_backlog"].items()) if q) or "Nenhum saldo final") for k,r in a["screens"].items()]),
            "Saldo final zero não significa atendimento no prazo. Cenários de compra são condicionais.")
        body+=section("Quanto ainda preciso comprar?",purchase_bars(a["new_purchase_comparison"]),"Compare por material, sem somar unidades diferentes.")
        body+=section("Necessidades de novas compras",table(["Material","UM","Original","Após hipótese","Diferença"],[(r["sku"],r["unit"],r["original"],r["remaining"],r["difference"]) for r in a["new_purchase_comparison"]]))
        body+=section("Prioridades de acompanhamento",table(["SKU","Primeira insuficiência","Déficit máximo","UM"],[(k,dt(r["exposure_first_shortage"]),r["max_exposure_deficit"],r["unit"]) for k,r in sorted(original["inventory"].items()) if r["exposure_first_shortage"]]),"Exposição original do plano, não estoque físico realizado.")
    elif view=="purchases":
        body=section("Quanto ainda preciso comprar?",purchase_bars(a["new_purchase_comparison"]),"A segunda barra só vale se a negociação der certo.")
        body+=section("Negociar antes de comprar",table(["Pedido","Material","Quantidade","Entrega atual","Entrega a negociar"],
            [(r["order_id"],r["sku"],r["quantity"],dt(r["original_due"]),dt(r["due"])) for r in a["allocations"]]),"Hipótese integrada; compras confirmadas preservadas. Negociar com fornecedor antes de alterar pedidos.")
        body+=section("Saldo da carteira pendente",table(["Pedido","Material","Original","Alocado na hipótese","Saldo para revisão"],[(r["order_id"],r["sku"],r["original"],r["allocated"],r["unallocated"]) for r in a["pending_balances"]]),"Saldo sem alocação não é autorização para cancelar.")
        body+=section("Novas necessidades de compra",table(["Material","Necessidade","Mínimo","Múltiplo","Comprar","UM","Fornecedor","Solicitar / iniciar até","Emitir PC até","Aprovar até","Enviar até","Receber até","Prazo total (dias)","Primeira entrega teórica"],[(r["sku"],r["net_requirement"],r["minimum_lot"],r["lot_multiple"],r["quantity"],r["unit"],(r["purchase_cycle"] or {}).get("supplier"),dt(r["release_date"]),dt((r["purchase_cycle"] or {}).get("order_issue_date")),dt((r["purchase_cycle"] or {}).get("approval_date")),dt((r["purchase_cycle"] or {}).get("dispatch_date")),dt(r["receipt_date"]),r["lead_days"],dt(r["earliest_receipt_if_started_now"])) for r in plan["proposals"] if r["kind"]=="purchase"]),"Política explícita ou prazo agregado legado. Sem confirmação de fornecedor; mínimo ausente não significa zero.")
        body+=section("Carteira de compras · exceções individuais",table(["Pedido","SKU","Status","Saldo ativo","Entrega","Ação isolada","Data alvo"],[(r["id"],r["sku"],STATUS.get(r["status"],r["status"]),r["remaining"] if r["status"] not in ("closed","cancelled") else 0,dt(r["due"]),LABELS.get(r["action"],r["action"]),dt(r["suggested_due"])) for r in data["orders"] if r["kind"]=="purchase"]),"Não combinar com a negociação integrada sem recálculo. Postergação e encerramento requerem aprovação.")
    elif view=="production":
        body=section("Quais ordens podem começar?",order_bars(selected),"Verificação de materiais e tempo de máquina, não liberação real.")
        body+=section("Da ordem até os materiais",'<p><a href="'+esc(query(company,"flow",scenario,sku))+'">Ver o caminho de cada OP, os componentes e a origem dos dados</a></p>',"Confira como a FORJA calculou os materiais antes de tomar uma decisão.")
        body+=section("Ordens de produção · verificação do cenário",table(["OP","Produto","Quantidade","Início","Fim","Situação","Motivo"],
            [(r["id"],r["sku"],r["quantity"],dt(r["start"]),dt(r["finish"]),STATUS.get(r["status"],r["status"]),reasons(r)) for r in selected["orders"]]),"Ordens existentes, planejadas e propostas. Passar na triagem não equivale a liberação real da fábrica.")
        body+=section("Lotes de fabricação propostos",table(["SKU","Necessidade","Lote mínimo","Múltiplo","Quantidade","UM","Excedente por lote"],[(r["sku"],r["net_requirement"],r["minimum_lot"],r["lot_multiple"],r["quantity"],r["unit"],r["lot_excess"]) for r in plan["proposals"] if r["kind"]=="manufacture"]),"OPs existentes não são redimensionadas automaticamente; lote mínimo desconhecido não é zero.")
        body+=section("Tempo de máquina necessário",capacity_bars(selected),"Tempo desejado inclui ordens bloqueadas. Alocação inclui apenas ordens aprovadas na simulação.")
        body+=section("Operações alocadas",table(["OP","Operação","Recurso","Dia","Minutos"],[(r["id"],op["operation"],op["resource"],dt(op["date"]),op["minutes"]) for r in selected["orders"] for op in r.get("operations",[])]),"Disponível para roteiros com sequência explícita; reserva simulada, não execução.")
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
        body=section("Entregas completas no prazo atual",history_bars(h),"Ordens encerradas e conciliadas. Não é OTIF contratual.")
        body+=section("Indicadores históricos conciliados",table(["Tipo","SKU","Fornecedor","Encerradas","Completas","Completas no prazo atual","Lead mediano","Lead cadastro","Amostras","Revisão"],[("Compra" if r["kind"]=="purchase" else "Produção",r["sku"],r["supplier"],r["eligible_closed"],r["full"],r["on_time_full"],r["observed_lead_median"],r["configured_supplier_lead"],r["lead_samples"],STATUS.get(r["parameter_review"],r["parameter_review"])) for r in h["indicators"]]),"Não representa OTIF contratual. Datas atuais podem ter sido reprogramadas; movimentos não são tempo real de fabricação.")
        if h.get("purchase_cycle") is not None:
            c=h["purchase_cycle"]
            body+=section("Tempo entre solicitação e pedido",table(["SKU","SCs vinculadas","Mediana até primeiro PC (dias)","Situação"],[(x["sku"],x["samples"],x["median_first_pc_days"],x["review_status"]) for x in c["indicators"]]),"Emissões registradas, não aprovação real ou conversão integral. Base: "+c["basis"])
            body+=section("Vínculos SC → PC",table(["SC","SKU","PC","Fornecedor","Emissão SC","Emissão PC","Dias"],[(r["sc"],r["sku"],x["pc"],x["supplier"],dt(x["sc_issue"]),dt(x["pc_issue"]),x["days"]) for r in c["rows"] for x in r["links"]]))
        body+=section("Conciliação de ordens e movimentos",table(["Ordem","SKU","Status","Quantidade","Apontado","Movimentos","Prazo atual","Conclusão registrada","Divergências"],[(r["id"],r["sku"],STATUS.get(r["status"],r["status"]),r["quantity"],r["completed"],r["movement_total"],dt(r["due"]),dt(r["full_posting_date"]),"; ".join(ISSUES.get(i,i) for i in r["issues"]) or "—") for r in h["orders"]]))
        body+=section("Movimentos sem vínculo ou fora do corte",table(["Documento","Ordem","Motivo"],[(r["document"],r["order_id"],ISSUES.get(r["type"],r["type"])) for r in h["unlinked_or_future_movements"]]))
    else:
        p=data["profile"]
        body=section("Perfil empresarial · somente leitura",table(["Parâmetro","Valor"],[("Estratégia",s["planning_strategy"]),("Horizonte em dias",p["horizon_days"]),("Fonte de parâmetros",p["roles"]["product_parameters_source"]),("Base de dias","Dias úteis (segunda a sexta)" if p["planning_schedule"]["day_basis"]=="weekdays" else "Dias corridos"),("Amostra mínima histórica",p["history_policy"]["min_complete_purchase_samples"])]),"Configuração sintética; edição, revisão e publicação de perfis ainda pendentes.")
        for label,key in (("Papéis dos armazéns","warehouses"),("Tipos de produto","product_types"),("Status","states")):
            body+=section(label,table(["Papel lógico","Códigos configurados"],[( {"production_open":"OP aberta / liberada","sales_open":"Venda aberta","purchase_confirmed":"Compra confirmada","purchase_pending":"Compra pendente","closed":"Encerrada","cancelled":"Cancelada","production_planned":"OP planejada sem explosão","sale":"Venda","raw":"Matéria-prima","intermediate":"Intermediário","excluded":"Não usar no planejamento","finished":"Acabado"}.get(k,k),", ".join(v)) for k,v in p["roles"][key].items()]))
        body+=section("Campos necessários para esta demonstração",table(["Função","Cadastro","O que significa","Campo lógico","Origem física atual","Natureza / validação","Responsável","Onde conferir"],catalog(p)),"Obrigatórios para as funções atuais do MVP, não uma lista universal do Protheus. Fonte física: SQLite sintético. Validar no ERP real.")
        body+=chapter_html("fontes")+chapter_html("mts")+chapter_html("parametros")
        body+=section("Mapeamentos de tabelas",table(["Tabela lógica","Fonte física","Campo filial","Filial","Campos mapeados"],[(k,v["source"],v["branch_field"],", ".join(v["branch_values"]),len(v["fields"])) for k,v in sorted(p["tables"].items())]))
    if data["complements"] and view not in ("complements","manual"):
        body+=section("Dados preenchidos na FORJA",table(["Cadastro","Produto ou máquina","Data","Valor","Motivo"],[("Calendário (minutos)" if r["kind"]=="calendar" else "Previsão de venda",r["item"],dt(r["day"]),r["value"],r["reason"]) for r in data["complements"]]),"Valores locais substituem apenas a chave cadastrada; a fonte original está preservada.")
    source_keys={"overview":("SC2","SC7","SB2","SG1","SD4"),"purchases":("SC7","SC1","SB2","SG1","SC2","SD4","SB1","SBZ"),"production":("SC2","SD4","SG1","SG2","MVP_CALENDAR","SB2"),"stock":("SB2","SG1","SC2","SD4","SC7","SC5","SC6","SC4"),"history":("SC7","SD1","SC2","SD3","SA2","SA5")}
    if view in source_keys:
        body+=source_panel(data["profile"],source_keys[view],company,scenario,sku)
    nav="".join('<a class="'+("active" if k==view else "")+'" href="'+esc(query(company,k,scenario,sku))+'">'+esc(v)+"</a>" for k,v in VIEWS.items())
    return ('<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>FORJA | Central de decisões</title><style>'+CSS+'</style></head><body><aside><div class="brand"><span class="mark">F</span><div>FORJA<small>INTELIGÊNCIA INDUSTRIAL</small></div></div><nav>'+nav+'</nav><p class="sidefoot">MVP · ERP SOMENTE LEITURA<br>Dados sintéticos Protheus</p></aside>'
            '<main><header><div><p class="eyebrow">CENTRAL DE DECISÕES</p><h1>'+esc(VIEWS[view])+'</h1><p class="muted">'+esc(COMPANIES[company])+' · '+esc(dt(s["snapshot_date"]))+' a '+esc(dt(s["horizon_end"]))+'</p></div><span class="tag">AMBIENTE DE SIMULAÇÃO</span></header>'
            '<form method="get" action="/"><input type="hidden" name="view" value="'+esc(view)+'"><label>Empresa<select name="company">'+options(COMPANIES,company)+'</select></label><label>Cenário<select name="scenario">'+options(SCENARIOS,scenario)+'</select></label>'
            +('<label>Produto<select name="sku">'+options({k:k for k in products},sku)+'</select></label>' if view=="stock" else '<input type="hidden" name="sku" value="'+esc(sku)+'">')+
            '<button type="submit">Aplicar filtros</button></form><div class="notice">Dados fictícios e hipóteses de planejamento. Nenhuma ação altera o Protheus. Cenário: '+esc(SCENARIOS[scenario])+'.</div>'+body+
            '<footer>FORJA · Motor determinístico · Sem conexão com ERP ou LLM nesta versão.</footer></main></body></html>')

CSS="""*{box-sizing:border-box}html{color-scheme:dark}body{margin:0;background:#131510;color:#e8e7df;font:15px system-ui,sans-serif;line-height:1.5}aside{position:fixed;width:230px;inset:0 auto 0 0;background:#1b1e17;border-right:1px solid #34392f;padding:28px 18px;display:flex;flex-direction:column}.brand{display:flex;align-items:center;gap:12px;font-size:23px;font-weight:800;letter-spacing:4px;margin-bottom:38px;color:#e8c58c}.brand small{display:block;font-size:9px;letter-spacing:1px;color:#a6aa9e}.mark{display:grid;place-items:center;width:42px;height:42px;border:1px solid #cba46a;border-radius:9px;letter-spacing:0;background:#30291c}nav{display:grid;gap:6px}nav a{color:#b8beb0;text-decoration:none;padding:12px;border-radius:7px}nav a:hover,nav a.active{background:#323025;color:#f3ce93}nav a.active{border-left:3px solid #cba46a}.sidefoot{margin-top:auto;color:#a0a397;font-size:11px;letter-spacing:.7px}main{margin-left:230px;padding:34px;max-width:1700px}header{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}h1{font-size:32px;margin:0;letter-spacing:-1px}h2{font-size:18px;margin:0 0 10px}.eyebrow{font-size:11px;color:#cba46a;letter-spacing:2px;margin:0}.muted{color:#b0b6a8;margin:6px 0 15px;font-size:13px}.tag{font-size:10px;letter-spacing:1px;border:1px solid #79613c;border-radius:5px;padding:7px;color:#e8c58c}form{display:flex;flex-wrap:wrap;gap:12px;align-items:end;margin:20px 0}label{display:grid;gap:5px;color:#b0b6a8;font-size:12px}select,button{font:inherit;border:1px solid #474c40;border-radius:6px;padding:10px 13px;background:#24291f;color:#f0efe8}button{background:#d1ac73;color:#20190e;font-weight:700;cursor:pointer}a:focus-visible,button:focus-visible,select:focus-visible{outline:2px solid #f5d59e;outline-offset:3px}.notice{border-left:3px solid #cba46a;background:#24231c;padding:11px 14px;color:#ded1b7;font-size:13px;margin-bottom:22px}.metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(185px,1fr));gap:12px;margin-bottom:18px}.metrics article,section{border:1px solid #363b30;background:#1c2019;border-radius:10px;padding:18px}.metrics small,.metrics span{display:block;color:#b1b7a9;font-size:12px}.metrics strong{font-size:27px;font-weight:650;color:#efd2a0;display:block;margin:4px 0}section{margin:16px 0}.tablewrap{overflow:auto}table{border-collapse:collapse;width:100%;font-size:13px;font-variant-numeric:tabular-nums;text-align:left}th{font-size:11px;text-transform:uppercase;letter-spacing:.4px;color:#c3b08e;background:#24291f}td,th{padding:10px 12px;border-bottom:1px solid #32382d;vertical-align:top}td{min-width:70px}tr:hover td{background:#23281f}svg{width:100%;height:auto;max-height:340px}.legend{display:flex;gap:20px;flex-wrap:wrap;font-size:12px}footer{color:#a0a397;font-size:12px;margin:24px 0}@media(max-width:800px){aside{position:static;width:auto;padding:14px}.brand{margin-bottom:12px}.sidefoot{display:none}nav{display:flex;overflow:auto}nav a{white-space:nowrap}main{margin:0;padding:16px}h1{font-size:26px}select{max-width:100%}}"""

CSS += """h3{font-size:15px;margin:16px 0 8px}a{color:#e9c78d}.chapter{padding:12px 0;border-bottom:1px solid #363b30}.chapter p{max-width:85ch;line-height:1.7}.examples{display:flex;gap:8px;flex-wrap:wrap}.pill{border:1px solid #5a604f;padding:8px 12px;border-radius:6px;text-decoration:none}input[name=question]{background:#24291f;color:#f0efe8;border:1px solid #474c40;border-radius:6px;padding:10px;min-width:260px;font:inherit}.bars{max-width:950px;margin-bottom:18px}.barlabel{display:flex;justify-content:space-between;gap:12px;margin-top:10px}.track{height:16px;background:#33392e;border-radius:3px;overflow:hidden}.fill{height:100%;min-width:0}.fill.good{background:#83a995}.fill.risk{background:#dc8c7b}.fill.neutral{background:#cba46a}"""

def flow_page(data,company,scenario,sku):
    snap=data["snapshot"]
    state=readiness(data)
    labels={"ok":"Dados do teste disponíveis","limitado":"Funciona com limites","pendente":"Falta informação"}
    guide='<div class="process">'
    for i,(key,title,owner,inputs,source,stop) in enumerate(STEPS,1):
        status,detail=state[key]
        guide+='<article class="step"><div class="stepnum">'+str(i)+'</div><div><small>'+esc(owner)+'</small><h3>'+esc(title)+'</h3><p>'+esc(inputs)+'</p><p class="muted"><b>Origem:</b> '+esc(source)+'</p><p><b>Se faltar:</b> '+esc(stop)+'</p><p class="flow-'+status+'"><b>'+esc(labels[status])+':</b> '+esc(detail)+'</p></div></article>'
    guide+='</div>'
    body=section("Antes de rodar o planejamento",guide,"Siga a sequência abaixo. Os estados são da base fictícia, não homologação do ERP real.")
    if snap["planning_strategy"]=="MTS":
        summary="PCP define as OPs dos próximos 90 dias → FORJA lê a carteira → separa OPs sem explosão das já empenhadas → calcula a falta de componentes → Compras negocia e compra → PCP verifica materiais e capacidade → produção aponta o realizado."
    else:
        summary="Comercial registra pedidos → FORJA desconta estoque e OPs existentes → calcula o que produzir → calcula os componentes → Compras negocia e compra → PCP verifica materiais e capacidade → produção aponta o realizado."
    body=section("Como a empresa trabalha","<p>"+esc(summary)+"</p>"+'<p><a href="'+esc(query(company,"manual",scenario,sku))+'">Manual do processo</a> · <a href="'+esc(query(company,"settings",scenario,sku))+'">Campos e origens</a></p>',"Esta é a estratégia escolhida para a demonstração.")+body
    body+=section("Onde cada produto é fabricado",table(["Produto","Sequência","Operação","Preferência","Recurso","Minutos por unidade","Preparação (min)","Origem"],[(*r,data["route_origins"].get(r[0],"Origem não identificada")) for r in describe_routes(data["routes"])]),"O roteiro local substitui o roteiro inteiro do produto. A origem real do ERP ainda precisa de homologação.")
    blocks=""
    origins={"existing":"OP liberada / SC2","planned":"OP mestre sem explosão / SC2","proposed":"Nova sugestão da FORJA"}
    for r in trace(data,scenario):
        rows=table(["Material","Quando precisa","Quantidade","Unidade","Como foi calculado"],[(x["sku"],dt(x["date"]),x["quantity"],x["unit"],x["source"]) for x in r["materials"]])
        blocks+='<details class="optrace"><summary>'+esc(r["id"]+" · "+r["sku"]+" · "+fmt(r["quantity"])+" · "+STATUS.get(r["status"],r["status"]))+'</summary><p>'+esc(origins.get(r["origin"],r["origin"]))+'</p><p>'+esc("Início "+dt(r["start"])+" → fim "+dt(r["finish"])+" · recurso "+(r["resource"] or "não informado"))+'</p><p>'+esc(reasons(r))+'</p>'+rows+'</details>'
    body+=section("Acompanhe cada OP até seus materiais",blocks or "<p>Nenhuma ordem no cenário.</p>","Abra a ordem para conferir os componentes diretos. OPs intermediárias sugeridas aparecem separadamente; não é um vínculo exclusivo pai-filho para componentes compartilhados. As datas são necessidades teóricas do cenário, não apontamentos.")
    body+=section("O que falta para conectar uma fábrica real","<ul><li>Conector e dicionário SX3/SX6 validados, filial e compartilhamento.</li><li>Regras de OP prevista, empenho previsto/firme, saldo e unidade base de estrutura.</li><li>Roteiros reais, recursos alternativos, calendário e tempos por operação.</li><li>Confirmações e bloqueios de compras, lotes e qualidade, atualização de dados e aprovação humana.</li></ul>","Nenhuma instalação real homologada. Não confundir cenário calculado com pronto para produção.")
    return body

CSS_FLOW=""".process{display:grid;gap:10px}.step{display:grid;grid-template-columns:36px 1fr;gap:12px;border:1px solid #363b30;padding:14px;border-radius:8px}.stepnum{display:grid;place-items:center;background:#30291c;color:#e8c58c;border:1px solid #79613c;height:34px;border-radius:7px;font-weight:bold}.step h3{margin:3px 0}.step p{margin:6px 0}.step small{color:#b1b7a9}.flow-ok{color:#9dc5ac}.flow-limitado{color:#e8c58c}.flow-pendente{color:#efa28d}.optrace{padding:12px;border:1px solid #363b30;border-radius:6px;margin:8px 0}.optrace summary{cursor:pointer;font-weight:600}"""

def routing_forms(data,hidden):
    state=data["local_routing"]
    products={k:k+" — "+v["name"] for k,v in data["snapshot"]["data"]["products"].items() if v["kind"] in ("finished","intermediate") and v["planning_enabled"]}
    resource_form='<form method="post" action="/cadastros">'+hidden+'<input type="hidden" name="kind" value="resource"><label>Código da máquina<input name="item" maxlength="60" required></label><label>Nome da máquina ou linha<input name="value" maxlength="120" required></label><label>Motivo<input name="reason" maxlength="300" required></label><button name="operation" value="save">Salvar recurso</button></form>'
    route_form='<form method="post" action="/cadastros">'+hidden+'<input type="hidden" name="kind" value="route"><label>Produto<select name="item">'+options(products,next(iter(products),""))+'</select></label><label>Roteiro completo<textarea name="value" rows="5" cols="48" maxlength="12000" placeholder="1;Mistura;1;MISTURA01;1;15"></textarea></label><label>Motivo<input name="reason" maxlength="300" required></label><button name="operation" value="save">Salvar roteiro completo</button><button class="secondary" name="operation" value="restore">Voltar ao roteiro de origem</button></form>'
    body=section("3. Máquinas e linhas",resource_form+table(["Código","Nome cadastrado na FORJA","Origem"],[(r,state["resources"].get(r,"—"),"FORJA" if r in state["resources"] else "Base fictícia") for r in data["resources"]]),"Um recurso novo não ganha capacidade automaticamente. Preencha seu calendário, inclusive os dias de parada.")
    body+=section("4. Roteiros por produto",route_form,"Formato provisório: uma linha por opção, separada por ponto e vírgula. Sequência; operação; preferência; recurso; minutos por unidade; preparação em minutos. Envie todas as operações do produto. Preferência 1 é a primeira opção. Não há mistura automática com o roteiro da base.")
    body+=table(["Produto","Sequência","Operação","Preferência","Máquina","Minutos por unidade","Preparação","Origem"],[(*r,data["route_origins"].get(r[0],"—")) for r in describe_routes(data["routes"])])
    for k,rows in sorted(state["routes"].items()):
        body+='<details><summary>'+esc("Roteiro local completo — "+k)+'</summary><pre>'+esc(serialize_lines(rows))+'</pre></details>'
    return body

def financial_page(data,company):
    # Demonstration only: never silently reuse dummy prices for imported data.
    if data["profile"]["source"]["kind"]!="csv_fixture":
        return section("Impacto financeiro","<p>Importe parâmetros financeiros homologados. Nenhum preço padrão é atribuído.</p>")
    r=evaluate_financial(data,demo_inputs(company))
    c=r["comparison"]
    body=section("Impacto financeiro — valores fictícios",cards([
        ("Novas compras evitáveis",money(c["new_purchase_avoidance_vs_buy_only"]),"Comparação: novas compras sem negociação versus com negociação"),
        ("Margem de contribuição em risco reduzida",money(c["margin_risk_reduction_vs_confirmed"]),"Comparação: carteira confirmada versus cenário ajustado"),
        ("Perdas históricas registradas","Não informadas","Não significa zero")]),"Simulação de 90 dias com preços e custos ilustrativos. Os valores não são somáveis nem representam economia comprovada.")
    cases=r["scenarios"]
    keys=("confirmed_only","new_purchases_only","negotiation_and_residual_new")
    body+=section("Antes e depois",table(["Indicador","Carteira confirmada","Comprar sem negociar","Negociar + comprar"],[(label,*(money(cases[k][m]["value"]) for k in keys)) for m,label in METRICS.items()]+[("OPs bloqueadas",*(cases[k]["blocked_orders"] for k in keys))]))
    body+=section("Onde está o capital?",table(["Estoque atual","Valor de referência"],[("Elegível",money(r["current_eligible_stock"]["value"])),("Excluído do planejamento",money(r["current_excluded_stock"]["value"]))]),"Estoque não é prejuízo por si só.")
    body+=section("O que comprar e negociar",table(["Ação","Produto","Quantidade","Custo unitário","Valor estimado","Origem"],[(label,x["sku"],x["quantity"],money(x["rate"]),money(x["value"]),x["source"]) for key,label in (("new_purchase","Comprar"),("negotiated_purchase","Negociar saldo")) for x in cases["negotiation_and_residual_new"][key]["details"]]))
    body+=section("OPs bloqueadas — valor individual",table(["OP","Produto","Quantidade","Valor de referência"],[(x["id"],x["sku"],x["quantity"],money(x["valuation"]["value"])) for x in cases["confirmed_only"]["blocked_order_values"]]),"Não somar valores de OPs em níveis diferentes nem tratá-los como perdas.")
    adv=r["advanced"]
    if adv is not None:
        body+=section("Capital imobilizado e custos no horizonte",cards([
            ("Estoque atual acima da política",money(adv["current_excess"]["value"]),"Limites fictícios por SKU; não é prejuízo"),
            ("Custo de capital potencialmente reduzido",money(adv["reductions_vs_buy_only"]["capital_cost"]),"Comparação com novas compras sem negociação"),
            ("Custo de armazenagem potencialmente reduzido",money(adv["reductions_vs_buy_only"]["storage_cost"]),"Estimativa por unidade/dia, não caixa comprovado")]),
            "Taxa anual fictícia de "+fmt(adv["annual_capital_rate"]*100)+"%; valores de referência, sem soma de exposições.")
        body+=section("Custos e excessos — antes e depois",table(["Indicador","Carteira confirmada","Comprar sem negociar","Negociar + comprar"],[(label,*(money(adv["scenarios"][k][m]["value"]) for k in keys)) for m,label in ADVANCED_METRICS.items()]))
        body+=section("Ordens para revisão financeira",table(["Ordem","SKU","Ação","Data atual","Data sugerida","Valor bruto individual"],[(x["id"],x["sku"],x["action"],dt(x["due"]),dt(x["suggested_due"]),money(x["valuation"]["value"])) for x in adv["order_reviews"] or []]),"Hipóteses isoladas; confirmar viabilidade e compromissos antes de decidir.")
        body+=section("Limites do cálculo avançado","".join("<p>"+esc(x)+"</p>" for x in adv["limitations"]))
    cash=r["cashflow"]
    if cash is not None:
        cases=cash["scenarios"]
        labels=(("firm_receipts","Entradas de pedidos firmes e títulos"),("forecast_receipts","Entradas adicionais de previsão"),("payments","Saídas projetadas"),("net_firm","Fluxo líquido sem previsão"),("net_with_forecast","Fluxo líquido com previsão"),("minimum_opening_funding_firm","Caixa inicial mínimo no modelo"),("additional_funding_firm","Necessidade adicional sobre caixa inicial"))
        body+=section("Fluxo de caixa operacional projetado",table(["Indicador","Carteira confirmada","Comprar sem negociar","Negociar + comprar"],[(label,*(money(cases[k][m]) for k in keys)) for m,label in labels]),"Valores fictícios. Fluxo parcial, não saldo bancário; entradas e saídas condicionadas ao cenário.")
        before,after=cases["new_purchases_only"]["daily"],cases["negotiation_and_residual_new"]["daily"]
        body+=section("Caixa diário — comparação",table(["Data","Saldo sem negociação (sem previsão)","Saldo ajustado (sem previsão)","Entrada adicional prevista no ajustado","Saída no ajustado"],[(dt(a["date"]),money(a["firm_cash_balance"]),money(b["firm_cash_balance"]),money(b["forecast_in"]),money(b["out"])) for a,b in zip(before,after)]))
        h=cash["historical"]
        if h is not None:
            body+=section("Ciclo de conversão de caixa histórico",cards([(k,fmt(v.quantize(Decimal(".01")))+" dias" if v is not None else "Não calculado",h["source"]) for k,v in h["values"].items()]),dt(h["period_start"])+" a "+dt(h["period_end"])+" — demonstração contábil independente da projeção.")
        body+=section("Limites do fluxo de caixa","".join("<p>"+esc(x)+"</p>" for x in cash["limitations"]))
    extra=r["surplus"]
    if extra is not None:
        body+=section("Tratamento de estoque excedente",cards([("Saldo de referência testado",money(extra["checked_reference_value"]),"Não é estoque liberado nem ganho comprovado"),("Teste conjunto",extra["joint_status"],"Materiais e capacidade recalculados")]),"Retirada hipotética na data-base, sem alterar o ERP.")
        body+=section("Excesso atual e saldo protegido",table(["SKU","UM","Elegível","Excluído","Acima da política","Retirada testada","Valor de referência","Situação"],[(x["sku"],x["unit"],x["physical"],x["excluded"],x["excess"],x["quantity_checked"],money(x["checked_value"]),x["status"]) for x in extra["candidates"]]))
        body+=section("Alternativas de destinação — independentes",table(["SKU","Alternativa","Quantidade","Valor de referência","Líquido hipotético","Líquido menos referência","Fonte"],[(x["sku"],o["action"],o["quantity"],money(o["reference_book_value"]),money(o["net_cash_estimate"]),money(o["net_vs_book"]),o["source"]) for x in extra["candidates"] for o in x["alternatives"]]),"Não somar alternativas sobre o mesmo estoque; nenhuma entrada adicionada ao fluxo de caixa.")
        body+=section("Limites da destinação","".join("<p>"+esc(x)+"</p>" for x in extra["replay_reasons"]+extra["limitations"]))
    from benefits import scenario_opportunities
    body+=section("Oportunidades identificadas — não somar",table(["Indicador","Estimativa","Tipo de impacto"],[(x["label"],money(x["estimate"]),x["kind"]) for x in scenario_opportunities(r)]),"Exposições simuladas não entram no ROI. O registro de aprovação, execução, comprovação e custos do programa está disponível no módulo benefits.py.")
    body+=section("Limites","".join("<p>"+esc(x)+"</p>" for x in r["limitations"]))
    return body

def complement_page(data,company,scenario,sku,token,audit,message):
    snap=data["snapshot"]
    first,last=snap["snapshot_date"],snap["horizon_end"]
    hidden="".join('<input type="hidden" name="'+esc(k)+'" value="'+esc(v)+'">' for k,v in {"company":company,"scenario":scenario,"sku":sku,"token":token}.items())
    def form(kind,items):
        return ('<form method="post" action="/cadastros">'+hidden+'<input type="hidden" name="kind" value="'+kind+'">'
                '<label>'+("Máquina" if kind=="calendar" else "Produto acabado")+'<select name="item">'+options(items,next(iter(items),""))+'</select></label>'
                '<label>'+("Primeiro dia" if kind=="calendar" else "Dia da previsão")+'<input type="date" name="start" min="'+first+'" max="'+last+'" value="'+first+'" required></label>'
                +('<label>Último dia (inclusive)<input type="date" name="end" min="'+first+'" max="'+last+'"></label>' if kind=="calendar" else '')+
                '<label>'+("Minutos disponíveis por dia" if kind=="calendar" else "Quantidade total prevista no dia")+'<input name="value" type="number" min="0" step="'+("1" if kind=="calendar" else "any")+'" max="'+("1440" if kind=="calendar" else "1000000000")+'"></label>'
                '<label>Motivo / responsável informado<input name="reason" maxlength="300" required placeholder="Ex.: manutenção — PCP"></label>'
                '<button name="operation" value="save">Salvar valor da FORJA</button><button class="secondary" name="operation" value="restore">Voltar à origem</button></form>')
    if not token:
        return section("Cadastros complementares","<p>Abra o servidor local com armazenamento habilitado para editar.</p>")
    body=('<p class="notice">'+esc(message)+'</p>' if message else "")
    body+=section("1. Quando a máquina pode trabalhar?",form("calendar",{r:r for r in data["resources"]}),"Informe minutos líquidos por dia. Zero significa parada total. Intervalos aplicam o mesmo valor a TODOS os dias, inclusive fins de semana. Salvar escolhe a FORJA como fonte daquele recurso e dia.")
    local={(r["kind"],r["item"],r["day"]):r for r in data["complements"]}
    body+=section("Calendário — confira o que será usado",table(["Máquina","Dia","Minutos da base","Minutos utilizados","Origem utilizada"],[(r,dt(d),data["base_calendar"].get((r,d)),v,"FORJA" if ("calendar",r,d) in local else "Base fictícia") for (r,d),v in sorted(data["calendar"].items()) if first<=d<=last]))
    finished={k:k+" — "+v["name"]+" ("+v["unit"]+")" for k,v in snap["data"]["products"].items() if v["kind"]=="finished" and v["planning_enabled"]}
    body+=section("2. Quanto esperamos vender?",form("forecast",finished),"Informe a previsão TOTAL de um produto no dia, na unidade cadastrada. Substitui a previsão da base, não soma. Na Alfa afeta projeção comercial; na Beta previsão isolada não gera produção.")
    body+=section("Previsão — confira o que será usado",table(["Produto","Dia","Quantidade da base","Quantidade utilizada","Origem utilizada"],[(k,dt(d),data["base_forecast"].get((k,d)),v,"FORJA" if ("forecast",k,d) in local else "Base fictícia") for (k,d),v in sorted(data["forecast"].items())]))
    body+=routing_forms(data,hidden)
    body+=section("Histórico de alterações locais",table(["Cadastro","Chave","Dia","Antes (local)","Depois (local)","Motivo","Registro UTC"],[("Calendário" if k=="calendar" else "Previsão",item,dt(d),old,new,reason,stamp) for k,item,d,old,new,reason,stamp in audit]),"Voltar à origem remove somente o valor local. Sem autenticação: responsável é texto informado, não identidade verificada.")
    return body

CSS += """textarea,input[type=date],input[type=number],input[name=reason],input[name=item],input[name=value]{background:#24291f;color:#f0efe8;border:1px solid #474c40;border-radius:6px;padding:10px;font:inherit}button.secondary{background:#34392f;color:#e8e7df}"""

CSS += CSS_FLOW

def render_diagnostic(data,company,view,scenario,sku,token,audit,message):
    labels={"calculated":"Calculado","partial":"Parcial","blocked":"Bloqueado","not_run":"Não executado"}
    body=section("Situação dos cálculos",table(["Etapa","Situação","Motivo"],[(STAGE_NAMES[k],labels[r["status"]],r["detail"]) for k,r in data["stages"].items()]),"Um cálculo bloqueado nunca será apresentado como zero. A FORJA continua disponível para diagnóstico.")
    body+=section("Origem dos dados",table(["Tabela lógica","Fonte física","Leitura","Registros ativos","Excluídos","Detalhe"],[(r["alias"],r["source"],"Disponível" if r["status"]=="readable" else "Falhou",r["active"],r["deleted"],r["detail"]) for r in data["sources"]]),"Leitura do fixture, não homologação do ERP. Zero registros não prova que a carteira real esteja vazia.")
    if data["analysis"] is not None:
        a=data["analysis"]
        p=a["scenario_plan"] if scenario in ("negotiation_only","negotiation_and_residual_new") else a["original_plan"]
        body+=section("Materiais — cálculo disponível",purchase_bars(a["new_purchase_comparison"])+table(["Material","Quantidade","Unidade","Emitir até","Receber até"],[(r["sku"],r["quantity"],r["unit"],dt(r["release_date"]),dt(r["receipt_date"])) for r in p["proposals"] if r["kind"]=="purchase"]),"Necessidades teóricas. Não garantem capacidade nem entregas.")
    if data["history"] is not None:
        body+=section("Histórico — cálculo disponível",history_bars(data["history"]),"Amostra conciliada, não OTIF contratual.")
    if data["analysis"] is not None and "screens" in data["analysis"]:
        body+=section("Capacidade — cálculo disponível",scenario_bars(data["analysis"]["screens"]),"A origem pode estar parcial e coberta por cadastro local. Verifique as pendências.")
    if view=="complements" and data["snapshot"] is not None and data["analysis"] is not None:
        body+=complement_page(data,company,scenario,sku,token,audit,message)
    if view=="manual":
        body+=section("Manual","".join(chapter_html(k) for k in CHAPTERS))
    nav="".join('<a class="'+("active" if k==view else "")+'" href="'+esc(query(company,k,scenario,sku))+'">'+esc(v)+"</a>" for k,v in VIEWS.items())
    switch='<form method="get" action="/"><input type="hidden" name="view" value="diagnostic"><label>Empresa<select name="company">'+options(COMPANIES,company)+'</select></label><button>Consultar</button></form>'
    return ('<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>FORJA | Diagnóstico</title><style>'+CSS+'</style></head><body><aside><div class="brand">FORJA</div><nav>'+nav+'</nav></aside><main><h1>Diagnóstico dos dados</h1><p>'+esc(COMPANIES[company])+'</p>'+switch+'<p class="notice">AMBIENTE DE SIMULAÇÃO · Base sintética · Protheus somente leitura. Nenhum cálculo ausente é substituído por resultado inventado.</p>'+body+'</main></body></html>')

def handler(datasets,store=None):
    token=secrets.token_urlsafe(32) if store else ""
    lock=RLock()
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            if not store or self.path!="/cadastros":
                self.send_error(404)
                return
            try:
                host=self.headers.get("Host","")
                allowed={"127.0.0.1:"+str(self.server.server_port),"localhost:"+str(self.server.server_port)}
                if host not in allowed or (self.headers.get("Origin") and self.headers["Origin"]!="http://"+host):
                    self.send_error(403)
                    return
                length=int(self.headers.get("Content-Length","0"))
                if not 0<length<=65536 or self.headers.get_content_type()!="application/x-www-form-urlencoded":
                    self.send_error(400)
                    return
                values=parse_qs(self.rfile.read(length).decode("utf-8"),keep_blank_values=True,max_num_fields=20)
                field=lambda name:values.get(name,[""])[0]
                if not secrets.compare_digest(field("token"),token):
                    self.send_error(403)
                    return
                company,scenario,sku=field("company"),field("scenario"),field("sku")
                if company not in datasets or scenario not in SCENARIOS or datasets[company]["snapshot"] is None or sku not in datasets[company]["snapshot"]["data"]["products"]:
                    self.send_error(400)
                    return
                with lock:
                    current=datasets[company]
                    kind=field("kind")
                    entries=store.read(company)
                    local=store.read_routing(company)
                    if kind in ("resource","route"):
                        local,change=routing_candidate(current,local,kind,field("item"),field("value"),field("operation"),field("reason"))
                        refreshed=load_company(company,entries,local)
                        if not refreshed["local_routing_valid"]:
                            raise ConfigurationError("Cadastro não salvo: "+refreshed["stages"]["capacity"]["detail"])
                        for stage in ("normalization","materials","history"):
                            if current["stages"][stage]["status"]=="calculated" and refreshed["stages"][stage]["status"]!="calculated":
                                raise ConfigurationError("Cadastro não salvo: "+refreshed["stages"][stage]["detail"])
                        store.save_routing(company,change)
                    else:
                        changes=changes_from_form(current,kind,field("item"),field("start"),field("end"),field("value"),field("reason"),field("operation"))
                        updated=merge(entries,changes)
                        refreshed=load_company(company,updated,local)
                        affected="capacity" if kind=="calendar" else "materials"
                        # Permit gradual filling of a missing calendar; validate
                        # that the local values were actually accepted.
                        if kind=="calendar":
                            actual={(r["item"],r["day"]):r["value"] for r in refreshed["complements"] if r["kind"]=="calendar"}
                            if not refreshed["local_routing_valid"] or any(actual.get((r["item"],r["day"]))!=r["value"] for r in changes):
                                raise ConfigurationError("Cadastro não salvo: "+refreshed["stages"][affected]["detail"])
                        elif refreshed["stages"][affected]["status"]!="calculated":
                            raise ConfigurationError("Cadastro não salvo: "+refreshed["stages"][affected]["detail"])
                        for stage in ("normalization","materials","history"):
                            if current["stages"][stage]["status"]=="calculated" and refreshed["stages"][stage]["status"]!="calculated":
                                raise ConfigurationError("Cadastro não salvo: "+refreshed["stages"][stage]["detail"])
                        store.save(company,changes)
                    datasets[company]=refreshed
                self.send_response(303)
                self.send_header("Location",query(company,"complements",scenario,sku)+"&saved=1")
                self.end_headers()
            except (ConfigurationError,ValueError,UnicodeError) as exc:
                payload=("<!doctype html><html lang='pt-BR'><meta charset='utf-8'><title>Cadastro não salvo</title><h1>Cadastro não salvo</h1><p>"+esc(str(exc))+"</p><p><a href='/'>Voltar à FORJA</a></p></html>").encode("utf-8")
                self.send_response(400)
                self.send_header("Content-Type","text/html; charset=utf-8")
                self.send_header("Content-Length",str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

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
            snapshot=datasets[company]["snapshot"]
            if snapshot is not None and sku not in snapshot["data"]["products"]:
                self.send_error(400,"SKU invalido")
                return
            with lock:
                payload=render(datasets[company],company,view,scenario,sku,q.get("question",[""])[0][:500],token,store.audit(company) if store and view=="complements" else (), "Cadastro salvo e cenário recalculado." if q.get("saved")==["1"] else "").encode("utf-8")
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
    parser.add_argument("--cadastros",type=Path,default=ROOT/"forja_cadastros.sqlite")
    args=parser.parse_args()
    store=Store(args.cadastros)
    datasets={company:load_company(company,store.read(company),store.read_routing(company)) for company in COMPANIES}
    with ThreadingHTTPServer(("127.0.0.1",args.port),handler(datasets,store)) as server:
        print("FORJA | Central de decisões: http://127.0.0.1:"+str(server.server_port),flush=True)
        print("Dados sintéticos; Ctrl+C para encerrar.",flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass

if __name__=="__main__":
    main()
