import copy
import sqlite3
import tempfile
import unittest
from contextlib import closing
from decimal import Decimal
from pathlib import Path

from api_connector import checked,export_api,scalar,NoRedirect
from connectors import layout,profile_digest,import_bundle,open_snapshot
from normalizer import ConfigurationError
from pipeline import run_pipeline,complete
from strategy_demo import build_strategy

class FakeAPI:
    def __init__(self,profile,db):
        self.profile=profile
        self.data={}
        self.mapping=layout(profile)
        self.calls=[]
        self.info={"contract_version":1,"snapshot_id":"cut-001","company_id":profile["company_id"],
                   "snapshot_date":profile["snapshot_date"],"profile_sha256":profile_digest(profile),
                   "extracted_at":"2027-01-04T06:00:00-03:00","tables":{}}
        for alias,s in self.mapping.items():
            q="SELECT "+",".join('"'+c+'"' for c in s["columns"])+' FROM "'+s["source"]+'" WHERE "'+s["branch_field"]+'"=?'
            rows=[dict(zip(s["columns"],[Decimal(str(v)) if isinstance(v,float) else v for v in row])) for row in db.execute(q,(s["branch"],))]
            self.data[alias]=rows
            self.info["tables"][alias]={"status":"available","rows":len(rows)}
        self.mode=None

    def get(self,path,params):
        self.calls.append((path,dict(params)))
        if path=="/snapshot":
            return copy.deepcopy(self.info)
        alias=path.rsplit("/",1)[1]
        offset=int(params.get("cursor","0"))
        count=params["page_size"]
        rows=copy.deepcopy(self.data[alias][offset:offset+count])
        next_offset=offset+len(rows)
        result={"snapshot_id":"cut-001","company_id":self.profile["company_id"],"alias":alias,"branch":self.mapping[alias]["branch"],
                "rows":rows,"next_cursor":str(next_offset) if next_offset<len(self.data[alias]) else None}
        if self.mode=="cut":
            result["snapshot_id"]="cut-002"
        if self.mode=="branch" and rows:
            rows[0][self.mapping[alias]["branch_field"]]="OTHER"
        if self.mode=="repeat" and rows:
            result["next_cursor"]="0"
        if self.mode=="count":
            result["rows"]=[]
            result["next_cursor"]=None
        if self.mode=="error":
            raise RuntimeError("sensitive driver response")
        return result

class ApiConnectorTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.path=self.root/"fixture.sqlite"
        self.profile=build_strategy("empresa_a",self.path)
        with closing(sqlite3.connect(self.path)) as db:
            self.api=FakeAPI(self.profile,db)
        self.cfg={"base_url":"https://api.example.invalid/forja/v1","page_size":7}

    def test_roundtrip_paginated_and_source_unchanged(self):
        before=self.path.read_bytes()
        bundle=self.root/"bundle"
        manifest=export_api(self.profile,self.cfg,bundle,self.api)
        self.assertEqual(manifest["upstream_snapshot_id"],"cut-001")
        self.assertTrue(any("cursor" in p for _,p in self.api.calls))
        self.assertTrue(all(p["snapshot_id"]=="cut-001" for route,p in self.api.calls if route!="/snapshot"))
        work=self.root/"work"
        import_bundle(self.profile,bundle,work)
        p,db=open_snapshot(work)
        actual=run_pipeline(p,db)
        self.assertTrue(complete(actual))
        self.assertEqual(actual["analysis"]["new_purchase_comparison"],run_pipeline(self.profile,self.path)["analysis"]["new_purchase_comparison"])
        self.assertEqual(before,self.path.read_bytes())

    def test_invalid_metadata(self):
        self.api.info["company_id"]="other"
        with self.assertRaises(ConfigurationError):
            export_api(self.profile,self.cfg,self.root/"bad",self.api)
        self.assertFalse((self.root/"bad").exists())

    def test_cut_branch_cursor_count_and_error_abort(self):
        for mode in ("cut","branch","repeat","count","error"):
            with self.subTest(mode=mode):
                self.api.mode=mode
                dest=self.root/mode
                with self.assertRaises(ConfigurationError) as err:
                    export_api(self.profile,self.cfg,dest,self.api)
                self.assertNotIn("sensitive driver response",str(err.exception))
                self.assertFalse(dest.exists())

    def test_unavailable_separate_from_zero(self):
        self.api.info["tables"]["SG2"]={"status":"unavailable","reason":"Sem roteiro"}
        self.api.info["tables"]["SD1"]={"status":"available","rows":0}
        self.api.data["SD1"]=[]
        bundle=self.root/"bundle"
        r=export_api(self.profile,self.cfg,bundle,self.api)
        self.assertFalse((bundle/"SG2.csv").exists())
        self.assertTrue((bundle/"SD1.csv").exists())
        self.assertEqual(r["tables"]["SD1"]["rows"],0)
        self.assertFalse(any(path=="/tables/SG2" for path,_ in self.api.calls))
        work=self.root/"work"
        import_bundle(self.profile,bundle,work)
        p,db=open_snapshot(work)
        d=run_pipeline(p,db)
        self.assertEqual(d["stages"]["materials"]["status"],"calculated")
        self.assertEqual(d["stages"]["capacity"]["status"],"blocked")

    def test_strict_https_and_config(self):
        for url in ("http://api.example.invalid","https://user:pass@api.example.invalid","https://api.example.invalid/?secret=1","https://api.example.invalid/../x"):
            with self.subTest(url=url),self.assertRaises(ConfigurationError):
                checked({**self.cfg,"base_url":url},self.profile)
        with self.assertRaises(ConfigurationError):
            checked({**self.cfg,"token":"secret"},self.profile)
        with self.assertRaises(ConfigurationError):
            NoRedirect().redirect_request(None,None,302,"",{}, "https://other.example.invalid")

    def test_exact_decimal_and_missing_values(self):
        self.assertEqual(scalar(Decimal("0.1234567890123456789")),"0.1234567890123456789")
        self.assertEqual(scalar("000123"),"000123")
        for value in (None,True,0.1,Decimal("NaN")):
            with self.subTest(value=value),self.assertRaises(ConfigurationError):
                scalar(value)

    def test_page_limit_and_no_overwrite(self):
        dest=self.root/"bad"
        with self.assertRaises(ConfigurationError):
            export_api(self.profile,{**self.cfg,"page_size":1,"max_pages_per_table":1},dest,self.api)
        self.assertFalse(dest.exists())
        dest.mkdir()
        marker=dest/"keep"
        marker.write_text("ok")
        with self.assertRaises(FileExistsError):
            export_api(self.profile,self.cfg,dest,self.api)
        self.assertEqual(marker.read_text(),"ok")

if __name__=="__main__":
    unittest.main()
