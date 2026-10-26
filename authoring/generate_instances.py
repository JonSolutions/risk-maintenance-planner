#!/usr/bin/env python3
import json,random,sys

def generate(seed,A,T,N,instance_id):
    rng=random.Random(seed)
    assets=[f'A{a:02d}' for a in range(A)]
    weights=[rng.randint(1,7) for _ in range(N)]
    regimes=[rng.randrange(4) for _ in range(N)]
    scenarios=[]
    for s in range(N):
        r=regimes[s]; latent=r; shock=[]; bulletin_bias=[]
        bias=rng.choice([-1,0,0,0,1])
        for t in range(T):
            bulletin_bias.append(rng.choice([-2,-1,0,0,0,1,2]) + (1 if latent==3 else 0))
            row=[]
            for a in range(A):
                p=.12+.10*(r==a%4)+.06*((latent+a+t)%3==0)
                x=(1 if rng.random()<p else 0)+(1 if rng.random()<p*.30 else 0)
                row.append(x)
            shock.append(row)
            if rng.random()<.15: latent=(latent+rng.choice([-1,1]))%4
        scenarios.append({'id':f'S{s:03d}','weight':weights[s],'quick_bias':bias,'bulletin_bias':bulletin_bias,'shock':shock})
    initial=[rng.randint(0,2) for _ in range(A)]
    cap=6
    bulletin_coeff=[1+(a%2) for a in range(A)]
    # Four public categories. Scores are policy-dependent because current damage depends on prior maintenance.
    bulletin_thresholds=[A+2,2*A+5,3*A+9]
    stages=[]
    for t in range(T):
        raw=[tuple([0]*A)]
        for a in range(A):
            x=[0]*A;x[a]=1;raw.append(tuple(x))
        for a in range(min(A,2)):
            x=[0]*A;x[(a+t)%A]=2;raw.append(tuple(x))
        for j in range(min(A,3)):
            a=j;b=(j+2+t)%A
            if a!=b:
                x=[0]*A;x[a]=1;x[b]=1;raw.append(tuple(x))
        panels=[]
        for idx,modes in enumerate(sorted(set(raw))):
            names=['none' if q==0 else 'quick' if q==1 else 'lab' for q in modes]
            units=sum(1 if q==1 else 2 if q==2 else 0 for q in modes)
            money=sum((1+(a+t)%2) if q in (1,2) else 0 for a,q in enumerate(modes))
            panels.append({'id':f'P{t:02d}_{idx:02d}','modes':names,'units':units,'cost':100*money+idx})
        maint=[100*(5+((2*a+t)%5))+(1<<a) for a in range(A)]
        stages.append({'panels':panels,'crew_capacity':1+(1 if t%3==2 else 0),'min_operating':max(1,A-2),
                       'maintenance_cost':maint,'system_penalty':[100*x for x in [0,0,4,12,28,55,95,150,230][:A+1]]})
    risk_cost=[[100*((2+a%3)*d*d+(a%2)*d) for d in range(cap+1)] for a in range(A)]
    return {
      'format_version':1,'instance_id':instance_id,'assets':assets,'horizon':T,'damage_cap':cap,
      'severe_threshold':4,'initial_damage':initial,'inspection_budget':max(3,T-1),
      'bulletin_coeff':bulletin_coeff,'bulletin_thresholds':bulletin_thresholds,
      'risk':{'alpha_num':3,'alpha_den':4,'lambda_num':1,'lambda_den':3},
      'risk_cost':risk_cost,'terminal_scale':[100*(2+a%3) for a in range(A)],'stages':stages,'scenarios':scenarios
    }

if __name__=='__main__':
    seed,A,T,N,out,instance_id=sys.argv[1:]
    d=generate(int(seed),int(A),int(T),int(N),instance_id)
    with open(out,'w') as f:json.dump(d,f,sort_keys=True,separators=(',',':'))
