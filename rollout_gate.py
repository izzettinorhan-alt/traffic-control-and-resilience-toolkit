"""Predeclared, deterministic canary decision; not statistical inference."""
import json

def decide(samples, min_offered=100, max_failure_pct=5, max_peak=8):
    if any(type(v) is not int or v<0 for v in (min_offered,max_failure_pct,max_peak)) or min_offered==0 or max_failure_pct>100:
        raise ValueError("invalid thresholds")
    n,failed,peak=samples
    if any(type(v) is not int or v<0 for v in samples) or failed>n:
        raise ValueError("invalid counts")
    if peak>max_peak:
        return "rollback"
    if n<min_offered:
        return "hold"
    if 100*failed>max_failure_pct*n:
        return "rollback"
    return "eligible_for_review"

if __name__=="__main__":
    for s in [(20,0,6),(100,5,8),(100,6,7),(10,0,9)]:
        print(json.dumps({"offered":s[0],"failed":s[1],"peak":s[2],"decision":decide(s)}))
