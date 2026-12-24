"""Mapa de implantação e rastreabilidade das OPs do cenário sintético."""
from collections import defaultdict
from route_sources import operations
from decimal import Decimal

# Ordem de implantação; nenhuma etapa declara homologação de ERP real.
STEPS=(
("empresa","Definir como a empresa planeja","PCP / TI","Estratégia, filial, horizonte e classificação de armazéns e situações.","Perfil FORJA; SX3/SX6 e compartilhamento a validar.","Sem regras, o sistema não sabe quais dados usar."),
("produtos","Cadastrar o que a fábrica usa","Cadastro / PCP","Produtos, unidades, prazo, lote e segurança.","SB1/SBZ; MATA010; NNR para locais.","Sem produto ou unidade correta, não calcule quantidades."),
("estrutura","Cadastrar a receita de cada produto","Engenharia","Componentes, consumo, vigência e quantidade base da estrutura.","SG1; PCPA200. Validar quantidade base, perdas e unidades.","Sem estrutura válida, não calcule o consumo de uma OP não explodida."),
("recursos","Informar onde e como fabricar","Engenharia / PCP","Operações, recurso principal, alternativas, linha, tempo e preparação.","MATA610, MATA632; SG2.G2_LINHAPR, G2_TPLINHA, G2_ROTALT.","Sem roteiro, não confirme capacidade."),
("calendario","Informar quando a máquina trabalha","PCP","Calendário, feriados, turnos e paradas.","MATA780 e exceções; ou Cadastros FORJA.","Sem minutos disponíveis conhecidos, não aprove a fabricação."),
("demanda","Informar o que precisa ser produzido","PCP / Comercial","Alfa: plano mestre de OPs. Beta: carteira de vendas.","SC2 / MATA650; SC5 e SC6; previsão opcional conforme estratégia.","Sem demanda confiável, não interprete ausência de necessidade como zero."),
("ordens","Separar OPs por situação","PCP","Identificar planejada, prevista com empenho, firme, iniciada e encerrada; saldo restante.","SC2.C2_TPOP, C2_DATRF, C2_QUANT, C2_QUJE; SD3/SH6; SD4 e empenho previsto B2_QEMPPRE.","Sem classificação confiável, risco de duplicar ou omitir consumo."),
("estoque","Conferir o que temos e o que já está reservado","Estoque / PCP","Saldo físico elegível, locais excluídos e empenhos restantes.","SB2, SD4; validar lotes, reservas, empenhos previstos e armazéns.","Sem saldo e compromisso confiáveis, não calcule disponibilidade."),
("compras","Conferir o que vai chegar","Compras","Saldo de pedido, data prevista, confirmação, bloqueio e encerramento.","SC7 / MATA121; SC1 não é recebimento; SD1 para entradas.","Pedido pendente não conta como recebimento confirmado."),
("materiais","Calcular o que falta e quando","FORJA / Compras","Explosão virtual quando comprovadamente necessária; descontar estoque e ordens existentes.","SG1, SC2, SD4, SB2, SC7; cálculo FORJA.","Não reexplodir empenhos já representados; não duplicar compras."),
("capacidade","Verificar se a produção pode começar","FORJA / PCP","Material disponível e tempo de máquina; avaliar alternativas.","SG2, calendário e motor FORJA. MATA690 é referência nativa.","Sem capacidade ou material, não gerar entrada fictícia."),
("acoes","Decidir o que fazer e acompanhar","Compras / PCP","Negociar, comprar, rever datas, quantidades ou encerramentos.","Carteira de ações FORJA; ajuste autorizado no Protheus.","Simulação não é confirmação. Recalcular após alteração."),
("execucao","Conferir o que aconteceu","Produção / Recebimento","Apontamentos, entradas e reconciliação de quantidades e datas.","SD3, SH6 quando aplicável, SD1; rotinas de apontamento.","Histórico inconsistente não deve alterar parâmetros."),
)

