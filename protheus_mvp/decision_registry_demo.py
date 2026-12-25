"""Full local synthetic publication and separated approval."""
import tempfile
from pathlib import Path
from document_finance_demo import build_demo as base
from synchronization import Registry,make_extractor
from local_access import Access
from decision_registry import Decisions
from normalizer import require

def build_demo(root):
    root=Path(root)
    db=root/"source.sqlite"
    p,fin,pol,_,_=base("empresa_a",db)
    pol["supplier_payment_days"]={}
    pol["minimum_cash"]=0
    fin["cashflow"]["opening_cash"]=100000
    reg=Registry(root/"registry","empresa_a")
    require(reg.sync(p,make_extractor("sqlite",p,db))["status"]=="published","Sincronização de exemplo falhou")
    access_path=root/"access.sqlite"
    a=Access(access_path,create=True)
    # Fixed synthetic credentials only in isolated temporary demo; never defaults
    # for a customer installation.
    for user,role in (("planner","planner"),("finance","finance"),("admin","admin"),("viewer","viewer")):
        a.add_user(user,"ficticio-demo-123")
        a.grant(user,"empresa_a",role)
    return Decisions(root/"registry",access_path,"empresa_a"),reg,fin,pol

def main():
    with tempfile.TemporaryDirectory() as tmp:
        d,reg,fin,pol=build_demo(tmp)
        proposal=d.publish("planner","ficticio-demo-123",fin,pol)
        print("FORJA | PROPOSTA VERSIONADA FICTÍCIA",proposal)
        require(bool(proposal["frontier"]),"Nenhum candidato elegível no exemplo")
        result=d.review("finance","ficticio-demo-123",proposal["id"],"approved","Aprovação fictícia para teste",proposal["frontier"][0])
        print("REVISÃO",result)
        print("Sem ordem emitida, alteração ou autorização automática no ERP.")
if __name__=="__main__":
    main()
