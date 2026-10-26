# Model basis

The task is a synthetic exact benchmark for a standard operations-research workflow: condition-based maintenance under imperfect information. The physical state is an asset-specific accumulated damage measure. Maintenance resets that damage, while inspection changes what the planner knows before committing scarce maintenance capacity.

The benchmark combines four established modeling ideas that occur together in maintenance and inspection planning:

- finite-scenario multistage stochastic optimization with nonanticipative decisions;
- decision-dependent information, because the chosen panel determines immediate quick observations and delayed laboratory samples, while maintenance changes the next damage-dependent public bulletin;
- condition-based maintenance with asset-specific reset histories and shared crew/availability constraints;
- time-consistent nested CVaR/mean-CVaR risk aggregation for risk-averse planning.

The one-stage laboratory turnaround models destructive or off-line assays whose pre-maintenance sample is only available for later planning. The shared quick-sensor calibration state is a compact way to represent correlated measurement error. The severe-asset system penalty represents common-mode operational exposure when several degraded assets remain online. Neither mechanism is hidden from the solver; both are stated in MODEL.md and generated deterministically.

All benchmark data are synthetic. `authoring/generate_instances.py` is the disclosed seeded generator. It is independent of both submitted-agent code and the hidden expected output files. The hidden expected policies were cross-checked by two separately structured exact dynamic programs before packaging; `authoring/evidence/crosscheck.json` records those agreements.
