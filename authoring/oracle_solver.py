#!/usr/bin/env python3
"""Independent authoring oracle using frozenset information states."""
import json,hashlib,sys
from functools import cache
from itertools import combinations
TIE=1e-12

def solve(data):
    assets=tuple(data['assets']); A=len(assets); scenarios=tuple(data['scenarios']); N=len(scenarios); T=int(data['horizon'])
    W=tuple(int(s['weight']) for s in scenarios); cap=int(data['damage_cap']); idx={a:i for i,a in enumerate(assets)}
    alpha=int(data['risk']['alpha_num'])/int(data['risk']['alpha_den']); lam=int(data['risk']['lambda_num'])/int(data['risk']['lambda_den'])
    inspect_dec={};maint_dec={}
    def mass(B): return sum(W[s] for s in B)
    def risk(items):
        total=sum(w for w,_ in items); mean=sum(w*v for w,v in items)/total; tail=total*(1-alpha)
        if tail<=0: cvar=max(v for _,v in items)
        else:
            rem=tail;acc=0.0
            for w,v in sorted(items,key=lambda x:(x[1],x[0]),reverse=True):
                q=min(float(w),rem);acc+=q*v;rem-=q
                if rem<=1e-15:break
            cvar=acc/tail
        return (1-lam)*mean+lam*cvar
    def damage(s,t,a,last):
        d=0 if last>=0 else int(data['initial_damage'][a])
        for u in range(last+1,t+1): d+=int(scenarios[s]['shock'][u][a])
        return min(cap,d)
    def public_signal(s,t,resets):
        score=int(scenarios[s]['bulletin_bias'][t])
        for a,c in enumerate(data['bulletin_coeff']): score += int(c)*damage(s,t,a,resets[a])
        bucket=0
        for th in data['bulletin_thresholds']:
            if score>int(th): bucket+=1
        return str(bucket)
    def public_parts(B,t,resets):
        g={}
        for s in B:g.setdefault(public_signal(s,t,resets),set()).add(s)
        return [(k,frozenset(v)) for k,v in sorted(g.items())]
    def quick_obs(s,t,resets,panel):
        bias=int(scenarios[s]['quick_bias']);o=[]
        for a,mode in enumerate(panel['modes']):
            if mode!='quick':continue
            z=max(0,min(cap,damage(s,t,a,resets[a])+bias));o.append(0 if z<=1 else 1 if z<=3 else 2)
        return tuple(o)
    def quick_parts(B,t,resets,panel):
        g={}
        for s in B:g.setdefault(quick_obs(s,t,resets,panel),set()).add(s)
        return [(k,frozenset(v)) for k,v in sorted(g.items())]
    def lab_assets(panel): return tuple(a for a,m in enumerate(panel['modes']) if m=='lab')
    def delayed_lab(s,t,resets,labs): return tuple(damage(s,t,a,resets[a]) for a in labs)
    def next_parts(B,t,sample_resets,labs,next_resets):
        g={}
        for s in B:
            key=(delayed_lab(s,t,sample_resets,labs),public_signal(s,t+1,next_resets));g.setdefault(key,set()).add(s)
        return [(k,frozenset(v)) for k,v in sorted(g.items())]
    def next_group(B,t,sample_resets,labs,next_resets,s):
        key=(delayed_lab(s,t,sample_resets,labs),public_signal(s,t+1,next_resets))
        return frozenset(q for q in B if (delayed_lab(q,t,sample_resets,labs),public_signal(q,t+1,next_resets))==key)
    def maintenance_actions(t):
        st=data['stages'][t];lim=min(int(st['crew_capacity']),A-int(st['min_operating']))
        for k in range(lim+1):
            yield from combinations(range(A),k)

    @cache
    def I(t,B,resets,budget):
        best=None
        for panel in sorted(data['stages'][t]['panels'],key=lambda p:p['id']):
            units=int(panel['units'])
            if units>budget:continue
            labs=lab_assets(panel)
            branches=[(mass(G),M(t,G,resets,budget-units,labs)) for _,G in quick_parts(B,t,resets,panel)]
            v=float(panel['cost'])+risk(branches);pid=panel['id']
            if best is None or v<best[0]-TIE or (abs(v-best[0])<=TIE and pid<best[1]):best=(v,pid)
        inspect_dec[(t,B,resets,budget)]=best[1];return best[0]

    @cache
    def M(t,B,resets,budget,labs):
        st=data['stages'][t];best=None
        for comb in maintenance_actions(t):
            chosen=set(comb);nr=list(resets)
            for a in chosen:nr[a]=t
            nr=tuple(nr);vals=[]
            for s in B:
                c=sum(int(st['maintenance_cost'][a]) for a in chosen);sev=0
                for a in range(A):
                    if a in chosen:continue
                    d=damage(s,t,a,resets[a]);c+=int(data['risk_cost'][a][d]);sev+=d>=int(data['severe_threshold'])
                c+=int(st['system_penalty'][sev])
                if t==T-1:
                    for a in range(A):
                        q=0 if a in chosen else damage(s,t,a,resets[a]);c+=int(data['terminal_scale'][a])*q*q
                    fut=0.0
                else:
                    fut=I(t+1,next_group(B,t,resets,labs,nr,s),nr,budget)
                vals.append((W[s],float(c)+fut))
            v=risk(vals);ids=tuple(assets[a] for a in comb)
            if best is None or v<best[0]-TIE or (abs(v-best[0])<=TIE and ids<best[1]):best=(v,ids)
        maint_dec[(t,B,resets,budget,labs)]=best[1];return best[0]

    allB=frozenset(range(N));r0=tuple([-1]*A);b0=int(data['inspection_budget'])
    root=risk([(mass(G),I(0,G,r0,b0)) for _,G in public_parts(allB,0,r0)])
    records=[];seenI=set();seenM=set()
    def maskhex(B):return format(sum(1<<s for s in B),'x')
    def panel_by_id(t,pid):return next(p for p in data['stages'][t]['panels'] if p['id']==pid)
    def walkI(t,B,r,b):
        k=(t,B,r,b)
        if k in seenI:return
        seenI.add(k);pid=inspect_dec[k];panel=panel_by_id(t,pid);labs=lab_assets(panel)
        records.append({'phase':'inspect','stage':t,'belief':maskhex(B),'last_service':list(r),'budget':b,'pending_lab':[],'action':pid})
        for _,G in quick_parts(B,t,r,panel):walkM(t,G,r,b-int(panel['units']),labs)
    def walkM(t,B,r,b,labs):
        k=(t,B,r,b,labs)
        if k in seenM:return
        seenM.add(k);ids=maint_dec[k]
        records.append({'phase':'maintain','stage':t,'belief':maskhex(B),'last_service':list(r),'budget':b,'pending_lab':[assets[a] for a in labs],'action':list(ids)})
        if t==T-1:return
        nr=list(r)
        for aid in ids:nr[idx[aid]]=t
        nr=tuple(nr)
        for _,G in next_parts(B,t,r,labs,nr):walkI(t+1,G,nr,b)
    for _,G in public_parts(allB,0,r0):walkI(0,G,r0,b0)
    records.sort(key=lambda r:(r['stage'],0 if r['phase']=='inspect' else 1,r['belief'],tuple(r['last_service']),r['budget'],tuple(r['pending_lab']),json.dumps(r['action'],separators=(',',':'))))
    canon=json.dumps(records,sort_keys=True,separators=(',',':')).encode()
    return {'format_version':1,'instance_id':data['instance_id'],'optimal_value':root,'policy_nodes':len(records),'policy_sha256':hashlib.sha256(canon).hexdigest(),'policy':records}

if __name__=='__main__':
    d=json.load(open(sys.argv[1]));o=solve(d);json.dump(o,open(sys.argv[2],'w'),sort_keys=True,separators=(',',':'))
