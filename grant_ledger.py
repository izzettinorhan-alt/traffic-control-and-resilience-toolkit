"""Single-process reservation accounting; no distributed expiry or fencing."""
from dataclasses import dataclass, field
import json


@dataclass
class Grant:
    amount: int
    spent: int = 0
    closed: bool = False
    decisions: dict = field(default_factory=dict)


def positive(value):
    if type(value) is not int or value<=0:
        raise ValueError("expected positive integer")


class Ledger:
    def __init__(self,total):
        if type(total) is not int or total<0:
            raise ValueError("invalid global total")
        self.total=total
        self.unallocated=total
        self.grants={}
        self.issues={}

    def issue(self,grant_id,amount):
        positive(amount)
        if not isinstance(grant_id,str) or not grant_id:
            raise ValueError("invalid grant id")
        if grant_id in self.issues:
            old_amount,outcome=self.issues[grant_id]
            if old_amount!=amount:
                raise ValueError("grant parameter mismatch")
            return outcome
        accepted=amount<=self.unallocated
        if accepted:
            self.unallocated-=amount
            self.grants[grant_id]=Grant(amount)
        self.issues[grant_id]=(amount,accepted)
        return accepted

    def spend(self,grant_id,intent,cost):
        positive(cost)
        if not isinstance(intent,str) or not intent:
            raise ValueError("invalid spend id")
        g=self.grants[grant_id]
        if intent in g.decisions:
            old_cost,outcome=g.decisions[intent]
            if old_cost!=cost:
                raise ValueError("spend parameter mismatch")
            return outcome
        allowed=not g.closed and cost<=g.amount-g.spent
        if allowed:
            g.spent+=cost
        g.decisions[intent]=(cost,allowed)
        return allowed

    def close(self,grant_id):
        """Confirmed local settlement. A replay returns no new credit."""
        g=self.grants[grant_id]
        if g.closed:
            return 0
        g.closed=True
        returned=g.amount-g.spent
        self.unallocated+=returned
        return returned

    def snapshot(self):
        remaining=sum(g.amount-g.spent for g in self.grants.values() if not g.closed)
        spent=sum(g.spent for g in self.grants.values())
        return {"unallocated":self.unallocated,"active_remaining":remaining,
                "spent":spent,"total":self.total}


def main():
    ledger=Ledger(12)
    actions=[("start",lambda:None),
             ("grant A 5",lambda:ledger.issue("A",5)),
             ("grant B 4",lambda:ledger.issue("B",4)),
             ("A spends 4",lambda:ledger.spend("A","a1",4)),
             ("B spends 1",lambda:ledger.spend("B","b1",1)),
             ("close A",lambda:ledger.close("A")),
             ("grant C 4",lambda:ledger.issue("C",4))]
    for label,action in actions:
        result=action()
        print(json.dumps({"action":label,"result":result,**ledger.snapshot()}))


if __name__=="__main__":
    main()
