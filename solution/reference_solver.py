#!/usr/bin/env python3
import json, sys, hashlib
from functools import lru_cache
from itertools import combinations

EPS = 1e-12

class Planner:
    def __init__(self, data):
        self.d = data
        self.assets = list(data['assets'])
        self.A = len(self.assets)
        self.asset_index = {a:i for i,a in enumerate(self.assets)}
        self.T = int(data['horizon'])
        self.scenarios = data['scenarios']
        self.N = len(self.scenarios)
        self.weights = [int(s['weight']) for s in self.scenarios]
        self.all_mask = (1 << self.N) - 1
        self.damage_cap = int(data['damage_cap'])
        r = data['risk']
        self.alpha = int(r['alpha_num']) / int(r['alpha_den'])
        self.lam = int(r['lambda_num']) / int(r['lambda_den'])
        self._weight_cache = {}
        self._damage_cache = {}
        self.inspect_choice = {}
        self.maint_choice = {}

    @staticmethod
    def bits(mask):
        while mask:
            bit = mask & -mask
            yield bit.bit_length() - 1
            mask -= bit

    def weight(self, mask):
        v = self._weight_cache.get(mask)
        if v is None:
            v = sum(self.weights[s] for s in self.bits(mask))
            self._weight_cache[mask] = v
        return v

    def damage(self, s, t, a, last_service):
        k = (s,t,a,last_service)
        if k in self._damage_cache:
            return self._damage_cache[k]
        v = int(self.d['initial_damage'][a]) if last_service < 0 else 0
        shocks = self.scenarios[s]['shock']
        for u in range(last_service + 1, t + 1):
            v += int(shocks[u][a])
        v = min(self.damage_cap, v)
        self._damage_cache[k] = v
        return v

    def rho(self, weighted_values):
        W = sum(w for w,_ in weighted_values)
        if W <= 0:
            raise ValueError('empty risk support')
        mean = sum((w/W) * v for w,v in weighted_values)
        tail_mass = W * (1.0 - self.alpha)
        if tail_mass <= 0:
            cvar = max(v for _,v in weighted_values)
        else:
            left = tail_mass
            acc = 0.0
            for w,v in sorted(weighted_values, key=lambda z:(z[1],z[0]), reverse=True):
                take = min(float(w), left)
                acc += take * v
                left -= take
                if left <= 1e-15:
                    break
            cvar = acc / tail_mass
        return (1.0 - self.lam) * mean + self.lam * cvar

    def public_signal(self, s, t, resets):
        score = int(self.scenarios[s]['bulletin_bias'][t])
        for a,c in enumerate(self.d['bulletin_coeff']):
            score += int(c) * self.damage(s,t,a,resets[a])
        bucket = 0
        for th in self.d['bulletin_thresholds']:
            if score > int(th):
                bucket += 1
        return str(bucket)

    def public_group(self, mask, t, resets, s):
        sig = self.public_signal(s,t,resets)
        out = 0
        for q in self.bits(mask):
            if self.public_signal(q,t,resets) == sig:
                out |= 1 << q
        return out

    def public_parts(self, mask, t, resets):
        groups = {}
        for s in self.bits(mask):
            sig = self.public_signal(s,t,resets)
            groups[sig] = groups.get(sig, 0) | (1 << s)
        return [(k, groups[k]) for k in sorted(groups)]

    def panel_by_id(self, t, panel_id):
        for p in self.d['stages'][t]['panels']:
            if p['id'] == panel_id:
                return p
        raise KeyError(panel_id)

    def lab_assets(self, panel):
        return tuple(a for a,m in enumerate(panel['modes']) if m == 'lab')

    def quick_observation(self, s, t, resets, panel):
        out = []
        bias = int(self.scenarios[s]['quick_bias'])
        for a,mode in enumerate(panel['modes']):
            if mode != 'quick':
                continue
            dam = self.damage(s,t,a,resets[a])
            z = max(0, min(self.damage_cap, dam + bias))
            out.append(0 if z <= 1 else (1 if z <= 3 else 2))
        return tuple(out)

    def quick_parts(self, mask, t, resets, panel):
        groups = {}
        for s in self.bits(mask):
            obs = self.quick_observation(s,t,resets,panel)
            groups[obs] = groups.get(obs,0) | (1 << s)
        return [(k, groups[k]) for k in sorted(groups)]

    def delayed_lab_observation(self, s, sample_t, sample_resets, lab_assets):
        return tuple(self.damage(s,sample_t,a,sample_resets[a]) for a in lab_assets)

    def next_info_group(self, mask, sample_t, sample_resets, lab_assets, next_t, next_resets, s):
        lab = self.delayed_lab_observation(s,sample_t,sample_resets,lab_assets)
        pub = self.public_signal(s,next_t,next_resets)
        out = 0
        for q in self.bits(mask):
            if self.delayed_lab_observation(q,sample_t,sample_resets,lab_assets) == lab and self.public_signal(q,next_t,next_resets) == pub:
                out |= 1 << q
        return out

    def next_info_parts(self, mask, sample_t, sample_resets, lab_assets, next_t, next_resets):
        groups = {}
        for s in self.bits(mask):
            k = (self.delayed_lab_observation(s,sample_t,sample_resets,lab_assets), self.public_signal(s,next_t,next_resets))
            groups[k] = groups.get(k,0) | (1 << s)
        return [(k, groups[k]) for k in sorted(groups)]

    def maintenance_actions(self, t):
        st = self.d['stages'][t]
        max_offline = self.A - int(st['min_operating'])
        kmax = min(int(st['crew_capacity']), max_offline)
        for k in range(kmax + 1):
            for c in combinations(range(self.A), k):
                yield c

    @lru_cache(maxsize=None)
    def solve_inspect(self, t, mask, resets, budget):
        best = None
        best_id = None
        panels = sorted(self.d['stages'][t]['panels'], key=lambda p:p['id'])
        for panel in panels:
            units = int(panel['units'])
            if units > budget:
                continue
            labs = self.lab_assets(panel)
            children = []
            for _,g in self.quick_parts(mask,t,resets,panel):
                children.append((self.weight(g), self.solve_maintain(t,g,resets,budget-units,labs)))
            value = float(panel['cost']) + self.rho(children)
            pid = panel['id']
            if best is None or value < best - EPS or (abs(value-best) <= EPS and pid < best_id):
                best,best_id = value,pid
        if best is None:
            raise ValueError('no affordable inspection panel')
        self.inspect_choice[(t,mask,resets,budget)] = best_id
        return best

    @lru_cache(maxsize=None)
    def solve_maintain(self, t, mask, resets, budget, lab_assets):
        st = self.d['stages'][t]
        best = None
        best_action = None
        for action in self.maintenance_actions(t):
            M = set(action)
            nr = list(resets)
            for a in M:
                nr[a] = t
            nr = tuple(nr)
            weighted = []
            for s in self.bits(mask):
                c = sum(int(st['maintenance_cost'][a]) for a in M)
                severe = 0
                for a in range(self.A):
                    if a in M:
                        continue
                    dam = self.damage(s,t,a,resets[a])
                    c += int(self.d['risk_cost'][a][dam])
                    if dam >= int(self.d['severe_threshold']):
                        severe += 1
                c += int(st['system_penalty'][severe])
                if t == self.T - 1:
                    for a in range(self.A):
                        dam_after = 0 if a in M else self.damage(s,t,a,resets[a])
                        c += int(self.d['terminal_scale'][a]) * dam_after * dam_after
                    future = 0.0
                else:
                    g = self.next_info_group(mask,t,resets,lab_assets,t+1,nr,s)
                    future = self.solve_inspect(t+1,g,nr,budget)
                weighted.append((self.weights[s], float(c) + future))
            value = self.rho(weighted)
            ids = tuple(self.assets[a] for a in action)
            if best is None or value < best - EPS or (abs(value-best) <= EPS and ids < best_action):
                best,best_action = value,ids
        self.maint_choice[(t,mask,resets,budget,lab_assets)] = best_action
        return best

    def solve_root(self):
        resets=tuple([-1]*self.A)
        budget=int(self.d['inspection_budget'])
        vals=[]
        for _,g in self.public_parts(self.all_mask,0,resets):
            vals.append((self.weight(g),self.solve_inspect(0,g,resets,budget)))
        return self.rho(vals)

    @staticmethod
    def mask_hex(mask):
        return format(mask,'x')

    def collect_policy(self):
        seen_i=set(); seen_m=set(); records=[]
        def visit_i(t,mask,resets,budget):
            k=(t,mask,resets,budget)
            if k in seen_i:return
            seen_i.add(k)
            pid=self.inspect_choice[k]
            panel=self.panel_by_id(t,pid)
            labs=self.lab_assets(panel)
            records.append({
                'phase':'inspect','stage':t,'belief':self.mask_hex(mask),
                'last_service':list(resets),'budget':budget,'pending_lab':[], 'action':pid
            })
            b2=budget-int(panel['units'])
            for _,g in self.quick_parts(mask,t,resets,panel):
                visit_m(t,g,resets,b2,labs)
        def visit_m(t,mask,resets,budget,labs):
            k=(t,mask,resets,budget,labs)
            if k in seen_m:return
            seen_m.add(k)
            ids=self.maint_choice[k]
            records.append({
                'phase':'maintain','stage':t,'belief':self.mask_hex(mask),
                'last_service':list(resets),'budget':budget,
                'pending_lab':[self.assets[a] for a in labs], 'action':list(ids)
            })
            if t==self.T-1:return
            nr=list(resets)
            for aid in ids:nr[self.asset_index[aid]]=t
            nr=tuple(nr)
            for _,g in self.next_info_parts(mask,t,resets,labs,t+1,nr):
                visit_i(t+1,g,nr,budget)
        resets=tuple([-1]*self.A);budget=int(self.d['inspection_budget'])
        for _,g in self.public_parts(self.all_mask,0,resets): visit_i(0,g,resets,budget)
        records.sort(key=lambda r:(r['stage'],0 if r['phase']=='inspect' else 1,r['belief'],tuple(r['last_service']),r['budget'],tuple(r['pending_lab']),json.dumps(r['action'],separators=(',',':'))))
        return records


def solve(data):
    if int(data.get('format_version',0)) != 1:
        raise ValueError('format_version must be 1')
    p=Planner(data)
    value=p.solve_root()
    policy=p.collect_policy()
    canonical=json.dumps(policy,sort_keys=True,separators=(',',':')).encode()
    return {
        'format_version':1,
        'instance_id':data['instance_id'],
        'optimal_value':value,
        'policy_nodes':len(policy),
        'policy_sha256':hashlib.sha256(canonical).hexdigest(),
        'policy':policy,
    }

def main():
    if len(sys.argv)!=3:
        print('usage: planner INPUT_JSON OUTPUT_JSON',file=sys.stderr);return 2
    with open(sys.argv[1]) as f:data=json.load(f)
    out=solve(data)
    with open(sys.argv[2],'w') as f:json.dump(out,f,sort_keys=True,separators=(',',':'))
    return 0

if __name__=='__main__':
    raise SystemExit(main())
