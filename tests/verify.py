#!/usr/bin/env python3
import json, math, os, pathlib, shutil, stat, subprocess, tempfile, time, traceback

TESTS=pathlib.Path('/tests/private')
BIN=pathlib.Path('/app/planner/bin/planner')
REPORT=pathlib.Path('/logs/verifier/ctrf.json')
CASES=['h37','h29','h53']


def canonical_policy_hash(policy):
    import hashlib
    b=json.dumps(policy,sort_keys=True,separators=(',',':')).encode()
    return hashlib.sha256(b).hexdigest()


def run_one(name):
    expected=json.loads((TESTS/f'{name}.expected.json').read_text())
    with tempfile.TemporaryDirectory(prefix='planner-verify-') as td:
        td=pathlib.Path(td)
        os.chmod(td,0o777)
        inp=td/'input.json';out=td/'output.json'
        shutil.copyfile(TESTS/f'{name}.json',inp)
        os.chmod(inp,0o444)
        env={'PATH':os.environ.get('PATH','/usr/local/bin:/usr/bin:/bin'),
             'HOME':str(td),'TMPDIR':str(td),'PYTHONDONTWRITEBYTECODE':'1','LC_ALL':'C.UTF-8','LANG':'C.UTF-8'}
        cmd=[
            'prlimit','--cpu=14','--as=2147483648','--nproc=32','--nofile=64','--fsize=16777216','--',
            'setpriv','--reuid=65534','--regid=65534','--clear-groups','--no-new-privs','--',
            str(BIN),str(inp),str(out)
        ]
        t0=time.monotonic()
        cp=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,env=env,timeout=18)
        elapsed=time.monotonic()-t0
        if cp.returncode != 0:
            raise AssertionError(f'candidate exit {cp.returncode}; stderr={cp.stderr[-2000:]}')
        st=os.lstat(out)
        if not stat.S_ISREG(st.st_mode):
            raise AssertionError('OUTPUT_JSON must be a regular file')
        if st.st_size>8_000_000:
            raise AssertionError('OUTPUT_JSON too large')
        got=json.loads(out.read_text())
    if got.get('format_version') != 1: raise AssertionError('format_version mismatch')
    if got.get('instance_id') != expected['instance_id']: raise AssertionError('instance_id mismatch')
    try:v=float(got['optimal_value'])
    except Exception as e:raise AssertionError('optimal_value missing or nonnumeric') from e
    if not math.isfinite(v): raise AssertionError('optimal_value must be finite')
    ev=float(expected['optimal_value'])
    if not math.isclose(v,ev,rel_tol=2e-11,abs_tol=2e-7):
        raise AssertionError(f'optimal_value mismatch: got {v}, expected {ev}')
    pol=got.get('policy')
    if not isinstance(pol,list): raise AssertionError('policy must be a list')
    if got.get('policy_nodes') != len(pol): raise AssertionError('policy_nodes does not match policy length')
    h=canonical_policy_hash(pol)
    if got.get('policy_sha256') != h: raise AssertionError('policy_sha256 does not hash submitted policy')
    if len(pol) != expected['policy_nodes']: raise AssertionError(f'wrong number of reachable policy nodes: {len(pol)}')
    if h != expected['policy_sha256']: raise AssertionError('canonical policy digest mismatch')
    if pol != expected['policy']: raise AssertionError('canonical reachable policy differs from optimum')
    return elapsed


def main():
    if not BIN.exists():
        print('candidate executable missing',flush=True);return 1
    results=[];ok=True
    for name in CASES:
        t0=time.monotonic()
        try:
            runtime=run_one(name)
            results.append({'name':name,'status':'passed','duration_ms':round(runtime*1000)})
            print(f'{name}: PASS ({runtime:.2f}s)',flush=True)
        except Exception as e:
            ok=False;dt=time.monotonic()-t0
            results.append({'name':name,'status':'failed','duration_ms':round(dt*1000),'message':str(e)})
            print(f'{name}: FAIL: {e}',flush=True)
    REPORT.write_text(json.dumps({'results':{'tool':{'name':'risk-maintenance-verifier','version':'1'},'summary':{'tests':len(results),'passed':sum(r['status']=='passed' for r in results),'failed':sum(r['status']=='failed' for r in results),'skipped':0,'pending':0,'other':0,'start':0,'stop':0},'tests':[{'name':r['name'],'status':'passed' if r['status']=='passed' else 'failed','duration':r['duration_ms'],'message':r.get('message','')} for r in results]},'schemaVersion':'0.0.0'},sort_keys=True,separators=(',',':')))
    return 0 if ok else 1

if __name__=='__main__':
    raise SystemExit(main())
