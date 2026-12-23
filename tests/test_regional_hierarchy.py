from concurrent.futures import ThreadPoolExecutor
import random
import unittest
from regional_policy import RegionalPolicy
from hierarchy_model import Hierarchy, example


class RegionalTests(unittest.TestCase):
    def test_partition_table(self):
        for extra,expected in ((0,(6,4)),(1,(7,5))):
            p=RegionalPolicy(10,{"A":6,"B":4},{"A":extra,"B":extra})
            for r in ("A","B"):
                p.connected(r,False)
            admitted=[sum(p.admit(r)!="denied" for _ in range(n))
                      for r,n in (("A",8),("B",6))]
            self.assertEqual(tuple(admitted),expected)
            self.assertEqual(p.snapshot()["total_used"],sum(expected))

    def test_emergency_only_during_partition(self):
        p=RegionalPolicy(1,{"r":1},{"r":1})
        self.assertEqual(p.admit("r"),"normal")
        self.assertEqual(p.admit("r"),"denied")
        p.connected("r",False)
        self.assertEqual(p.admit("r"),"emergency")
        for _ in range(4):
            p.connected("r",True);p.connected("r",False)
            self.assertEqual(p.admit("r"),"denied")
        self.assertEqual(p.snapshot()["total_used"],2)

    def test_no_split_debit(self):
        p=RegionalPolicy(1,{"r":1},{"r":2})
        p.connected("r",False)
        self.assertEqual(p.admit("r",3),"denied")
        self.assertEqual(p.snapshot()["total_used"],0)
        self.assertEqual(p.admit("r",2),"emergency")
        self.assertEqual(p.admit("r",1),"normal")

    def test_disconnected_normal_credit(self):
        p=RegionalPolicy(4,{"r":4},{"r":0})
        p.connected("r",False)
        self.assertEqual(p.admit("r",3),"normal")
        self.assertEqual(p.admit("r",1),"normal")
        self.assertEqual(p.admit("r"),"denied")

    def test_seeded_bounds(self):
        rng=random.Random(6614)
        allocation={"A":6,"B":4,"C":2}
        emergency={"A":1,"B":2,"C":0}
        p=RegionalPolicy(15,allocation,emergency)
        for _ in range(600):
            r=rng.choice(list(allocation))
            if rng.randrange(3)==0:
                p.connected(r,rng.choice((True,False)))
            else:
                p.admit(r,rng.randrange(1,5))
            s=p.snapshot()
            self.assertLessEqual(s["total_used"],15+3)
            self.assertLessEqual(s["total_used"],sum(allocation.values())+sum(emergency.values()))
            for region in allocation:
                self.assertLessEqual(s["normal_used"][region],allocation[region])
                self.assertLessEqual(s["emergency_used"][region],emergency[region])

    def test_invalid_config(self):
        for args in ((3,{"A":4},{"A":0}),(3,{"A":1},{"B":0}),
                     (3,{"A":-1},{"A":0}),(3,{"A":1},{"A":-1}),
                     (True,{"A":1},{"A":0})):
            with self.subTest(args=args),self.assertRaises(ValueError):
                RegionalPolicy(*args)

    def test_unknown_and_invalid_unchanged(self):
        p=RegionalPolicy(3,{"A":1},{"A":0})
        before=p.snapshot()
        self.assertEqual(p.admit("x"),"unknown_region")
        for c in (0,-1,True,1.5):
            with self.assertRaises(ValueError):
                p.admit("A",c)
        with self.assertRaises(ValueError):
            p.connected("x",True)
        self.assertEqual(p.snapshot(),before)


class HierarchyTests(unittest.TestCase):
    def invariant(self,h):
        s=h.snapshot()
        g=s["global_used"]
        self.assertEqual(sum(s["tenants"].values()),g)
        self.assertEqual(sum(s["principals"].values()),g)
        self.assertEqual(sum(sum(r.values()) for r in s["routes"].values()),g)

    def test_chapter_trace(self):
        h=example()
        trace=[("alice","export",3),("alice","export",1),("amy","preview",3),
               ("amy","preview",1),("ben","preview",4),("ben","preview",1)]
        outcomes=[]
        for args in trace:
            before=h.snapshot()
            result=h.admit(*args)
            if result!="admitted":
                self.assertEqual(h.snapshot(),before)
            outcomes.append((result,h.snapshot()["global_used"]))
            self.invariant(h)
        self.assertEqual(outcomes,[("admitted",3),("route_cap",3),("admitted",6),
                                   ("tenant_cap",6),("admitted",10),("global_cap",10)])

    def test_principal_limit(self):
        h=example()
        self.assertEqual(h.admit("alice","preview",4),"admitted")
        before=h.snapshot()
        self.assertEqual(h.admit("alice","preview",1),"principal_cap")
        self.assertEqual(h.snapshot(),before)

    def test_fixed_identity_state(self):
        h=example()
        before=h.snapshot()
        for i in range(100):
            self.assertEqual(h.admit(f"unregistered-{i}","preview"),"unknown_principal")
            self.assertEqual(h.admit("alice",f"unregistered-{i}"),"unknown_route")
        self.assertEqual(h.snapshot(),before)

    def test_concurrent_joint_caps(self):
        h=example()
        trace=[("alice","export",1),("amy","preview",1),("ben","preview",1)]*40
        with ThreadPoolExecutor(max_workers=8) as pool:
            results=list(pool.map(lambda a:h.admit(*a),trace))
        state=h.snapshot()
        self.assertEqual(results.count("admitted"),state["global_used"])
        self.assertLessEqual(state["global_used"],10)
        self.assertLessEqual(state["tenants"]["A"],6)
        self.assertLessEqual(state["tenants"]["B"],6)
        for p,cap in (("alice",4),("amy",4),("ben",5)):
            self.assertLessEqual(state["principals"][p],cap)
        self.assertLessEqual(state["routes"]["A"]["export"],3)
        self.invariant(h)

    def test_oversubscribed_upper_bounds(self):
        h=Hierarchy(4,{"A":4,"B":4},{"a":"A","b":"B"},{"a":4,"b":4},
                    {("A","p"):4,("B","p"):4})
        self.assertEqual(h.admit("a","p",4),"admitted")
        self.assertEqual(h.admit("b","p",1),"global_cap")
        self.invariant(h)

    def test_invalid_inputs(self):
        h=example();before=h.snapshot()
        for c in (0,-1,True,1.1):
            with self.assertRaises(ValueError):
                h.admit("alice","preview",c)
        self.assertEqual(h.admit(None,"preview"),"invalid_identity")
        self.assertEqual(h.snapshot(),before)

    def test_invalid_registry(self):
        with self.assertRaises(ValueError):
            Hierarchy(4,{"A":4},{"p":"B"},{"p":4},{("A","x"):4})
        with self.assertRaises(ValueError):
            Hierarchy(4,{"A":4},{"p":"A"},{},{("A","x"):4})
        with self.assertRaises(ValueError):
            Hierarchy(4,{"A":4},{"p":"A"},{"p":4},{("B","x"):4})

    def test_registry_copied(self):
        caps={"A":2}
        h=Hierarchy(3,caps,{"a":"A"},{"a":3},{("A","x"):3})
        caps["A"]=100
        self.assertEqual(h.admit("a","x",3),"tenant_cap")
        self.assertEqual(h.snapshot()["global_used"],0)


if __name__=="__main__":
    unittest.main()
