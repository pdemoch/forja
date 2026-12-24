import unittest
from http.server import ThreadingHTTPServer
from threading import Thread
from urllib.request import urlopen
from urllib.error import HTTPError

from decision_center import load_company,render,handler,VIEWS,SCENARIOS,table

class DecisionCenterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data={k:load_company(k) for k in ("empresa_a","empresa_b")}

    def test_all_views_and_scenarios(self):
        for company,d in self.data.items():
            for view in VIEWS:
                for scenario in SCENARIOS:
                    with self.subTest(company=company,view=view,scenario=scenario):
                        page=render(d,company,view,scenario,"MP-RES")
                        self.assertIn("FORJA",page)
                        self.assertIn(VIEWS[view],page)
                        self.assertIn("AMBIENTE DE SIMULAÇÃO",page)

    def test_strategy_and_planning_controls(self):
        a,b=self.data["empresa_a"],self.data["empresa_b"]
        self.assertEqual(len(a["snapshot"]["data"]["planned_production"]),6)
        self.assertEqual(len(b["snapshot"]["data"]["planned_production"]),0)
        self.assertEqual(sum(r["status"]=="blocked" for r in a["analysis"]["screens"]["confirmed_only"]["orders"]),10)
        self.assertEqual(sum(r["status"]=="blocked" for r in a["analysis"]["screens"]["negotiation_and_residual_new"]["orders"]),0)

    def test_escape_table_values(self):
        page=table(["<x>"],[("<script>alert(1)</script>",)])
        self.assertNotIn("<script>",page)
        self.assertIn("&lt;script&gt;",page)

    def test_http_routes(self):
        with ThreadingHTTPServer(("127.0.0.1",0),handler(self.data)) as server:
            thread=Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                url="http://127.0.0.1:"+str(server.server_port)
                with urlopen(url+"/?view=stock&sku=MP-RES",timeout=5) as response:
                    self.assertEqual(response.status,200)
                    self.assertIn("Razão diário",response.read().decode("utf-8"))
                for suffix,code in (("/bad",404),("/?company=bad",400),("/?sku=bad",400)):
                    with self.assertRaises(HTTPError) as caught:
                        urlopen(url+suffix,timeout=5)
                    self.assertEqual(caught.exception.code,code)
                    caught.exception.close()
            finally:
                server.shutdown()
                thread.join(timeout=5)

if __name__=="__main__":
    unittest.main()
