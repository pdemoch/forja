"""Derived scenario identity; never publish it as an operational profile."""
import hashlib
import json
from decimal import Decimal
from normalizer import require

def derive(base_hash, kind, inputs):
    require(isinstance(base_hash,str) and bool(base_hash) and isinstance(kind,str) and bool(kind),"Identidade de simulação inválida")
    def encode(v):
        if isinstance(v,Decimal):
            return {"decimal":str(v)}
        raise TypeError("Tipo não serializável para simulação")
    payload=json.dumps({"base":base_hash,"kind":kind,"inputs":inputs},sort_keys=True,
                       ensure_ascii=False,separators=(",",":"),default=encode,allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()

def mark(snapshot,kind,inputs):
    # Apply to a copy only, before recomputing the MRP.
    base=snapshot["profile_hash"]
    identity=derive(base,kind,inputs)
    snapshot["base_profile_hash"]=snapshot.get("base_profile_hash",base)
    snapshot["profile_hash"]=identity
    snapshot["simulation_only"]=True
    return identity
