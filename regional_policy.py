"""Static regional allowances with optional, separate emergency credit."""
import json


def nonnegative(value):
    return type(value) is int and value >= 0


class RegionalPolicy:
    """One epoch, preserved local state, no network, grants or replay protocol."""
    def __init__(self, total, allocations, emergency):
        normal = dict(allocations)
        extra = dict(emergency)
        if (not nonnegative(total) or set(normal) != set(extra)
            or any(not isinstance(r,str) or not r for r in normal)
            or any(not nonnegative(v) for v in list(normal.values())+list(extra.values()))
            or sum(normal.values()) > total):
            raise ValueError("invalid regional configuration")
        self.total = total
        self._normal = normal
        self._emergency = extra
        self._normal_used = dict.fromkeys(normal,0)
        self._emergency_used = dict.fromkeys(normal,0)
        self._connected = dict.fromkeys(normal,True)

    def connected(self,region,value):
        if region not in self._connected or type(value) is not bool:
            raise ValueError("invalid region or connectivity")
        self._connected[region] = value

    def admit(self,region,cost=1):
        if type(cost) is not int or cost<=0:
            raise ValueError("cost must be positive integer")
        if region not in self._normal:
            return "unknown_region"
        if cost <= self._normal[region]-self._normal_used[region]:
            self._normal_used[region]+=cost
            return "normal"
        if not self._connected[region] and cost<=self._emergency[region]-self._emergency_used[region]:
            self._emergency_used[region]+=cost
            return "emergency"
        return "denied"

    def snapshot(self):
        return {"normal_allocated":sum(self._normal.values()),
                "emergency_allocated":sum(self._emergency.values()),
                "contract_bound":self.total+sum(self._emergency.values()),
                "normal_used":dict(self._normal_used),
                "emergency_used":dict(self._emergency_used),
                "connected":dict(self._connected),
                "total_used":sum(self._normal_used.values())+sum(self._emergency_used.values())}


def main():
    for name, extra in (("strict",{"A":0,"B":0}),("emergency",{"A":1,"B":1})):
        p=RegionalPolicy(10,{"A":6,"B":4},extra)
        for region in ("A","B"):
            p.connected(region,False)
        outcomes={r:[p.admit(r) for _ in range(n)] for r,n in (("A",8),("B",6))}
        print(json.dumps({"policy":name,"phase":"partition","outcomes":outcomes,**p.snapshot()}))
        for region in ("A","B"):
            p.connected(region,True)
        outcomes={r:p.admit(r) for r in ("A","B")}
        print(json.dumps({"policy":name,"phase":"reconnect","outcomes":outcomes,**p.snapshot()}))


if __name__=="__main__":
    main()
