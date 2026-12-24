"""Respostas por regras, dados calculados e capítulos do manual. Sem LLM."""
import unicodedata
from manual import CHAPTERS
from route_sources import describe as describe_routes

def clean(s):
    return "".join(c for c in unicodedata.normalize("NFD",s.lower()) if unicodedata.category(c)!="Mn")

def answer(data,scenario,sku,question):
    q=clean(question)
    a=data["analysis"]
    snap=data["snapshot"]
    check=a["screens"][scenario]
    p=a["scenario_plan"] if scenario in ("negotiation_only","negotiation_and_residual_new") else a["original_plan"]
    products=snap["data"]["products"]
    named=[k for k in products if clean(k) in q]
    if named:
        sku=named[0]
    if any(k in q for k in ("cadastrar roteiro","cadastro de roteiro","cadastrar maquina","cadastro de recurso")):
        return "Como cadastrar máquinas e roteiros?",[],"roteiro_local"
    if any(k in q for k in ("linha de producao","roteiro","recurso alternativo","g2_linhapr","g2_t linha","g2_tplinha","g2_rotalt")):
        return "Onde o produto é fabricado?",["{}: operação {} (etapa {}), recurso {}, preferência {}.".format(k,op,seq,res,priority) for k,seq,op,priority,res,_,_ in describe_routes(data.get("routes",{})) if not named or k==sku],"linhas"
    if any(k in q for k in ("fluxo","passo a passo","como rodar","pre-requisito")):
        return "Qual é o caminho do planejamento?",["Abra Fluxo do processo para conferir as etapas e as pendências."],"fluxo"
    if any(k in q for k in ("calendario","cadastro complementar","preencher","feriado","manutencao")):
        return "Como preencher o que falta?",["{} registros locais ativos no horizonte.".format(len(data.get("complements",[])))],"cadastros"
    if any(k in q for k in ("standard","padrao","extern","obrigator","campo","origem","protheus","sx3","configur")):
        return "De onde vêm os dados?",[],"fontes"
    if any(k in q for k in ("mts","explos","prevista","empenh","plano mestre")):
        return "Como esta empresa planeja?",[],"mts" if snap["planning_strategy"]=="MTS" else "mto"
    if any(k in q for k in ("histor","lead","fornecedor","prazo cadastrado")):
        rows=[r for r in data["history"]["indicators"] if r["kind"]=="purchase" and (not named or r["sku"]==sku)]
        return "O que o histórico mostra?",["{} / {}: {} de {} ordens completas no prazo atual. Prazo observado: {}; cadastrado: {}; {} entregas completas.".format(r["sku"],r["supplier"],r["on_time_full"],r["eligible_closed"],r["observed_lead_median"],r["configured_supplier_lead"],r["lead_samples"]) for r in rows],"historico"
    if any(k in q for k in ("compr","negoci","pedido","antecip","posterg")):
        facts=["Negociar {} de {} no pedido {}, para {}. É uma hipótese.".format(r["quantity"],r["sku"],r["order_id"],r["due"]) for r in a["allocations"] if not named or r["sku"]==sku]
        facts += ["{}: novas compras de {} para {} {} se a negociação for aceita.".format(r["sku"],r["original"],r["remaining"],r["unit"]) for r in a["new_purchase_comparison"] if not named or r["sku"]==sku]
        return "O que negociar ou comprar?",facts,"compras"
    if any(k in q for k in ("produ","ordem","maquina","capacidad","bloque","pcp","hoje","prioridade","fazer")) or not q.strip():
        blocked=[r for r in check["orders"] if r["status"]=="blocked" and (not named or r["sku"]==sku)]
        facts=["{} ordens não passam na verificação do cenário selecionado.".format(len(blocked))]
        for r in sorted(blocked,key=lambda x:(x["start"],x["id"]))[:5]:
            reasons=["falta {} de {}".format(x["shortage"],x["sku"]) for x in r["reasons"] if x["type"]=="material_shortage"]
            reasons+=["falta tempo em "+x["resource"] for x in r["reasons"] if x["type"]=="capacity_shortage"]
            facts.append("{}: {} em {}; {}.".format(r["id"],r["sku"],r["start"],", ".join(reasons) or "conferir a tela Produção"))
        return "O que merece atenção primeiro?",facts,"producao"
    if any(k in q for k in ("estoque","ruptura","saldo","falta","desabastec")) or named:
        r=p["inventory"][sku]
        return "Quando falta "+sku+"?",["Estoque físico inicial: {} {}.".format(snap["data"]["stock"][sku]["physical"],r["unit"]),"Primeiro saldo negativo: {}.".format(r["exposure_first_shortage"] or "nenhum no horizonte"),"Maior falta acumulada: {} {}.".format(r["max_exposure_deficit"],r["unit"])],"estoque"
    return "Ainda não consigo responder com segurança.",["Pergunte sobre compras, produção, estoque, histórico ou origem dos dados."],"inicio"
