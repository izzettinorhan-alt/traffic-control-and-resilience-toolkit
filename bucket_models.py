"""Sequential weighted token/debt meters and ideal FIFO work shaper."""
from fractions import Fraction
import json


class WeightedClock:
    def __init__(self, capacity, rate):
        if type(capacity) is not int or capacity < 0:
            raise ValueError("capacity must be a nonnegative integer")
        if type(rate) not in (int, Fraction) or rate < 0:
            raise ValueError("rate must be a nonnegative exact rational")
        self.capacity = capacity
        self.rate = Fraction(rate)
        self.last = 0

    def step(self, t, cost):
        if type(t) is not int or t < self.last:
            raise ValueError("timestamp must be nonnegative nondecreasing integer")
        if type(cost) is not int or cost <= 0:
            raise ValueError("cost must be positive integer")
        delta = t - self.last
        self.last = t
        return delta


class TokenBucket(WeightedClock):
    def __init__(self, capacity, rate):
        super().__init__(capacity, rate)
        self.balance = Fraction(capacity)
        self.available = self.balance

    def allow(self, t, cost=1):
        delta = self.step(t, cost)
        self.available = min(Fraction(self.capacity), self.balance + self.rate * delta)
        self.balance = self.available
        if cost > self.balance:
            return False
        self.balance -= cost
        return True


class DebtMeter(WeightedClock):
    def __init__(self, capacity, rate):
        super().__init__(capacity, rate)
        self.debt = Fraction(0)

    def allow(self, t, cost=1):
        delta = self.step(t, cost)
        self.debt = max(Fraction(0), self.debt - self.rate * delta)
        if self.debt + cost > self.capacity:
            return False
        self.debt += cost
        return True


class FIFOShaper(WeightedClock):
    def __init__(self, capacity, rate):
        super().__init__(capacity, rate)
        if self.rate == 0:
            raise ValueError("shaper rate must be positive")
        self.finish = Fraction(0)

    def offer(self, t, cost=1):
        """Return predicted finish time, or None for overflow rejection."""
        self.step(t, cost)
        start = max(Fraction(t), self.finish)
        backlog = self.rate * (start - t)
        if backlog + cost > self.capacity:
            return None
        self.finish = start + cost / self.rate
        return self.finish


def main():
    token = TokenBucket(5,Fraction(1,2))
    debt = DebtMeter(5,Fraction(1,2))
    for t,c in [(0,3),(0,3),(1,2),(2,2),(4,2)]:
        accepted=token.allow(t,c)
        dual=debt.allow(t,c)
        print(json.dumps({"case":"weighted","tick":t,"cost":c,
                          "available":str(token.available),"accepted":accepted,
                          "balance":str(token.balance),"debt":str(debt.debt),
                          "dual":dual}))
    for rate in (Fraction(1), Fraction(1,2)):
        shaper=FIFOShaper(4,rate)
        meter=DebtMeter(4,rate)
        for t,g in [(0,4),(1,2),(2,1)]:
            for _ in range(g):
                result=shaper.offer(t)
                print(json.dumps({"case":"shaper","rate":str(rate),"tick":t,
                                  "accepted":result is not None,
                                  "finish":str(result) if result is not None else None,
                                  "meter_accepted":meter.allow(t)}))


if __name__=="__main__":
    main()
