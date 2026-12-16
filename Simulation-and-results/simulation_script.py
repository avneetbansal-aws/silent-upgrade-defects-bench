"""Synthetic simulation: acceptance-based vs semantic success of K8s upgrade migration methods.
All probabilities below are ASSUMED parameters, not measurements of any real model."""
import random, csv, json, statistics as st, sys
TARGETS=[1.22,1.25,1.26,1.29,1.32]
# name, removed_in, tool_converts_correctly(M0), p_rejected_if_wrong (dry-run catches), hard(bool), m3_detect_if_silent
ITEMS=[
("Ingress",1.22,True,0.15,False,0.0),
("CustomResourceDefinition",1.22,False,0.90,True,0.0),
("ValidatingWebhookConfiguration",1.22,True,0.90,False,0.0),
("APIService",1.22,True,0.90,False,0.0),
("CertificateSigningRequest",1.22,False,0.90,False,0.0),
("RBAC Role/Binding",1.22,True,0.90,False,0.0),
("PodSecurityPolicy",1.25,False,0.00,True,0.0),
("CronJob",1.25,True,0.90,False,0.0),
("PodDisruptionBudget",1.25,True,0.00,False,0.0),
("EndpointSlice",1.25,False,0.00,True,0.0),
("Event",1.25,True,0.90,False,0.0),
("RuntimeClass",1.25,True,0.90,False,0.0),
("HorizontalPodAutoscaler",1.26,True,0.30,False,0.30),
("FlowSchema v1beta1",1.26,True,0.90,False,0.0),
("PriorityLevelConfiguration",1.26,True,0.90,False,0.0),
("FlowSchema v1beta2",1.29,True,0.90,False,0.0),
("FlowSchema v1beta3",1.32,True,0.90,False,0.0)]
def profile(easy,hard):  # P(first attempt correct)
    return {i[0]:(hard if i[4] else easy) for i in ITEMS}
PROFILES={"weak":(0.60,0.15),"strong":(0.92,0.50)}
RETRY_BOOST=0.25; MAX_ROUNDS=3
def scenarios(n=30,seed=7):
    r=random.Random(seed);out=[]
    for k in range(n):
        t=TARGETS[k%5]; pool=[i for i in ITEMS if i[1]<=t]
        out.append((t,r.sample(pool,min(len(pool),r.randint(5,8)))))
    return out
def run_item(method,item,p,rng):
    name,_,conv,prej,hard,det=item
    if method=="M0":
        return "correct" if conv else "rejected"   # stale manifest left in place -> API rejects
    state=None;pc=p
    for rd in range(1 if method=="M1" else MAX_ROUNDS):
        if rng.random()<pc: return "correct"
        if rng.random()<prej:
            state="rejected"
            if method=="M1": return state
            pc=min(0.99,pc+RETRY_BOOST); continue      # M2/M3 see dry-run error and retry
        state="silent"
        if method=="M3" and rng.random()<det:
            pc=min(0.99,pc+RETRY_BOOST); continue      # generic status signal triggers retry
        return state
    return state
def run(method,easy,hard,reps,seed):
    rng=random.Random(seed);sc=scenarios();rows=[]
    for rep in range(reps):
        for si,(t,items) in enumerate(sc):
            p=profile(easy,hard);res=[run_item(method,it,p[it[0]],rng) for it in items]
            rows.append((si,t,len(items),res.count("correct"),res.count("rejected"),res.count("silent")))
    return rows
def summarize(rows):
    n=len(rows)
    acc=sum(1 for r in rows if r[4]==0)/n          # cluster accepts everything
    sem=sum(1 for r in rows if r[4]==0 and r[5]==0)/n
    cor=sum(r[3] for r in rows)/sum(r[2] for r in rows)
    sil=sum(r[5] for r in rows)/n
    return dict(accepted_rate=acc,semantic_success=sem,item_correct=cor,silent_defects_per_scenario=sil,
                silent_among_accepted=sum(1 for r in rows if r[4]==0 and r[5]>0)/max(1,sum(1 for r in rows if r[4]==0)))
if __name__=="__main__":
    REPS=2000;out=[]
    for m in ["M0","M1","M2","M3"]:
        for pn,(e,h) in PROFILES.items():
            if m=="M0" and pn=="strong": continue
            s=summarize(run(m,e,h,REPS,seed=11)); out.append(dict(method=m,profile=("n/a" if m=="M0" else pn),**s))
    with open("/mnt/user-data/outputs/simulation_results.csv","w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(out[0]));w.writeheader()
        for r in out: w.writerow({k:(round(v,4) if isinstance(v,float) else v) for k,v in r.items()})
    # sensitivity: M2, hard-item p sweep, easy fixed at 0.9
    sens=[]
    for h in [0.1,0.2,0.3,0.4,0.5,0.6,0.7,0.8,0.9]:
        s=summarize(run("M2",0.9,h,1000,seed=5)); sens.append(dict(hard_p=h,**s))
    with open("/mnt/user-data/outputs/simulation_sensitivity.csv","w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(sens[0]));w.writeheader()
        for r in sens: w.writerow({k:(round(v,4) if isinstance(v,float) else v) for k,v in r.items()})
    json.dump(dict(targets=TARGETS,retry_boost=RETRY_BOOST,max_rounds=MAX_ROUNDS,profiles=PROFILES,reps=REPS,
                   items=[dict(name=i[0],removed_in=i[1],m0_correct=i[2],p_dryrun_rejects_wrong=i[3],hard=i[4],m3_detect=i[5]) for i in ITEMS]),
              open("/mnt/user-data/outputs/simulation_parameters.json","w"),indent=1)
    for r in out: print(r)
    print();[print(r) for r in sens]
