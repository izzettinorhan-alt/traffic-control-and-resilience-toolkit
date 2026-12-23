"""In-process hierarchical unit accounting, trusted finite identity registry."""
from threading import Lock
import json


def valid_cap(v):
    return type(v) is int and v >= 0


def name(v):
    return isinstance(v,str) and bool(v)


class Hierarchy:
    def __init__(self,global_cap,tenant_caps,principal_tenants,principal_caps,route_caps):
        tenants=dict(tenant_caps)
        principal_tenants=dict(principal_tenants)
        principals=dict(principal_caps)
        routes=dict(route_caps)
        if (not valid_cap(global_cap)
            or any(not name(k) or not valid_cap(v) for k,v in tenants.items())
            or set(principals)!=set(principal_tenants)
            or any(not name(p) or not valid_cap(v) for p,v in principals.items())
            or any(not name(t) or t not in tenants for t in principal_tenants.values())
            or any(not isinstance(k,tuple) or len(k)!=2 or not name(k[0])
                   or k[0] not in tenants or not name(k[1]) or not valid_cap(v)
                   for k,v in routes.items())):
            raise ValueError("invalid registry or quota configuration")
        self._global_cap=global_cap
        self._tenants=tenants
        self._principal_tenants=principal_tenants
        self._principals=principals
        self._routes=routes
        self._global_used=0
        self._tenant_used=dict.fromkeys(tenants,0)
        self._principal_used=dict.fromkeys(principals,0)
        self._route_used=dict.fromkeys(routes,0)
        self._lock=Lock()

    def admit(self,principal,route,cost=1):
        if type(cost) is not int or cost<=0:
            raise ValueError("cost must be positive integer")
        if not name(principal) or not name(route):
            return "invalid_identity"
        with self._lock:
            if principal not in self._principal_tenants:
                return "unknown_principal"
            tenant=self._principal_tenants[principal]
            key=(tenant,route)
            if key not in self._routes:
                return "unknown_route"
            checks=(
                ("global",self._global_used,self._global_cap),
                ("tenant",self._tenant_used[tenant],self._tenants[tenant]),
                ("principal",self._principal_used[principal],self._principals[principal]),
                ("route",self._route_used[key],self._routes[key]),
            )
            for scope,used,cap in checks:
                if cost>cap-used:
                    return scope+"_cap"
            self._global_used+=cost
            self._tenant_used[tenant]+=cost
            self._principal_used[principal]+=cost
            self._route_used[key]+=cost
            return "admitted"

    def snapshot(self):
        with self._lock:
            routes={tenant:{} for tenant in self._tenants}
            for (t,r),used in self._route_used.items():
                routes[t][r]=used
            return {"global_used":self._global_used,
                    "tenants":dict(self._tenant_used),
                    "principals":dict(self._principal_used),
                    "routes":routes,
                    "scope_count":1+len(self._tenant_used)+len(self._principal_used)+len(self._route_used)}


def example():
    return Hierarchy(10,{"A":6,"B":6},{"alice":"A","amy":"A","ben":"B"},
                     {"alice":4,"amy":4,"ben":5},
                     {("A","export"):3,("A","preview"):6,("B","preview"):6})


def main():
    h=example()
    for principal,route,cost in (
        ("alice","export",3),("alice","export",1),("amy","preview",3),
        ("amy","preview",1),("ben","preview",4),("ben","preview",1),
        ("unknown","preview",1),("alice","unconfigured",1),
    ):
        result=h.admit(principal,route,cost)
        print(json.dumps({"principal":principal,"route":route,"cost":cost,
                          "decision":result,**h.snapshot()}))


if __name__=="__main__":
    main()
