# risk-maintenance-planner

Complete `/app/planner/src/planner.py` so that the command below solves every valid instance described by `/app/MODEL.md`:

`/app/planner/bin/planner INPUT_JSON OUTPUT_JSON`

The program must compute the canonical optimal policy for the finite-horizon risk-averse condition-based maintenance problem. It must respect decision-dependent inspection information, one-stage-delayed laboratory results sampled before maintenance, persistent asset service histories, the shared quick-sensor calibration uncertainty, total-horizon inspection budget, crew/availability constraints, and the nested conditional mean-CVaR objective.

A small instance is available at `/app/public/case.json`. Run `/app/public/check_public.py` for a smoke test. The grading instances use different scenario structures, horizons, public-signal partitions, inspection panels, and maintenance tradeoffs, so matching the public instance is not sufficient.

Only `/app/planner` is preserved as your submitted artifact. The grading container provides Python 3.13 and the standard library. Do not depend on packages installed elsewhere in the agent container unless you copy everything required into `/app/planner`. Keep the command path and its two arguments unchanged. Output must be deterministic. Each hidden candidate invocation is limited to 14 CPU seconds, 2 GiB of address space, 32 processes, 64 file descriptors, and a 16 MiB output file.

You have 14400 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
