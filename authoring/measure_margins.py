#!/usr/bin/env python3
import json,sys,os,importlib.util
from itertools import combinations
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec=importlib.util.spec_from_file_location('ref',os.path.join(ROOT,'solution','reference_solver.py'));ref=importlib.util.module_from_spec(spec);spec.loader.exec_module(ref)

def measure(path):
    d=json.load(open(path));p=ref.Planner(d);root=p.solve_root();pol=p.collect_policy();gaps=[]
    for rec in pol:
        t=rec['stage'];m=int(rec['belief'],16);r=tuple(rec['last_service']);b=rec['budget'];vals=[]
        if rec['phase']=='inspect':
            for panel in sorted(d['stages'][t]['panels'],key=lambda x:x['id']):
                u=int(panel['units'])
                if u>b: continue
                labs=p.lab_assets(panel)
                branches=[(p.weight(g),p.solve_maintain(t,g,r,b-u,labs)) for _,g in p.quick_parts(m,t,r,panel)]
                vals.append((float(panel['cost'])+p.rho(branches),panel['id']))
        else:
            labs=tuple(p.asset_index[x] for x in rec['pending_lab'])
            st=d['stages'][t];maxm=min(int(st['crew_capacity']),p.A-int(st['min_operating']))
            for k in range(maxm+1):
                for comb in combinations(range(p.A),k):
                    M=set(comb);nr=list(r)
                    for a in M:nr[a]=t
                    nr=tuple(nr);weighted=[]
                    for s in p.bits(m):
                        c=sum(int(st['maintenance_cost'][a]) for a in M);sev=0
                        for a in range(p.A):
                            if a in M:continue
                            dam=p.damage(s,t,a,r[a]);c+=int(d['risk_cost'][a][dam]);sev+=dam>=int(d['severe_threshold'])
                        c+=int(st['system_penalty'][sev])
                        if t==p.T-1:
                            for a in range(p.A):
                                q=0 if a in M else p.damage(s,t,a,r[a]);c+=int(d['terminal_scale'][a])*q*q
                            fut=0.0
                        else:
                            g=p.next_info_group(m,t,r,labs,t+1,nr,s);fut=p.solve_inspect(t+1,g,nr,b)
                        weighted.append((p.weights[s],float(c)+fut))
                    vals.append((p.rho(weighted),tuple(p.assets[a] for a in comb)))
        vals=sorted(vals,key=lambda x:(x[0],x[1]))
        if len(vals)>1:gaps.append(vals[1][0]-vals[0][0])
    return {'instance_id':d['instance_id'],'root_value':root,'policy_nodes':len(pol),'min_reachable_action_gap':min(gaps) if gaps else None,'max_policy_depth':max(r['stage'] for r in pol)+1}

print(json.dumps([measure(p) for p in sys.argv[1:]],indent=2,sort_keys=True))
