"""Explicit source quantity units -> SKU planning base unit.

One factor per SKU/source unit. Conversion happens once in the mapped
Reader, including historical movement reads. Never infer units from labels.
"""
from decimal import Decimal, localcontext
from normalizer import require,qty,text

ONE=Decimal(1)
# For BOM, quantity means component units per ONE BASE parent unit.
GROUPS={
    "SB2":("B2_COD",("B2_QATU","B2_QEMP","B2_RESERVA")),
    "SB8":("B8_PRODUTO",("B8_SALDO",)),
    "SG1":("G1_COMP",("G1_QUANT",)),
    "SC2":("C2_PRODUTO",("C2_QUANT","C2_QUJE")),
    "SD4":("D4_COD",("D4_QUANT",)),
    "SC6":("C6_PRODUTO",("C6_QTDVEN","C6_QTDENT")),
    "SC4":("C4_PRODUTO",("MVP_FORECAST_QTY",)),
    "SC7":("C7_PRODUTO",("C7_QUANT","C7_QUJE")),
    "SC1":("C1_PRODUTO",("C1_QUANT","C1_QUJE")),
    "SD1":("D1_COD",("D1_QUANT",)),
    "SD3":("D3_COD",("D3_QUANT",)),
}

class Converter:
    def __init__(self,profile):
        self.items={}
        self.tables={}
        self.bases=None
        raw=profile.get("unit_conversion")
        if raw is None:
            return
        require(isinstance(raw,dict) and set(raw)=={"items","tables"},"Contrato de unidades inválido")
        require(isinstance(raw["items"],dict) and bool(raw["items"]) and isinstance(raw["tables"],dict) and bool(raw["tables"]),"Informe itens e fontes de unidade")
        for sku,x in raw["items"].items():
            require(isinstance(x,dict) and set(x)=={"base_unit","factors","source"},"Conversão incompleta: "+sku)
            base=text(x["base_unit"],"Unidade base")
            require(isinstance(x["factors"],dict) and bool(x["factors"]),"Informe fatores alternativos")
            factors={}
            for k,v in x["factors"].items():
                unit=text(k,"Unidade de origem")
                require(unit==k and unit!=base,"Unidade alternativa inválida ou igual à base")
                factor=qty(v,"Fator "+sku+"/"+unit,Decimal("0.000000001"))
                require(factor<=Decimal("1000000000"),"Fator fora do limite")
                factors[unit]=factor
            self.items[text(sku,"SKU")]={"base_unit":base,"factors":factors,"source":text(x["source"],"Fonte de conversão")}
        for alias,x in raw["tables"].items():
            require(alias in GROUPS,"Fonte sem conversão suportada: "+alias)
            require(isinstance(x,dict) and set(x) in ({"units_by_sku","source"},{"unit_field","source"}),"Configure exatamente uma origem de unidade: "+alias)
            source=text(x["source"],"Origem da unidade")
            if "unit_field" in x:
                key=text(x["unit_field"],"Campo de unidade")
                code,fields=GROUPS[alias]
                require(key not in (code,*fields) and key in profile["tables"][alias]["fields"],"Campo lógico de unidade inválido: "+alias)
                self.tables[alias]={"unit_field":key,"source":source}
            else:
                require(isinstance(x["units_by_sku"],dict),"Unidades por SKU inválidas")
                self.tables[alias]={"units_by_sku":{text(k,"SKU"):text(v,"UM de origem") for k,v in x["units_by_sku"].items()},"source":source}
    def factor(self,sku,unit):
        require(sku in self.bases,"SKU sem unidade base: "+sku)
        if unit==self.bases[sku]:
            return ONE
        require(sku in self.items and unit in self.items[sku]["factors"],"Conversão não homologada: "+sku+"/"+unit+" -> "+self.bases[sku])
        return self.items[sku]["factors"][unit]
    def verify(self,reader):
        if not self.tables or self.bases is not None:
            return
        # Do not overwrite an earlier SB1 diagnostic just to resolve units.
        prior=reader.audit.get("SB1")
        rows=reader.rows("SB1",("B1_COD","B1_UM"))
        if prior is not None:
            reader.audit["SB1"]=prior
        bases={}
        for r in rows:
            sku=text(r["B1_COD"],"SKU")
            require(sku not in bases,"Unidade base ambígua: "+sku)
            bases[sku]=text(r["B1_UM"],"Unidade base SB1")
        for sku,p in self.items.items():
            require(sku in bases and p["base_unit"]==bases[sku],"Unidade base divergente: "+sku)
        self.bases=bases
        for table in self.tables.values():
            for sku,unit in table.get("units_by_sku",{}).items():
                self.factor(sku,unit)
    def expanded(self,alias,fields):
        fields=tuple(fields)
        if alias not in self.tables:
            return fields
        code,quantities=GROUPS[alias]
        if not set(fields)&set(quantities):
            return fields
        extra=[code]
        if "unit_field" in self.tables[alias]:
            extra.append(self.tables[alias]["unit_field"])
        return tuple(dict.fromkeys((*fields,*extra)))
    def convert(self,reader,alias,fields,rows):
        if alias not in self.tables:
            return rows,0
        code,quantities=GROUPS[alias]
        relevant=[k for k in quantities if k in fields]
        if not relevant:
            return rows,0
        self.verify(reader)
        table=self.tables[alias]
        count=0
        for row in rows:
            sku=text(row[code],"SKU "+alias)
            require(sku in self.bases,"SKU sem unidade base: "+sku)
            unit=text(row[table["unit_field"]],"Unidade "+alias) if "unit_field" in table else table["units_by_sku"].get(sku,self.bases[sku])
            factor=self.factor(sku,unit)
            if factor!=ONE:
                for field in relevant:
                    original=qty(row[field],alias+"/"+field,Decimal("-Infinity"))
                    # Exact multiplication, with rejection rather than rounding
                    # when the result exceeds the engine's precision contract.
                    with localcontext() as ctx:
                        ctx.prec=max(28,len(original.as_tuple().digits)+len(factor.as_tuple().digits))
                        value=original*factor
                        exact=value.normalize()
                    require(len(exact.as_tuple().digits)<=28,"Conversão excede precisão do motor: "+sku+"/"+field)
                    row[field]=exact
                count+=1
        return [{k:r[k] for k in fields} for r in rows],count

def extra_fields(profile):
    converter=Converter(profile)
    return {alias:{x["unit_field"]} for alias,x in converter.tables.items() if "unit_field" in x}
