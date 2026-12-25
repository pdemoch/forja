import http.client
import tempfile
import threading
import unittest
from service_api import Application,Server
from web_service_demo import setup,Client

class WebInterfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        root,access,config=setup(tmp.name)
        cls.server=Server(Application(root,access.path,config,demo_mode=True),0)
        cls.thread=threading.Thread(target=cls.server.serve_forever,kwargs={"poll_interval":.05},daemon=True)
        cls.thread.start()
        cls.addClassCleanup(cls.close)
    @classmethod
    def close(cls):
        cls.server.shutdown();cls.thread.join();cls.server.server_close()
    def get(self,path,host=None):
        c=http.client.HTTPConnection("127.0.0.1",self.server.server_port,timeout=20)
        try:
            c.request("GET",path,headers={"Host":host or self.server.host})
            r=c.getresponse()
            return r.status,dict(r.getheaders()),r.read()
        finally:
            c.close()
    def test_assets_and_csp(self):
        for path,mime in (("/","text/html"),("/assets/forja.css","text/css"),("/assets/forja.js","text/javascript"),("/assets/mark.svg","image/svg+xml")):
            code,h,body=self.get(path)
            self.assertEqual(code,200)
            self.assertTrue(h["Content-Type"].startswith(mime))
            self.assertIn("frame-ancestors 'none'",h["Content-Security-Policy"])
            self.assertNotIn("unsafe-inline",h["Content-Security-Policy"])
            self.assertTrue(body)
        self.assertEqual(self.get("/../service_api.py")[0],404)
        self.assertEqual(self.get("/","bad.invalid")[0],403)
    def test_demo_and_auth(self):
        c=Client(self.server)
        self.assertEqual(c.call("POST","/operations",{"kind":"stock"})[0],401)
        code,out,_=c.login()
        self.assertEqual(code,200)
        self.assertTrue(out["demo"])
        self.assertTrue(c.call("GET","/session")[1]["demo"])
    def test_operations_views(self):
        c=Client(self.server);c.login()
        for kind in ("stock","purchases","production","capacity"):
            code,r,_=c.call("POST","/operations",{"kind":kind,"limit":2})
            self.assertEqual(code,200,(kind,r))
            self.assertEqual(r["kind"],kind)
            self.assertEqual(r["company"],"empresa_a")
            self.assertLessEqual(len(r["rows"]),2)
    def test_units_and_filters(self):
        c=Client(self.server);c.login()
        code,r,_=c.call("POST","/operations",{"kind":"stock","query":"MP-RES"})
        self.assertEqual(code,200)
        self.assertEqual(r["rows"][0]["unit"],"KG")
        for body in ({"kind":"sql"},{"kind":"stock","limit":101},{"kind":"stock","company":"empresa_b"},{"kind":"capacity","blocked_only":True}):
            self.assertEqual(c.call("POST","/operations",body)[0],400)
    def test_blocked_filter(self):
        c=Client(self.server);c.login()
        code,r,_=c.call("POST","/operations",{"kind":"production","scenario":"confirmed_only","blocked_only":True})
        self.assertEqual(code,200)
        self.assertTrue(all(x["status"]=="blocked" for x in r["rows"]))
if __name__=="__main__":
    unittest.main()
