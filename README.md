# risk-maintenance-planner

## Difficulty

This task models a risk-averse condition-based maintenance program with endogenous inspections. The data are synthetic and deterministic: `authoring/generate_instances.py` produces correlated latent degradation scenarios, damage-dependent public bulletins and a shared quick-sensor calibration state from fixed seeds. The workflow is representative of operations-research models used to evaluate inspection value, maintenance timing, capacity allocation and risk under incomplete condition information.

The main difficulty is structural rather than scale for its own sake. The information process is controlled twice: the chosen panel determines immediate quick readings and delayed laboratory samples, while maintenance changes the damage-dependent public bulletin observed at the next stage. Laboratory samples are taken before maintenance but revealed one stage later, so nonanticipativity cannot be represented by optimizing fixed scenarios independently, freezing a scenario tree in advance, or treating all inspection values as immediate. Maintenance decisions change later damage through asset-specific reset histories while pending lab values continue to describe the pre-maintenance sample. The shared quick-sensor bias and severe-system penalty prevent an independent-asset decomposition. Finally, risk is nested at the actual information chronology, so ordinary expectation and a one-shot terminal CVaR both solve different optimization problems. The hidden cases preserve comfortable numerical action margins; correctness depends on the optimization model, not on near ties.

## Reference solution

`solution/reference_solver.py` implements an exact memoized multistage optimizer. Its decision state contains the current stage, scenario information set, last-service vector and remaining inspection budget. It alternates inspection and maintenance decision functions, recomputes public bulletin partitions from the post-maintenance service vector, carries pending laboratory sample identities across the intervening maintenance decision, applies the specified conditional mean-CVaR operator at each uncertainty transition, and records canonical optimal choices. It then traverses every reachable uncertainty branch under those choices and emits the required canonical policy and digest.

`solution/solve.sh` only installs that maintained source file into `/app/planner/src/planner.py`; it does not contain a duplicated solver heredoc.

## Verification

The verifier uses three hidden generated instances. Their sealed expected policies were accepted only after `solution/reference_solver.py` and the separately written `authoring/oracle_solver.py` agreed on the entire policy, digest and root objective. The independent oracle uses frozenset information sets and a separately structured recursion rather than the reference solver's bit-mask implementation.

`authoring/evidence/verification_margins.json` records the root values, reachable policy sizes and minimum action gaps for the public and hidden fixtures. The hidden minimum reachable decision gaps are approximately 8, 1 and 8 cost units, while objective checking uses an absolute tolerance of `2e-7` and relative tolerance of `2e-11`.

The verifier also checks the exact reachable policy and recomputes its SHA-256 digest. Candidate runs execute without network access under an unprivileged uid and resource limits, with the private verifier directory inaccessible. Output must be a normal file and is size limited. The oracle/reference artifact is expected to score 1 and the unchanged starter is expected to score 0. `authoring/evidence/run_audit.json` records three repeated oracle passes under the final resource limits and the no-change failure. `authoring/evidence/baseline_results.json` also records materially different outcomes for a no-inspection policy class, expected-value substitution, perfect-information relaxation, the incorrect assumption that lab results are immediate, and the incorrect assumption that public bulletins are independent of maintenance; the delayed-lab error is intentionally distinguished by hidden instance `h29`.
