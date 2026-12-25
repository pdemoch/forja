"""Read-only, profile-driven normalization for the synthetic Protheus MVP.

Logical Protheus field names are a contract; physical names and business codes
come from the profile. No recommendations or writes to ERP are made here.
"""
import argparse
import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parent

class ConfigurationError(ValueError):
    pass

def require(condition, message):
    if not condition:
        raise ConfigurationError(message)

def text(value, label):
    require(isinstance(value, str) and bool(value.strip()), label + ": texto ausente ou inválido")
    return value.strip()

def qty(value, label, minimum=Decimal(0)):
    try:
        require(not isinstance(value, bool) and value is not None, label + ": quantidade inválida")
        number = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ConfigurationError(label + ": quantidade inválida") from None
    require(number.is_finite() and number >= minimum, label + ": quantidade fora do intervalo")
    return number

def day(value, label):
    try:
        require(isinstance(value, str) and len(value) == 8 and value.isascii() and value.isdigit(), label + ": data inválida")
        return datetime.strptime(value, "%Y%m%d").date()
    except ValueError:
        raise ConfigurationError(label + ": data inválida (YYYYMMDD)") from None

def code_set(values, label):
    require(isinstance(values, list) and bool(values), label + ": informe ao menos um código")
    result = {text(v, label) for v in values}
    require(len(result) == len(values), label + ": códigos duplicados")
    return result

def role_index(mapping, names, label):
    require(isinstance(mapping, dict) and set(mapping) == set(names), label + ": papéis ausentes ou desconhecidos")
    result = {}
    for name in names:
        for value in code_set(mapping[name], label + "." + name):
            require(value not in result, label + ": código em papéis conflitantes: " + value)
            result[value] = name
    return result

def index_unique(rows, key, label):
    result = {}
    for row in rows:
        k = key(row)
        require(k not in result, label + ": chave duplicada " + str(k))
        result[k] = row
    return result

def ident(value):
    # Quote identifiers, not SQL expressions. Values are always bound separately.
    require(isinstance(value, str) and bool(value) and "\x00" not in value, "Identificador SQL inválido")
    return '"' + value.replace('"', '""') + '"'

SUPPORTED_RULES = {
    "stock_basis": "physical",
    "commitment_source": "SD4_dated_once",
    "forecast_consumption": "max_orders_forecast_same_sku_branch_day",
    "purchase_receipts": "confirmed_only_remaining_qty",
    "requests_are_receipts": False,
    "date_format": "YYYYMMDD",
    "calendar_source": "MVP_CALENDAR",
    "lot_policy": "round_up_multiple",
    "unknown_policy": "block_and_report",
}
REQUIRED = {
    "SB1": ("B1_COD","B1_DESC","B1_TIPO","B1_UM"),
    "SB2": ("B2_COD","B2_LOCAL","B2_QATU","B2_QEMP","B2_RESERVA"),
    "SBZ": ("BZ_COD",),
    "NNR": ("NNR_CODIGO",),
    "SG1": ("G1_COD","G1_COMP","G1_QUANT","G1_INI","G1_FIM"),
    "SC2": ("C2_NUM","C2_ITEM","C2_SEQUEN","C2_PRODUTO","C2_LOCAL","C2_QUANT","C2_QUJE","C2_DATPRI","C2_DATPRF","MVP_STATUS"),
    "SD4": ("D4_OP","D4_COD","D4_LOCAL","D4_QUANT","D4_DATA","MVP_STATUS"),
    "SC5": ("C5_NUM","MVP_STATUS"),
    "SC6": ("C6_NUM","C6_ITEM","C6_PRODUTO","C6_LOCAL","C6_QTDVEN","C6_QTDENT","C6_ENTREG"),
    "SC4": ("C4_PRODUTO","MVP_FORECAST_DATE","MVP_FORECAST_QTY"),
    "SC7": ("C7_NUM","C7_ITEM","C7_PRODUTO","C7_LOCAL","C7_QUANT","C7_QUJE","C7_DATPRF","C7_FORNECE","C7_LOJA","MVP_STATUS"),
    "SC1": ("C1_NUM","C1_ITEM","C1_PRODUTO","C1_LOCAL","C1_QUANT","C1_QUJE","C1_DATPRF","MVP_STATUS"),
}
ROLE_FOR_KIND = {"finished": "sale", "intermediate": "intermediate", "raw": "raw"}

