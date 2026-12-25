"""Historical industrial variance, with reconciled closed OP good output.

Actual inputs are locally supplied, source-backed facts, not inferred from
current BOM, standard yield or future planning. No financial postings.
"""
from collections import defaultdict
from datetime import date
from decimal import Decimal
from normalizer import require,qty,text

ZERO=Decimal(0)
AXES=("material_usage","material_price","ordinary_conversion","rework","disposal")

def iso(x):
    require(isinstance(x,str),"Data histórica inválida")
    return date.fromisoformat(x).isoformat()

def evaluate(data,raw):
    if raw is None:
        return None
    s=data["snapshot"]
    h=data.get("history")
    require(h is not None and h["company_id"]==s["company_id"] and h["cutoff_exclusive"]==s["snapshot_date"],"Histórico conciliado indisponível")
    require(isinstance(raw,dict) and set(raw)=={"company_id","as_of","currency","period_start","source","orders","scope_complete"},"Contrato de perdas industriais inválido")
    require(raw["company_id"]==s["company_id"] and raw["as_of"]==s["snapshot_date"] and raw["currency"]=="BRL","Empresa/corte/moeda divergente")
    start=iso(raw["period_start"])
    cutoff=s["snapshot_date"]
    require(start<cutoff and type(raw["scope_complete"]) is bool,"Período ou declaração de cobertura inválida")
    source=text(raw["source"],"Fonte do estudo")
    require(isinstance(raw["orders"],list),"OPs históricas inválidas")
    products=s["data"]["products"]
    eligible={x["id"]:x for x in h["orders"] if x["kind"]=="manufacture" and x["eligible_closed_cohort"] and x["completed"]>ZERO and x["last_posting"] is not None and start<=x["last_posting"]<cutoff}
    seen=set()
    evidence=set()
    def ref(x):
        x=text(x,"Identificador de evidência")
        require(x not in evidence,"Evidência de linha reutilizada: "+x)
        evidence.add(x)
        return x
    def amount(x,label):
        v=qty(x,label)
        require(v==v.quantize(Decimal(".01")),label+": informe centavos de BRL")
        return v
    rows=[]
    for row in raw["orders"]:
        require(isinstance(row,dict) and set(row)=={"op_id","sku","unit","completed_on","baseline_approved_on","baseline_source","source","evidence","quantities","standard_yield","materials","conversion","materials_complete_attested"},"OP histórica incompleta")
        key=text(row["op_id"],"OP")
        require(key in eligible and key not in seen,"OP não conciliada, fora do período ou duplicada: "+key)
        seen.add(key)
        op=eligible[key]
        sku=op["sku"]
        require(row["sku"]==sku and sku in products and row["unit"]==products[sku]["unit"],"SKU/UM da OP divergente")
        when=iso(row["completed_on"])
        require(when==op["last_posting"],"Data final não concilia com SD3")
        baseline=iso(row["baseline_approved_on"])
        require(baseline<=op["start"],"Padrão aprovado depois do início planejado da OP")
        baseline_src=text(row["baseline_source"],"Fonte padrão histórico")
        row_src=text(row["source"],"Fonte de apontamento")
        ev=ref(row["evidence"])
        qraw=row["quantities"]
        names=("started","first_pass_good","direct_scrap","sent_to_rework","rework_recovered","rework_scrap")
        require(isinstance(qraw,dict) and set(qraw)==set(names),"Quantidades de rendimento incompletas")
        q={k:qty(qraw[k],k) for k in names}
        require(q["started"]>ZERO and q["started"]==q["first_pass_good"]+q["direct_scrap"]+q["sent_to_rework"],"Balanço de primeira passagem divergente")
        require(q["sent_to_rework"]==q["rework_recovered"]+q["rework_scrap"],"Retrabalho ainda aberto ou divergente")
        good=q["first_pass_good"]+q["rework_recovered"]
        scrap=q["direct_scrap"]+q["rework_scrap"]
        require(good==op["completed"]==op["movement_total"] and good+scrap==q["started"],"Saída boa não concilia com OP/SD3")
        target=qty(row["standard_yield"],"Rendimento padrão",Decimal("0.000000001"))
        require(target<=1,"Rendimento padrão superior a 100%")
        require(row["materials_complete_attested"] is True and isinstance(row["materials"],list) and bool(row["materials"]),"Conciliação integral de materiais obrigatória")
        materials=[]
        material_ids=set()
        usage=price=actual_material=standard_material=ZERO
        for m in row["materials"]:
            require(isinstance(m,dict) and set(m)=={"sku","unit","actual_quantity","actual_cost","standard_quantity_per_good","standard_unit_cost","evidence","source"},"Material histórico incompleto")
            code=text(m["sku"],"Componente")
            require(code in products and code!=sku and code not in material_ids and m["unit"]==products[code]["unit"],"Componente/UM inválido ou duplicado")
            material_ids.add(code)
            actual=qty(m["actual_quantity"],"Consumo líquido real")
            actual_cost=amount(m["actual_cost"],"Custo líquido do consumo")
            require(actual>ZERO or actual_cost==ZERO,"Custo de material sem quantidade")
            allowed=good*qty(m["standard_quantity_per_good"],"Consumo padrão por saída boa")
            rate=qty(m["standard_unit_cost"],"Custo unitário padrão histórico")
            std=allowed*rate
            u=(actual-allowed)*rate
            p=actual_cost-actual*rate
            require(actual_cost-std==u+p,"Conciliação de variância de material falhou")
            usage+=u
            price+=p
            actual_material+=actual_cost
            standard_material+=std
            materials.append({"sku":code,"unit":m["unit"],"actual_quantity":actual,"allowed_quantity":allowed,
                              "actual_cost":actual_cost,"standard_cost":std,"usage_variance":u,"price_variance":p,
                              "evidence":ref(m["evidence"]),"source":text(m["source"],"Fonte material")})
        c=row["conversion"]
        require(isinstance(c,dict) and set(c)=={"standard_per_good","ordinary_actual","rework_actual","disposal_actual","evidence","source","no_overlap_attested"} and c["no_overlap_attested"] is True,"Conversão/retrabalho/descarte sem segregação")
        std_conv=good*qty(c["standard_per_good"],"Conversão padrão por saída boa")
        ordinary=amount(c["ordinary_actual"],"Conversão ordinária real")
        rework=amount(c["rework_actual"],"Conversão adicional de retrabalho")
        disposal=amount(c["disposal_actual"],"Despesa adicional de descarte")
        require(q["sent_to_rework"]>ZERO or rework==ZERO,"Custo de retrabalho sem quantidade")
        require(scrap>ZERO or disposal==ZERO,"Custo de descarte sem refugo")
        axes={"material_usage":usage,"material_price":price,"ordinary_conversion":ordinary-std_conv,"rework":rework,"disposal":disposal}
        actual_total=actual_material+ordinary+rework+disposal
        standard_total=standard_material+std_conv
        variance=actual_total-standard_total
        require(variance==sum(axes.values(),ZERO),"Conciliação de variância da OP falhou")
        rows.append({"op_id":key,"sku":sku,"unit":row["unit"],"completed_on":when,"quantities":{**q,"good":good,"scrap":scrap},
                     "first_pass_yield":q["first_pass_good"]/q["started"],"final_yield":good/q["started"],"standard_yield":target,
                     "excess_scrap_reference":scrap-q["started"]*(1-target),
                     "actual_cost":actual_total,"standard_cost":standard_total,"variance":variance,"axes":axes,"materials":materials,
                     "baseline_approved_on":baseline,"baseline_source":baseline_src,"source":row_src,"evidence":ev,
                     "conversion_evidence":ref(c["evidence"]),"conversion_source":text(c["source"],"Fonte conversão"),
                     "output_movements":op["movements"]})
    uncovered=sorted(set(eligible)-seen)
    require(not raw["scope_complete"] or not uncovered,"Cobertura declarada integral com OPs não avaliadas: "+", ".join(uncovered))
    by_sku=defaultdict(lambda:{"started":ZERO,"good":ZERO,"scrap":ZERO,"rework":ZERO,"first_pass_good":ZERO})
    for row in rows:
        x=by_sku[row["sku"]]
        for k in ("started","good","scrap","first_pass_good"):
            x[k]+=row["quantities"][k]
        x["rework"]+=row["quantities"]["sent_to_rework"]
    for sku,x in by_sku.items():
        x["unit"]=products[sku]["unit"]
        x["final_yield"]=x["good"]/x["started"]
        x["first_pass_yield"]=x["first_pass_good"]/x["started"]
    axes={k:sum((x["axes"][k] for x in rows),ZERO) for k in AXES}
    net=sum((x["variance"] for x in rows),ZERO)
    require(net==sum(axes.values(),ZERO),"Conciliação total de variância falhou")
    return {"company_id":s["company_id"],"period_start":start,"cutoff_exclusive":cutoff,"source":source,
            "coverage":"eligible_closed_cohort_complete" if raw["scope_complete"] else "partial_sample",
            "eligible_orders":len(eligible),"evaluated_orders":len(rows),"uncovered_orders":uncovered,"orders":rows,"by_sku":dict(by_sku),
            "axes":axes,"actual_cost":sum((x["actual_cost"] for x in rows),ZERO),"standard_cost":sum((x["standard_cost"] for x in rows),ZERO),
            "net_variance":net,"unfavorable_order_variances":sum((max(ZERO,x["variance"]) for x in rows),ZERO),
            "favorable_order_variances":sum((min(ZERO,x["variance"]) for x in rows),ZERO),"roi_eligible":False,
            "limitations":["Cobertura refere-se só à coorte fechada conciliada; OPs abertas, não conciliadas e sem apontamento ficam fora.",
                           "Consumo, custos e qualidade são informados com evidência e declaração; não são extraídos automaticamente de movimentos de consumo/contabilidade.",
                           "Refugo e retrabalho físicos não são monetizados novamente: custo de material já inclui consumo líquido. Retrabalho e descarte monetários são parcelas adicionais segregadas.",
                           "Desvio assinado contra padrão histórico aprovado, não prejuízo contábil nem economia realizada. Não somar com perdas registradas ou ROI.",
                           "Modelo de unidades homogêneas e retrabalho encerrado em uma classificação final; não cobre coprodutos, múltiplos ciclos, WIP ou rendimento de massa variável."]}

def show(report):
    from financial import money
    print("PERDAS INDUSTRIAIS |",report["company_id"],report["period_start"],"até",report["cutoff_exclusive"],"(exclusivo)")
    print("Cobertura:",report["coverage"],report["evaluated_orders"],"/",report["eligible_orders"])
    for x in report["orders"]:
        print(x["op_id"],x["sku"],"| saída boa:",x["quantities"]["good"],"| refugo:",x["quantities"]["scrap"],"| retrabalho:",x["quantities"]["sent_to_rework"],"| rendimento final:",str(x["final_yield"]*100)+"%")
        print("  custo observado informado",money(x["actual_cost"]),"| padrão",money(x["standard_cost"]),"| desvio",money(x["variance"]))
        print("  ",{k:money(v) for k,v in x["axes"].items()})
    print("DESVIO LÍQUIDO DA AMOSTRA:",money(report["net_variance"]),"| desfavoráveis:",money(report["unfavorable_order_variances"]),"| favoráveis:",money(report["favorable_order_variances"]))
    for x in report["limitations"]:
        print("-",x)
