import tempfile
import unittest
from pathlib import Path
from validate_all import commands,execute

class ValidateAllTests(unittest.TestCase):
    def test_regression_first_and_scale_argument(self):
        jobs=commands(Path("registry"),12)
        self.assertEqual(jobs[0][1],["-m","unittest","discover","-v"])
        self.assertIn(("scale",["scale_demo.py","all","--pares","12"]),jobs)
        self.assertIn(("service_demo.py",["service_demo.py","all"]),jobs)
        self.assertIn(("service_api",["web_service_demo.py"]),jobs)
        self.assertNotIn("oracle_real_model",[k for k,_ in jobs])
    def test_optional_real_model_requires_success(self):
        jobs=commands(Path("registry"),12,"qwen-local")
        self.assertIn("--exigir-modelo",jobs[-1][1])
        self.assertEqual(jobs[-1][0],"oracle_real_model")
    def test_failures_do_not_hide_later_commands(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"log.txt"
            with p.open("w",encoding="utf-8") as log:
                rows=execute([("failure",["-c","raise SystemExit(3)"]),("success",["-c","print('evidence')"])],log)
            self.assertEqual([x["returncode"] for x in rows],[3,0])
            self.assertIn("evidence",p.read_text(encoding="utf-8"))
if __name__=="__main__":
    unittest.main()