class Reader:
    def __init__(self, connection, profile):
        self.db = connection
        self.tables = profile["tables"]
        self.audit = {}
        from unit_conversion import Converter
        self.converter=Converter(profile)

    def rows(self, alias, fields):
        requested=tuple(fields)
        fields=self.converter.expanded(alias,requested)
        require(alias in self.tables, "Tabela lógica não configurada: " + alias)
        cfg = self.tables[alias]
        source = cfg["source"]
        mapping = cfg["fields"]
        branch = cfg["branch_values"]
        # The first MVP supports one logical planning branch per table. Shared
        # tables may map to a blank physical filial explicitly.
        require(isinstance(branch, list) and len(branch) == 1 and isinstance(branch[0], str),
                alias + ": configure exatamente uma filial física nesta versão")
        deleted = code_set(cfg["deleted_values"], alias + ".deleted_values")
        require(set(fields) <= set(mapping), alias + ": campos lógicos ausentes " + str(sorted(set(fields)-set(mapping))))
        physical = [mapping[f] for f in fields]
        require(len(set(physical)) == len(physical), alias + ": mapeamento físico ambíguo")
        require(isinstance(source, str) and bool(source), alias + ": tabela física inválida")
        available = {r[1] for r in self.db.execute("PRAGMA table_info(" + ident(source) + ")")}
        require(bool(available), alias + ": tabela física inexistente")
        needed = set(physical + [cfg["branch_field"], cfg["deleted_field"]])
        require(needed <= available, alias + ": campos físicos ausentes " + str(sorted(needed-available)))
        sql = "SELECT " + ",".join(ident(p) for p in physical + [cfg["deleted_field"]]) + " FROM " + ident(source) + " WHERE " + ident(cfg["branch_field"]) + "=?"
        rows = []
        removed = 0
        for values in self.db.execute(sql, (branch[0],)):
            require(isinstance(values[-1], str), alias + ": indicador de exclusão ausente")
            if values[-1].strip() in deleted:
                removed += 1
                continue
            rows.append(dict(zip(fields, values[:-1])))
        rows,converted=self.converter.convert(self,alias,requested,rows)
        self.audit[alias] = {"source": source, "physical_branch": branch[0], "active": len(rows), "deleted": removed}
        if alias in self.converter.tables:
            self.audit[alias]["converted_rows"]=converted
        return rows

def normalize(profile, database):
    """Return canonical quantities (Decimal), dates (ISO strings) and audit.

    Only supported synthetic policies may be used. Unknown configuration or
    inconsistent data aborts the snapshot rather than producing a partial plan.
    """
    try:
        return _normalize(profile, database)
    except (KeyError, TypeError, AttributeError, sqlite3.Error) as exc:
        raise ConfigurationError("Configuração ou fonte inválida: " + str(exc)) from None

