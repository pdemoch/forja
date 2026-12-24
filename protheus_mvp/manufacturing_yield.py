"""Opt-in homogeneous manufacturing yield in good-output units.

Existing remaining commitments are ERP facts; never explode them again.
Gross process quantity is used for planned/proposed BOM and resource load.
"""
from decimal import Decimal,ROUND_CEILING
from normalizer import require,qty,text

ONE=Decimal(1)

def apply_policy(profile,products):
    raw=profile.get("production_yield")
    if raw is None:
        return
    require(isinstance(raw,dict) and set(raw)=={"items"} and isinstance(raw["items"],dict),"Política de rendimento inválida")
    for sku,x in raw["items"].items():
        require(sku in products and products[sku]["kind"] in ("finished","intermediate"),"Rendimento exige SKU fabricado")
        p=products[sku]
        require(isinstance(x,dict) and set(x)=={"unit","yield_rate","process_multiple","bom_basis","existing_capacity_basis","source"},"Política incompleta: "+sku)
        require(x["unit"]==p["unit"],"Unidade de rendimento divergente: "+sku)
        rate=qty(x["yield_rate"],sku+" rendimento",Decimal("0.000000001"))
        require(rate<=ONE,"Rendimento superior a 100%: "+sku)
        require(x["bom_basis"]=="gross_started","BOM deve ser homologada por unidade iniciada")
        require(x["existing_capacity_basis"]=="remaining_good","Base de quantidade remanescente da OP não homologada")
        p["yield_policy"]={"rate":rate,"process_multiple":qty(x["process_multiple"],sku+" múltiplo bruto",Decimal("0.000000001")),
                           "source":text(x["source"],"Origem do rendimento"),"unit":p["unit"]}

def details(item,good):
    policy=item.get("yield_policy")
    if policy is None:
        return {}
    rate=policy["rate"]
    multiple=policy["process_multiple"]
    gross=(good/rate/multiple).to_integral_value(rounding=ROUND_CEILING)*multiple
    # The rounded gross may imply extra good output. Keep the order target
    # frozen and do not credit hypothetical extra good units to inventory.
    expected=gross*rate
    require(expected>=good,"Rendimento não cobre saída alvo")
    return {"process_quantity":gross,"yield_rate":rate,"expected_scrap_quantity":gross-expected,
            "uncredited_good_quantity":expected-good,"process_unit":policy["unit"],"yield_source":policy["source"]}

def process_quantity(item,good):
    return details(item,good).get("process_quantity",good)
