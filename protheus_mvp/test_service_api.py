import copy
import tempfile
import threading
import unittest
from pathlib import Path
from web_service_demo import setup,Client,PASSWORD
from service_api import Application,Server
from web_sessions import Sessions,HTTPError

class APITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t=tempfile.TemporaryDirectory()
        cls.addClassCleanup(t.cleanup)
        cls.root,cls.access,cls.config=setup(t.name)
    def setUp(self):
        self.app=Application(self.root,self.access.path,self.config)
        self.server=Server(self.app,0)
        self.thread=threading.Thread(target=self.server.serve_forever,kwargs={"poll_interval":0.05},daemon=True)
        self.thread.start()
        self.addCleanup(self.close)
        self.c=Client(self.server)
    def close(self):
        self.server.shutdown();self.thread.join();self.server.server_close()
    def test_login_logout_and_headers(self):
        self.assertEqual(self.c.call("GET","/overview")[0],401)
        code,out,h=self.c.login()
        self.assertEqual(code,200)
        self.assertEqual(out["role"],"viewer")
        self.assertIn("HttpOnly",h["Set-Cookie"])
        self.assertIn("SameSite=Strict",h["Set-Cookie"])
        self.assertEqual(h["Cache-Control"],"no-store")
        self.assertEqual(self.c.call("GET","/overview")[0],200)
        old=self.c.cookie
        self.assertEqual(self.c.call("POST","/logout",{})[0],200)
        self.assertEqual(self.c.call("GET","/session",headers={"Cookie":old})[0],401)
    def test_scope_bound_to_session(self):
        self.assertEqual(self.c.login(company="empresa_b")[0],401)
        self.assertEqual(self.c.login()[0],200)
        self.assertEqual(self.c.call("POST","/sku",{"sku":"MP-RES","company":"empresa_b"})[0],400)
        self.assertEqual(self.c.call("GET","/overview")[1]["company"],"empresa_a")
        b=Client(self.server);self.assertEqual(b.login("admin","empresa_b")[0],200)
        self.assertEqual(b.call("GET","/overview")[1]["company"],"empresa_b")
    def test_origin_host_csrf(self):
        self.assertEqual(self.c.call("POST","/login",{"user":"viewer","company":"empresa_a","password":PASSWORD},headers={"Origin":"https://example.invalid"})[0],403)
        self.assertEqual(self.c.login()[0],200)
        for headers in ({"Host":"example.invalid"},{"Origin":"http://localhost:1"},{"X-CSRF-Token":"wrong"}):
            self.assertEqual(self.c.call("POST","/products",{},headers=headers)[0],403)
        self.assertEqual(self.c.call("POST","/products",{})[0],200)
    def test_roles_and_no_client_file_paths(self):
        self.assertEqual(self.c.login()[0],200)
        self.assertEqual(self.c.call("GET","/financial")[0],403)
        self.assertEqual(self.c.call("GET","/decisions")[0],403)
        self.assertEqual(self.c.call("POST","/oracle",{"question":"estoque","financeiro":"C:/secret"})[0],400)
        code,r,_=self.c.call("POST","/oracle",{"question":"estoque MP-RES","tasks":["stock","financial","mapping"]})
        self.assertEqual(code,200)
        self.assertEqual([x["status"] for x in r["agents"][1:]],["denied","denied"])
    def test_finance_and_pagination(self):
        self.assertEqual(self.c.login("finance")[0],200)
        code,out,_=self.c.call("GET","/financial")
        self.assertEqual(code,200)
        self.assertIn("scenarios",out)
        self.assertEqual(self.c.call("POST","/products",{"limit":101})[0],400)
        code,out,_=self.c.call("POST","/products",{"query":"MP-RES","limit":1})
        self.assertEqual(code,200)
        self.assertEqual(out["rows"][0]["sku"],"MP-RES")
    def test_session_replacement_and_expiry(self):
        now=[0]
        s=Sessions(self.access.path,["empresa_a"],clock=lambda:now[0],idle_seconds=10,absolute_seconds=30)
        a,_=s.login("viewer",PASSWORD,"empresa_a")
        b,_=s.login("viewer",PASSWORD,"empresa_a")
        with self.assertRaises(HTTPError):
            s.get(a)
        now[0]=9;self.assertEqual(s.get(b)["user"],"viewer")
        now[0]=19
        with self.assertRaises(HTTPError):
            s.get(b)
    def test_grant_change_revokes_session(self):
        self.assertEqual(self.c.login()[0],200)
        self.access.grant("viewer","empresa_a","planner")
        try:
            self.assertEqual(self.c.call("GET","/session")[0],401)
        finally:
            self.access.grant("viewer","empresa_a","viewer")
    def test_rate_limit(self):
        s=Sessions(self.access.path,["empresa_a"])
        for _ in range(20):
            s.attempt()
        with self.assertRaises(HTTPError) as e:
            s.attempt()
        self.assertEqual(e.exception.status,429)
    def test_stale_context_and_unavailable_model(self):
        self.assertEqual(self.c.login("finance")[0],200)
        self.app.contexts["empresa_a"]["version"]="0"*32
        self.assertEqual(self.c.call("GET","/financial")[0],409)
        self.app.contexts=copy.deepcopy(self.config["companies"])
        self.assertEqual(self.c.call("POST","/oracle",{"question":"estoque","use_model":True})[0],409)
    def test_readonly_methods_and_invalid_sku(self):
        self.assertEqual(self.c.login()[0],200)
        self.assertEqual(self.c.call("POST","/sku",{"sku":"unknown"})[0],404)
        self.assertEqual(self.c.call("GET","/decisions/publish")[0],403)
        self.assertEqual(self.c.call("POST","/sql",{"sql":"SELECT 1"})[0],404)
if __name__=="__main__":
    unittest.main()