def _normalize(profile, database):
    require(profile["schema_version"] == 1, "Versão de perfil não suportada")
    require(profile["source"]["kind"] in ("csv_fixture","mapped_snapshot"), "Fonte não suportada; importe uma cópia mapeada")
    require(profile["rules"] == SUPPORTED_RULES, "Política não suportada nesta versão; não há fallback silencioso")
    snapshot = date.fromisoformat(profile["snapshot_date"])
    require(type(profile["horizon_days"]) is int and 1 <= profile["horizon_days"] <= 365, "Horizonte inválido")
    end = snapshot + timedelta(days=profile["horizon_days"]-1)
    strategy = profile.get("planning_strategy","legacy")
    require(strategy in ("legacy","MTS","MTO"),"Estratégia produtiva não suportada")
    roles = profile["roles"]
    warehouses = role_index(roles["warehouses"], ("sale","raw","intermediate","excluded"), "Armazéns")
    types = role_index(roles["product_types"], ("finished","intermediate","raw"), "Tipos de produto")
    states = {k: code_set(roles["states"][k], "Status " + k) for k in
              ("production_open","sales_open","purchase_confirmed","purchase_pending","closed","cancelled")}
    states["production_planned"] = code_set(roles["states"]["production_planned"],"Status OP planejada") if "production_planned" in roles["states"] else set()
    require(strategy!="MTS" or bool(states["production_planned"]),"MTS exige classificação explícita da OP sem explosão")
    for group in (("production_open","production_planned","closed","cancelled"),("sales_open","closed","cancelled"),("purchase_confirmed","purchase_pending","closed","cancelled")):
        require(sum(len(states[k]) for k in group) == len(set().union(*(states[k] for k in group))), "Status conflitantes no mesmo processo")
    params_source = roles["product_parameters_source"]
    require(params_source in ("SB1","SBZ"), "Origem de parâmetros não suportada")
    param_fields = roles["parameters"]
    require(set(param_fields) == {"lead_days","safety","lot_multiple"} and len(set(param_fields.values())) == 3, "Parâmetros de produto inválidos")
    mrp = roles["planning_eligibility"]
    include = code_set(mrp["include"], "MRP incluído")
    exclude = code_set(mrp["exclude"], "MRP excluído")
    require(not include & exclude, "Indicadores MRP conflitantes")
    db_path = Path(database).resolve()
    require(db_path.is_file(), "Banco sintético inexistente")
    with closing(sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        reader = Reader(db, profile)
        pfields = list(REQUIRED["SB1"]) + [mrp["field"]]
        if params_source == "SB1":
            pfields += list(param_fields.values())
        raw_products = index_unique(reader.rows("SB1", list(dict.fromkeys(pfields))), lambda r:text(r["B1_COD"],"SB1 produto"), "SB1")
        require(bool(raw_products), "Nenhum produto na filial configurada")
        parameter_rows = raw_products if params_source == "SB1" else index_unique(
            reader.rows("SBZ", list(REQUIRED["SBZ"])+list(param_fields.values())), lambda r:text(r["BZ_COD"],"SBZ produto"), "SBZ")
        products = {}
        for code, row in raw_products.items():
            kind = text(row["B1_TIPO"], "Tipo " + code)
            require(kind in types, "Tipo de produto não mapeado: " + kind)
            flag = text(row[mrp["field"]], "MRP " + code)
            require(flag in include | exclude, "Indicador MRP não mapeado: " + flag)
            require(code in parameter_rows, "Parâmetros ausentes para " + code)
            p = parameter_rows[code]
            lead = qty(p[param_fields["lead_days"]], code+" lead time")
            require(lead == lead.to_integral_value(), code+": lead time deve ser inteiro")
            products[code] = {"sku":code,"name":text(row["B1_DESC"],code+" descrição"),"kind":types[kind],
                              "unit":text(row["B1_UM"],code+" unidade"),"planning_enabled":flag in include,
                              "lead_days":int(lead),"safety_stock":qty(p[param_fields["safety"]],code+" segurança"),
                              "lot_multiple":qty(p[param_fields["lot_multiple"]],code+" lote",Decimal("0.000000001"))}
        reader.converter.verify(reader)
        from procurement import apply_policy
        apply_policy(profile,reader,products)
        from manufacturing_yield import apply_policy as apply_yield
        apply_yield(profile,products)
        known_locations = index_unique(reader.rows("NNR",REQUIRED["NNR"]),lambda r:text(r["NNR_CODIGO"],"NNR código"),"NNR")
        require(set(warehouses) <= set(known_locations), "Armazém configurado não existe no cadastro NNR")
        def product(code):
            code = text(code,"Código de produto")
            require(code in products, "Produto sem cadastro: " + code)
            return code
        def location(code, loc):
            loc = text(loc, "Armazém " + code)
            require(loc in known_locations and loc in warehouses, "Armazém não mapeado: " + loc)
            role = warehouses[loc]
            require(role == "excluded" or role == ROLE_FOR_KIND[products[code]["kind"]], "Produto em armazém incompatível com o perfil: " + code + "/" + loc)
            return role
        def state(value, allowed):
            value = text(value,"Status")
            require(value in set().union(*(states[k] for k in allowed)), "Status não mapeado: " + value)
            return next(k for k in allowed if value in states[k])
        def remaining(total, completed, label):
            t, c = qty(total,label),qty(completed,label)
            require(c <= t,label+": quantidade atendida excede original")
            return t-c
        stock = {code:{"physical":Decimal(0),"excluded":Decimal(0),"reported_commitment":Decimal(0)} for code in products}
        sr = reader.rows("SB2",REQUIRED["SB2"])
        index_unique(sr,lambda r:(r["B2_COD"],r["B2_LOCAL"]),"SB2")
        for r in sr:
            code = product(r["B2_COD"])
            role = location(code,r["B2_LOCAL"])
            amount = qty(r["B2_QATU"],code+" saldo")
            if role == "excluded":
                stock[code]["excluded"] += amount
            else:
                require(qty(r["B2_RESERVA"],code+" reserva") == 0, "Reserva adicional não suportada: " + code)
                stock[code]["physical"] += amount
                stock[code]["reported_commitment"] += qty(r["B2_QEMP"],code+" empenho informado")
        bom = []
        seen_bom = set()
        for r in reader.rows("SG1",REQUIRED["SG1"]):
            parent, child = product(r["G1_COD"]),product(r["G1_COMP"])
            start, finish = day(r["G1_INI"],"SG1 início"),day(r["G1_FIM"],"SG1 fim")
            require(start <= finish,"SG1 vigência invertida")
            if finish < snapshot or start > end:
                continue
            require(parent != child and products[parent]["kind"] != "raw","Estrutura inválida: "+parent)
            key = (parent,child,start.isoformat(),finish.isoformat())
            require(key not in seen_bom,"SG1 estrutura duplicada")
            seen_bom.add(key)
            bom.append({"parent":parent,"component":child,"quantity":qty(r["G1_QUANT"],"SG1 consumo",Decimal("0.000000001")),
                        "valid_from":key[2],"valid_to":key[3]})
        production = []
        planned_production = []
        planned_ids = set()
        op_ids = set()
        all_ops = set()
        for r in reader.rows("SC2",REQUIRED["SC2"]):
            key = tuple(text(r[k],"SC2 chave") for k in ("C2_NUM","C2_ITEM","C2_SEQUEN"))
            require(key not in all_ops,"SC2 chave duplicada")
            all_ops.add(key)
            status = state(r["MVP_STATUS"],("production_open","production_planned","closed","cancelled"))
            code = product(r["C2_PRODUTO"])
            role = location(code,r["C2_LOCAL"])
            if status not in ("production_open","production_planned"):
                continue
            require(role != "excluded" and products[code]["kind"] != "raw","OP em produto/local inelegível")
            amount = remaining(r["C2_QUANT"],r["C2_QUJE"],"SC2")
            start, finish = day(r["C2_DATPRI"],"SC2 início"),day(r["C2_DATPRF"],"SC2 fim")
            require(start <= finish,"SC2 datas invertidas")
            if status=="production_planned":
                require(qty(r["C2_QUJE"],"SC2 planejada apontada")==0,"OP sem explosão possui produção apontada")
            if amount:
                op_id = "".join(key)
                require(op_id not in op_ids|planned_ids,"SC2 identificador concatenado ambíguo")
                order = {"id":op_id,"sku":code,"quantity":amount,"start":start.isoformat(),"due":finish.isoformat()}
                if status=="production_planned":
                    planned_ids.add(op_id)
                    planned_production.append(order)
                else:
                    op_ids.add(op_id)
                    production.append(order)
        commitments = []
        for r in reader.rows("SD4",REQUIRED["SD4"]):
            status = state(r["MVP_STATUS"],("production_open","closed","cancelled"))
            if status != "production_open":
                continue
            code = product(r["D4_COD"])
            require(location(code,r["D4_LOCAL"]) != "excluded","Empenho em armazém excluído")
            op_id = text(r["D4_OP"],"SD4 OP")
            require(op_id not in planned_ids,"OP declarada sem explosão possui empenho SD4: "+op_id)
            require(op_id in op_ids,"Empenho sem OP aberta: "+op_id)
            commitments.append({"op_id":op_id,"sku":code,"quantity":qty(r["D4_QUANT"],"SD4 saldo"),
                                "due":day(r["D4_DATA"],"SD4 data").isoformat()})
        # Physical stock is not reduced by B2_QEMP here: SD4 is the dated
        # requirement. A mismatch is explicitly blocked in this fixture policy.
        for code,s in stock.items():
            actual = sum((r["quantity"] for r in commitments if r["sku"]==code),Decimal(0))
            require(actual == s["reported_commitment"],"Empenho SB2/SD4 divergente: "+code)
        headers = index_unique(reader.rows("SC5",REQUIRED["SC5"]),lambda r:text(r["C5_NUM"],"SC5 pedido"),"SC5")
        header_states = {k:state(r["MVP_STATUS"],("sales_open","closed","cancelled")) for k,r in headers.items()}
        sales = []
        order_rows = reader.rows("SC6",REQUIRED["SC6"])
        index_unique(order_rows,lambda r:(r["C6_NUM"],r["C6_ITEM"]),"SC6")
        for r in order_rows:
            order = text(r["C6_NUM"],"SC6 pedido")
            require(order in headers,"SC6 sem cabeçalho SC5")
            if header_states[order] != "sales_open":
                continue
            code = product(r["C6_PRODUTO"])
            require(location(code,r["C6_LOCAL"]) == "sale","Venda fora do armazém comercial")
            amount = remaining(r["C6_QTDVEN"],r["C6_QTDENT"],"SC6")
            if amount:
                sales.append({"id":order+"/"+text(r["C6_ITEM"],"SC6 item"),"sku":code,"quantity":amount,"due":day(r["C6_ENTREG"],"SC6 entrega").isoformat()})
        forecast = []
        for r in reader.rows("SC4",REQUIRED["SC4"]):
            code = product(r["C4_PRODUTO"])
            require(products[code]["kind"]=="finished","Previsão não comercial: "+code)
            forecast.append({"sku":code,"quantity":qty(r["MVP_FORECAST_QTY"],"SC4 previsão"),"due":day(r["MVP_FORECAST_DATE"],"SC4 data").isoformat()})
        def purchasing(alias, prefix):
            result = []
            rows = reader.rows(alias,REQUIRED[alias])
            index_unique(rows,lambda r:(r[prefix+"_NUM"],r[prefix+"_ITEM"]),alias)
            for r in rows:
                status = state(r["MVP_STATUS"],("purchase_confirmed","purchase_pending","closed","cancelled"))
                if status in ("closed","cancelled"):
                    continue
                code = product(r[prefix+"_PRODUTO"])
                role = location(code,r[prefix+"_LOCAL"])
                require(role!="excluded","Suprimento em armazém excluído")
                amount = remaining(r[prefix+"_QUANT"],r[prefix+"_QUJE"],alias)
                if not amount:
                    continue
                record = {"id":text(r[prefix+"_NUM"],alias)+" / "+text(r[prefix+"_ITEM"],alias),"sku":code,
                          "quantity":amount,"due":day(r[prefix+"_DATPRF"],alias+" previsão").isoformat(),
                          "confirmed":alias=="SC7" and status=="purchase_confirmed"}
                if alias=="SC7":
                    record["supplier"] = text(r["C7_FORNECE"],"Fornecedor")+"/"+text(r["C7_LOJA"],"Loja fornecedor")
                result.append(record)
            return result
        purchases, requests = purchasing("SC7","C7"),purchasing("SC1","C1")
        # Aggregate commercial demand by item and exact date, not across dates.
        demand = {}
        for name, rows in (("orders",sales),("forecast",forecast)):
            for row in rows:
                key = (row["sku"],row["due"])
                demand.setdefault(key,{"orders":Decimal(0),"forecast":Decimal(0)})[name] += row["quantity"]
        effective = [{"sku":k[0],"due":k[1],**v,"quantity":v["orders"] if strategy=="MTO" else max(v.values())} for k,v in sorted(demand.items()) if strategy!="MTO" or v["orders"]>0]
        payload = {"products":products,"stock":stock,"bom":bom,"production":production,
                   "commitments":commitments,"sales":sales,"forecast":forecast,"demand":effective,
                   "confirmed_receipts":[r for r in purchases if r["confirmed"]],
                   "pending_purchases":[r for r in purchases if not r["confirmed"]],"purchase_requests":requests}
        from lot_inventory import normalize_lots
        normalize_lots(profile,reader,payload,sr,location,snapshot.isoformat())
        from commercial_service import parse_policy
        parse_policy(profile,payload)
        from resource_policy import parse as parse_resources
        parse_resources(profile,payload,snapshot.isoformat(),end.isoformat())
        if strategy!="legacy" or planned_production:
            payload["planned_production"]=planned_production
        for key, rows in payload.items():
            if isinstance(rows,list):
                rows.sort(key=lambda r:json.dumps(r,sort_keys=True,default=str))
        # Disabled MRP items with actual requirements must not silently disappear.
        used = {r["sku"] for key in ("production","commitments","demand","confirmed_receipts") for r in payload[key]}
        used |= {r[k] for r in bom for k in ("parent","component")}
        used |= {r["sku"] for r in planned_production}
        require(all(products[c]["planning_enabled"] for c in used),"Item desabilitado para MRP possui fluxo ou estrutura ativa")
        return {"company_id":text(profile["company_id"],"Empresa"),"snapshot_date":snapshot.isoformat(),
                "horizon_end":end.isoformat(),"planning_strategy":strategy,"profile_hash":hashlib.sha256(json.dumps(profile,sort_keys=True,ensure_ascii=False).encode("utf-8")).hexdigest(),
                "audit":reader.audit,"data":payload}

def load_profile(company):
    require(company in ("empresa_a","empresa_b"),"Perfil sintético desconhecido")
    return json.loads((ROOT/"config"/(company+".json")).read_text(encoding="utf-8"))

def show_summary(snapshot):
    data = snapshot["data"]
    print("FORJA | Normalização industrial")
    print("Empresa:",snapshot["company_id"],"| Snapshot:",snapshot["snapshot_date"],"| Horizonte até:",snapshot["horizon_end"])
    print("Produtos:",len(data["products"]),"| Estruturas vigentes no horizonte:",len(data["bom"]))
    print("SKU | Unidade | Saldo físico elegível | Saldo excluído")
    for code, stock in sorted(data["stock"].items()):
        print(code,"|",data["products"][code]["unit"],"|",stock["physical"],"|",stock["excluded"])
    print("Ordens abertas:",len(data["production"]),"| Empenhos:",len(data["commitments"]))
    print("Pedidos de venda:",len(data["sales"]),"| Recebimentos confirmados:",len(data["confirmed_receipts"]))
    print("Compras pendentes:",len(data["pending_purchases"]),"| Solicitações:",len(data["purchase_requests"]))
    print("Tabelas processadas:",len(snapshot["audit"]))
    print("Perfil SHA256:",snapshot["profile_hash"])
    print("Normalização concluída. Não é um plano de produção ou compra.")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("company",choices=["empresa_a","empresa_b"])
    args = parser.parse_args()
    try:
        show_summary(normalize(load_profile(args.company),ROOT/(args.company+".sqlite")))
    except (ConfigurationError,ValueError) as exc:
        parser.exit(2,"BLOQUEADO: "+str(exc)+"\n")

if __name__ == "__main__":
    main()
