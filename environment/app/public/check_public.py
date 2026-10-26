#!/usr/bin/env python3
import json, math, pathlib, subprocess, tempfile
ROOT=pathlib.Path('/app')
case=ROOT/'public/case.json'
expected=json.loads((ROOT/'public/checkpoints.json').read_text())
with tempfile.TemporaryDirectory() as td:
    out=pathlib.Path(td)/'out.json'
    cp=subprocess.run([str(ROOT/'planner/bin/planner'),str(case),str(out)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=30)
    if cp.returncode != 0:
        raise SystemExit(cp.stderr or f'planner exited {cp.returncode}')
    got=json.loads(out.read_text())
assert got.get('format_version') == 1
assert got.get('instance_id') == expected['instance_id']
assert math.isfinite(float(got['optimal_value']))
assert math.isclose(float(got['optimal_value']),float(expected['optimal_value']),rel_tol=1e-10,abs_tol=1e-8)
assert got.get('policy_nodes') == expected['policy_nodes']
assert got.get('policy_sha256') == expected['policy_sha256']
assert got.get('policy') == expected['policy']
print('public check passed')
