"""Fictional industrial stress cases independent of integrated ERP fixtures."""

def demand(ref,q,day="2027-01-05",kind="firm",mandatory=False,shelf=0,contribution=20,penalty=0):
    return {"id":ref,"due":day,"quantity":q,"kind":kind,"must_serve":mandatory,
            "min_remaining_days":shelf,"contribution_before_item_unit":contribution,"unserved_penalty_unit":penalty}

def lot(ref,q,expiry="2027-01-09",cost=10,disposal=2,quality="released"):
    return {"id":ref,"quantity":q,"expiry":expiry,"unit_cost":cost,"disposal_unit_cost":disposal,"quality":quality}

def option(ref,q,minimum=100,multiple=100,arrival="2027-01-05",expiry="2027-01-09",cost=10,disposal=2,fixed=0,kind="purchase"):
    return {"id":ref,"kind":kind,"supplier_or_resource":ref,"minimum_lot":minimum,"lot_multiple":multiple,"max_quantity":q,"fixed_cost":fixed,"source":"Cotação/roteiro fictício",
            "deliveries":[{"id":"NEW-"+ref,"quantity":q,"release":"2027-01-04","arrival":arrival,"earliest_arrival":arrival,"expiry":expiry,"unit_cost":cost,"disposal_unit_cost":disposal}]}

def case(ref,company,sku,demands,options,lots=(),unit="KG",holding=0,end="2027-01-14"):
    return {"id":ref,"company":company,"sku":sku,"unit":unit,"as_of":"2027-01-04","end":end,"source":"Cenário industrial sintético independente",
            "opening_lots":list(lots),"demands":demands,"options":options,"holding_unit_day":holding}

def cases():
    return [
        case("alimentos_moq_perda","Gama — alimentos","ING-PEREC",[demand("D1",20)],[option("lote_minimo",100),option("fornecedor_fracionado",20,20,20,cost=14)]),
        case("alimentos_sem_alternativa","Gama — alimentos","POLPA",[demand("D1",20)],[option("lote_minimo",100)]),
        case("alimentos_shelf_cliente","Gama — alimentos","PA-IOG",[demand("D1",30,shelf=5,contribution=30)],[option("curta_validade",100),option("validade_maior",30,10,10,expiry="2027-01-20",cost=14)],unit="UN"),
        case("farmacia_compromisso","Delta — farmacêutica","API-X",[demand("D1",20,mandatory=True)],[option("lote_minimo",100)]),
        case("farmacia_quarentena","Delta — farmacêutica","API-Q",[demand("D1",20,mandatory=True)],[option("liberado",20,20,20)],lots=[lot("Q",100,quality="blocked")]),
        case("farmacia_atraso","Delta — farmacêutica","EXC",[demand("D1",20,mandatory=True)],[option("atrasado",100,arrival="2027-01-06")]),
        case("quimica_fefo","Epsilon — química","RESINA",[demand("D1",25),demand("D2",15,"2027-01-07")],[option("novo",100)],lots=[lot("CURTO",20,"2027-01-05"),lot("LONGO",20,"2027-01-10")]),
        case("quimica_previsao_incerta","Epsilon — química","ADITIVO",[demand("D1",20),demand("D2",80,"2027-01-08",kind="forecast")],[option("lote_minimo",100)]),
        case("quimica_vencido_abertura","Epsilon — química","SOLVENTE",[demand("D1",10)],[option("novo",10,10,10)],lots=[lot("VENCIDO",40,"2027-01-03")]),
        case("componentes_lote_producao","Zeta — componentes","PECA-A",[demand("D1",20,contribution=25)],[option("fabricar_lote",100,kind="manufacture",fixed=100),option("comprar_terceiro",20,20,20,cost=18)],unit="UN"),
        case("componentes_saldo_horizonte","Zeta — componentes","PECA-B",[demand("D1",20)],[option("lote_minimo",100,expiry="2027-02-28")],unit="UN",holding="0.10"),
        case("componentes_multa","Zeta — componentes","PECA-C",[demand("D1",20,penalty=60)],[option("lote_minimo",100)],unit="UN"),
    ]