def readiness(data):
    """Evidence of current demonstration, not a real ERP readiness certificate."""
    s=data["snapshot"]
    d=s["data"]
    routes=data["routes"]
    calendar=data["calendar"]
    make=[k for k,p in d["products"].items() if p["kind"]!="raw" and p["planning_enabled"]]
    missing_routes=[k for k in make if k not in routes]
    dates=[r["date"] for r in next(iter(data["analysis"]["original_plan"]["inventory"].values()))["days"]]
    missing_calendar=[(r,day) for r in data["resources"] for day in dates if (r,day) not in calendar]
    return {
        "empresa":("ok",s["planning_strategy"]+"; "+str(len(d["products"]))+" produtos no perfil fictício."),
        "produtos":("ok",str(len(d["products"]))+" produtos normalizados; unidades e parâmetros lidos."),
        "estrutura":("ok",str(len(d["bom"]))+" vínculos de estrutura no horizonte; cálculo do cenário concluído."),
        "recursos":("pendente" if missing_routes else "limitado",("Sem roteiro: "+", ".join(missing_routes)) if missing_routes else "Roteiros lidos conforme política; versão e autorização nativas ainda precisam de homologação."),
        "calendario":("pendente" if missing_calendar else "ok",str(len(missing_calendar))+" dias/recurso sem cadastro." if missing_calendar else "Calendário disponível para os recursos da demonstração; alterações locais são identificadas."),
        "demanda":("ok",str(len(d.get("planned_production",[])))+" OPs mestre e "+str(len(d["sales"]))+" itens de venda ativos."),
        "ordens":("limitado","Classificação sintética por situação; empenhos previstos nativos ainda não homologados."),
        "estoque":("limitado","Saldos e empenhos do fixture conciliados; validade, qualidade e reservas adicionais ainda limitadas."),
        "compras":("limitado",str(len(d["confirmed_receipts"]))+" recebimentos confirmados e "+str(len(d["pending_purchases"]))+" compras pendentes; confirmação real a mapear."),
        "materiais":("ok",str(len(data["analysis"]["original_plan"]["proposals"]))+" propostas teóricas calculadas."),
        "capacidade":("limitado","Verificação diária com operações e recursos autorizados; sem sequência intradiária."),
        "acoes":("limitado","Recomendações e negociação simulada; sem aprovação persistida ou escrita ERP."),
        "execucao":("limitado",str(sum(bool(r["issues"]) for r in data["history"]["orders"]))+" ordens com divergências históricas para revisar."),
    }

def trace(data,scenario):
    """OP -> direct material requirements with original evidence references."""
    a=data["analysis"]
    p=a["scenario_plan"] if scenario in ("negotiation_only","negotiation_and_residual_new") else a["original_plan"]
    screen=a["screens"][scenario]
    demands=defaultdict(list)
    kinds={"existing_op_commitment":"Empenho registrado (SD4)",
           "planned_parent":"Consumo virtual da OP mestre (SG1)",
           "proposed_parent":"Consumo da nova OP sugerida (SG1)"}
    for sku,inv in p["inventory"].items():
        for row in inv["days"]:
            for ev in row["demand_sources"]:
                origin=ev["origin"]
                if origin not in kinds:
                    continue
                prefix={"existing_op_commitment":"existing/","planned_parent":"planned/","proposed_parent":""}[origin]
                demands[prefix+ev["ref"]].append({"sku":sku,"date":row["date"],"quantity":ev["quantity"],"unit":inv["unit"],"source":kinds[origin]})
    rows=[]
    for job in sorted(screen["orders"],key=lambda r:(r["start"],r["id"])):
        route=data["routes"].get(job["sku"])
        first_op=operations(route)[0] if route else None
        rows.append({"id":job["id"],"sku":job["sku"],"quantity":job["quantity"],"start":job["start"],"finish":job["finish"],
                     "origin":job["origin"],"status":job["status"],"reasons":job["reasons"],
                     "resource":job.get("resource") or (first_op["alternatives"][0]["resource"] if first_op else None),"operation":first_op["id"] if first_op else None,
                     "assignments":job.get("operations",[]),
                     "materials":sorted(demands[job["id"]],key=lambda r:(r["date"],r["sku"]))})
    return rows
