import copy
import unittest
from decimal import Decimal
from simulation_identity import derive,mark
from normalizer import ConfigurationError

class SimulationIdentityTests(unittest.TestCase):
    def test_deterministic_and_key_order(self):
        self.assertEqual(derive("base","kind",{"b":2,"a":Decimal("1.5")}),
                         derive("base","kind",{"a":Decimal("1.5"),"b":2}))

    def test_scope_changes_identity(self):
        a=derive("base","kind",{"a":1})
        for base,kind,inputs in (("other","kind",{"a":1}),("base","other",{"a":1}),("base","kind",{"a":2})):
            self.assertNotEqual(a,derive(base,kind,inputs))

    def test_chain_and_original(self):
        base={"profile_hash":"base","data":{}}
        changed=copy.deepcopy(base)
        first=mark(changed,"master",{})
        second=mark(changed,"forecast",{"quantity":Decimal(2)})
        self.assertNotEqual(first,second)
        self.assertEqual(changed["base_profile_hash"],"base")
        self.assertTrue(changed["simulation_only"])
        self.assertEqual(base,{"profile_hash":"base","data":{}})

    def test_invalid_identity(self):
        with self.assertRaises(ConfigurationError):
            derive("","kind",{})
        with self.assertRaises(ValueError):
            derive("base","kind",{"x":float("nan")})

if __name__=="__main__":
    unittest.main()
