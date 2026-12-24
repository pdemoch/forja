"""Optional command-line hourly simulation with explicit dated shifts."""
import argparse
import json
from pathlib import Path
from decision_center import load_company
from complements import Store
from normalizer import ROOT,ConfigurationError,require
from supply_scenarios import evaluate_capacity

def main():
    parser=argparse.ArgumentParser(description="FORJA — simulação de horários, sem escrita no ERP")
    parser.add_argument("company",choices=("empresa_a","empresa_b"))
    parser.add_argument("--turnos",required=True,type=Path,help="Arquivo JSON de disponibilidade explícita")
    parser.add_argument("--cadastros",type=Path,help="Banco local FORJA existente, opcional")
    args=parser.parse_args()
    try:
        entries,local=[],None
        if args.cadastros:
            require(args.cadastros.is_file(),"Banco de cadastros inexistente")
            store=Store(args.cadastros)
            entries,local=store.read(args.company),store.read_routing(args.company)
        data=load_company(args.company,entries,local)
        require(data["analysis"] is not None,"Materiais indisponíveis; consulte Diagnóstico")
        require(data["local_routing_valid"],"Roteiros indisponíveis; consulte Diagnóstico")
        rows=json.loads(args.turnos.read_text(encoding="utf-8"))
        screens=evaluate_capacity(data["snapshot"],data["analysis"],data["routes"],data["calendar"],shift_windows=rows)
        print("FORJA | SEQUENCIAMENTO POR HORÁRIOS |",args.company)
        print("Fonte de turnos:",args.turnos,"| Simulação, horários locais da fábrica")
        for key,result in screens.items():
            print("\nCenário:",key,"| OPs bloqueadas:",sum(r["status"]=="blocked" for r in result["orders"]))
            print("OP | Produto | Operação | Máquina | Data | Início | Fim | Minutos")
            for row in sorted(result["orders"],key=lambda x:(x["start"],x["id"])):
                if row["status"]=="blocked":
                    print(row["id"],"|",row["sku"],"| BLOQUEADA:",", ".join(r["type"] for r in row["reasons"]))
                for op in row.get("operations",[]):
                    print(row["id"],"|",row["sku"],"|",op["operation"],"|",op["resource"],"|",op["date"],"|",op["start_time"],"|",op["end_time"],"|",op["minutes"])
        print("\nNão é plano liberado. Estoque entra na data alvo; compras hipotéticas não são confirmadas. Nenhuma escrita no ERP.")
    except (ConfigurationError,ValueError,KeyError,TypeError,OSError) as exc:
        parser.exit(2,"BLOQUEADO: "+str(exc)+"\n")

if __name__=="__main__":
    main()
