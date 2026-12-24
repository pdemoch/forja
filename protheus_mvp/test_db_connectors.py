import copy
import csv
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
import sqlite3
from decimal import Decimal
from datetime import date,datetime
from unittest.mock import patch
from db_connectors import config_checked,select_statement,serialize_row,export_connection,identifier,scalar,odbc_value
from connectors import layout,import_bundle,open_snapshot
from normalizer import ConfigurationError
from pipeline import run_pipeline,complete
from strategy_demo import build_strategy

class FakeCursor:
    def __init__(self,db,engine,mapping,fail=False):
        self.db=db
        self.engine=engine
        self.mapping=mapping
        self.fail=fail
        self.calls=[]
        self.description=None
        self.rows=[]
        self.closed=False
    def execute(self,sql,params=(),**kwargs):
        self.calls.append((sql,params,kwargs))
        if sql.startswith("SET "):
            return
        if self.fail:
            raise RuntimeError("secret connection text")
        for s in self.mapping.values():
            expected,bind=select_statement(self.engine,"READ",s)
            if sql==expected:
                q="SELECT "+",".join('"'+c+'"' for c in s["columns"])+' FROM "'+s["source"]+'" WHERE "'+s["branch_field"]+'"=?'
                c=self.db.execute(q,(s["branch"],))
                self.description=c.description
                self.rows=[[Decimal(str(x)) if isinstance(x,float) else x for x in row] for row in c.fetchall()]
                return
        raise AssertionError("Unexpected SQL")
    def fetchmany(self,size):
        r,self.rows=self.rows[:size],self.rows[size:]
        return r
    def close(self):
        self.closed=True

class FakeConnection:
    def __init__(self,cursor):
        self.c=cursor
        self.rollbacks=0
    def cursor(self):
        return self.c
    def rollback(self):
        self.rollbacks+=1

class DatabaseConnectorTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.dbpath=self.root/"fixture.sqlite"
        self.profile=build_strategy("empresa_a",self.dbpath)
    def cfg(self,engine):
        return {"engine":engine,"schema":"READ","batch_size":7}
    def test_queries_bound_and_no_arbitrary_sql(self):
        s=copy.deepcopy(layout(self.profile)["SB1"])
        s["branch"]="01' OR 1=1 --"
        for engine in ("oracle","sqlserver"):
            q,args=select_statement(engine,"READ",s)
            self.assertNotIn(s["branch"],q)
            self.assertEqual(args,(s["branch"],))
            with self.assertRaises(ConfigurationError):
                select_statement(engine,"READ;DROP TABLE x",s)
        s["branch"]=" "
        q,args=select_statement("oracle","READ",s)
        self.assertTrue(q.endswith("IS NULL"))
        self.assertEqual(args,())
    def test_oracle_shared_blank_and_exact_numeric(self):
        s={"columns":["BRANCH","DELETED","VALUE"],"branch_field":"BRANCH","branch":" "}
        self.assertEqual(serialize_row((None,None,Decimal("1.234567890123456789")),s,"oracle",{"DELETED"}),[" ","","1.234567890123456789"])
        with self.assertRaises(ConfigurationError):
            serialize_row((None,None,None),s,"oracle",{"DELETED"})
        with self.assertRaises(ConfigurationError):
            scalar(0.1)
        self.assertEqual(scalar(date(2027,1,4)),"20270104")
        with self.assertRaises(ConfigurationError):
            scalar(datetime(2027,1,4,12,0))
    def test_sqlserver_padded_branch_and_tls_value(self):
        s={"columns":["BRANCH","SKU"],"branch_field":"BRANCH","branch":"01"}
        self.assertEqual(serialize_row(("01  ","00042"),s,"sqlserver",set()),["01","00042"])
        with self.assertRaises(ConfigurationError):
            serialize_row(("02","00042"),s,"sqlserver",set())
        self.assertEqual(odbc_value("a};b"),"{a}};b}")
    def test_both_adapters_roundtrip(self):
        for engine in ("oracle","sqlserver"):
            with self.subTest(engine=engine),closing(sqlite3.connect(self.dbpath)) as db:
                cursor=FakeCursor(db,engine,layout(self.profile))
                conn=FakeConnection(cursor)
                dest=self.root/engine
                before=self.dbpath.read_bytes()
                manifest=export_connection(conn,self.profile,self.cfg(engine),dest)
                self.assertEqual(conn.rollbacks,1)
                self.assertTrue(cursor.closed)
                self.assertEqual(cursor.calls[0][0],"SET TRANSACTION READ ONLY" if engine=="oracle" else "SET TRANSACTION ISOLATION LEVEL SNAPSHOT")
                self.assertTrue(all(x[0].startswith("SELECT ") for x in cursor.calls[1:]))
                self.assertEqual(manifest["source_kind"],engine+"_mapped_read_only")
                work=self.root/(engine+"_work")
                import_bundle(self.profile,dest,work)
                p,path=open_snapshot(work)
                d=run_pipeline(p,path)
                self.assertTrue(complete(d))
                self.assertEqual(d["analysis"]["new_purchase_comparison"],run_pipeline(self.profile,self.dbpath)["analysis"]["new_purchase_comparison"])
                self.assertEqual(before,self.dbpath.read_bytes())
    def test_failure_rolls_back_removes_package_and_redacts(self):
        with closing(sqlite3.connect(self.dbpath)) as db:
            conn=FakeConnection(FakeCursor(db,"oracle",layout(self.profile),fail=True))
            with self.assertRaises(ConfigurationError) as err:
                export_connection(conn,self.profile,self.cfg("oracle"),self.root/"bad")
            self.assertNotIn("secret connection text",str(err.exception))
            self.assertEqual(conn.rollbacks,1)
            self.assertFalse((self.root/"bad").exists())
    def test_explicit_unavailable_is_not_zero(self):
        cfg=self.cfg("sqlserver")
        cfg["unavailable"]={"SG2":"Roteiro não cadastrado"}
        with closing(sqlite3.connect(self.dbpath)) as db:
            conn=FakeConnection(FakeCursor(db,"sqlserver",layout(self.profile)))
            dest=self.root/"bundle"
            manifest=export_connection(conn,self.profile,cfg,dest)
        self.assertEqual(manifest["tables"]["SG2"]["status"],"unavailable")
        self.assertFalse((dest/"SG2.csv").exists())
        work=self.root/"work"
        import_bundle(self.profile,dest,work)
        p,path=open_snapshot(work)
        d=run_pipeline(p,path)
        self.assertEqual(d["stages"]["materials"]["status"],"calculated")
        self.assertEqual(d["stages"]["capacity"]["status"],"blocked")
    def test_invalid_config_no_credentials_or_null_quantity(self):
        for extra in ({"password":"secret"},{"blank_if_null":{"SB2":["B2_QATU"]}},{"unavailable":{"FAKE":"Não existe"}},{"batch_size":0}):
            with self.subTest(extra=extra),self.assertRaises(ConfigurationError):
                config_checked({**self.cfg("oracle"),**extra},self.profile)

if __name__=="__main__":
    unittest.main()
