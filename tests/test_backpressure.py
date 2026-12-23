import asyncio
import random
import unittest
from credit_channel import demonstration
from prefetch_model import Ledger
from stream_fanout import Fanout

class ChannelTests(unittest.IsolatedAsyncioTestCase):
    async def test_fifo(self):
        r = await demonstration(2, 5)
        self.assertEqual(r["received"], list(range(5)))
        self.assertEqual(r["remaining"], 0)
    async def test_full_wait(self):
        r = await demonstration(2, 5)
        self.assertEqual(r["peak"], 2)
        events = [x["event"] for x in r["trace"]]
        self.assertEqual(events[:3], ["put", "put", "producer_waiting"])
        self.assertEqual(events[3], "get")
    async def test_capacity_one(self):
        r = await demonstration(1, 6)
        self.assertEqual(r["peak"], 1)
        self.assertEqual(r["received"], list(range(6)))
    async def test_invalid(self):
        for c,n in [(0,5),(2,2),(True,5),(2,1)]:
            with self.assertRaises(ValueError):
                await demonstration(c,n)

class PrefetchTests(unittest.TestCase):
    def test_independent_limits(self):
        b=Ledger(range(5),{"A":2,"B":1})
        self.assertIsNotNone(b.deliver("A"))
        self.assertIsNotNone(b.deliver("A"))
        self.assertIsNone(b.deliver("A"))
        self.assertIsNotNone(b.deliver("B"))
        self.assertIsNone(b.deliver("B"))
    def test_ack_refill(self):
        b=Ledger([1,2],{"A":1})
        tag,_=b.deliver("A")
        b.ack("A",tag)
        self.assertEqual(b.deliver("A")[1],2)
    def test_wrong_owner_and_duplicate(self):
        b=Ledger([1],{"A":1,"B":1})
        tag,_=b.deliver("A")
        with self.assertRaises(ValueError): b.ack("B",tag)
        b.ack("A",tag)
        with self.assertRaises(KeyError): b.ack("A",tag)
    def test_disconnect_redelivery(self):
        b=Ledger([1],{"A":1})
        t,m=b.deliver("A")
        self.assertEqual(b.disconnect("A"),1)
        t2,m2=b.deliver("A")
        self.assertEqual(m,m2)
        self.assertNotEqual(t,t2)
        with self.assertRaises(KeyError): b.ack("A",t)
    def test_invalid(self):
        with self.assertRaises(ValueError): Ledger([1,1],{"A":1})
        with self.assertRaises(ValueError): Ledger([1],{"A":0})
    def test_conservation(self):
        b=Ledger(range(20),{"A":3,"B":2})
        rng=random.Random(66)
        for _ in range(100):
            c=rng.choice(["A","B"])
            choice=rng.randrange(3)
            if choice==0: b.deliver(c)
            elif choice==1: b.disconnect(c)
            else:
                tags=[t for t,(owner,_) in b.live.items() if owner==c]
                if tags: b.ack(c,tags[0])
            self.assertEqual(sorted(list(b.ready)+[m for _,m in b.live.values()]+b.done),list(range(20)))
            self.assertTrue(all(n<=b.limits[c] for c,n in b.snapshot()["live"].items()))

class FanoutTests(unittest.TestCase):
    def test_stall_atomic(self):
        f=Fanout({"a":3,"b":3})
        f.publish(3); f.drain("a")
        before=f.snapshot()
        self.assertEqual(f.publish(1),"stalled")
        self.assertEqual(f.snapshot(),before)
    def test_disconnect(self):
        f=Fanout({"a":3,"b":3},"disconnect")
        f.publish(3); f.drain("a")
        self.assertEqual(f.publish(2),"accepted")
        self.assertEqual(f.snapshot()["active"],["a"])
        self.assertEqual(f.discarded["b"],3)
        self.assertEqual(f.used["a"],2)
    def test_oversize(self):
        f=Fanout({"a":3})
        self.assertEqual(f.publish(4),"stalled")
        self.assertEqual(f.used["a"],0)
    def test_no_subscribers(self):
        f=Fanout({"a":3},"disconnect")
        self.assertEqual(f.publish(4),"no_subscribers")
        self.assertEqual(f.publish(1),"no_subscribers")
    def test_invalid(self):
        with self.assertRaises(ValueError): Fanout({"a":0})
        with self.assertRaises(ValueError): Fanout({"a":1},"unknown")
        with self.assertRaises(ValueError): Fanout({"a":1}).publish(0)
    def test_whole_frame(self):
        f=Fanout({"a":5})
        f.publish(2); f.publish(3)
        self.assertEqual([f.drain("a") for _ in range(3)],[2,3,0])
    def test_conservation(self):
        for policy in ("stall","disconnect"):
            f=Fanout({"a":7,"b":9},policy)
            rng=random.Random(66)
            for _ in range(100):
                if rng.randrange(2): f.publish(rng.randrange(1,5))
                else: f.drain(rng.choice(["a","b"]))
                for c in f.caps:
                    self.assertEqual(f.accepted[c],f.delivered[c]+f.used[c]+f.discarded[c])
                    self.assertTrue(0<=f.used[c]<=f.caps[c])
