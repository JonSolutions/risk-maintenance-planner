# Risk-averse maintenance model

This task is a finite-horizon condition-based maintenance and inspection problem with **decision-dependent information**. A finite set of weighted degradation scenarios represents correlated equipment shocks and a shared quick-sensor calibration state. Public bulletins, optional inspections, and maintenance decisions arrive in a fixed chronology. The objective uses a time-consistent nested mean-CVaR risk functional rather than a single expected-value or terminal-CVaR objective.

The JSON input has `format_version = 1`. Array order is part of the contract. All scenario weights and all monetary costs are nonnegative integers. Valid inputs always contain at least one affordable inspection panel at every reachable inspection decision.

## Assets, scenarios, and damage

`assets[a]` gives the asset id for asset index `a = 0..A-1`.

Each entry of `scenarios` contains:

- `id`: an opaque scenario id;
- `weight`: a positive integer scenario mass;
- `bulletin_bias[t]`: a scenario-specific integer offset used by the public telemetry bulletin at stage `t`;
- `quick_bias`: one integer calibration offset shared by every quick inspection in that scenario and constant across the horizon;
- `shock[t][a]`: the nonnegative damage increment that has accrued on asset `a` by stage `t`.

The scenario itself is never observed. Only the bulletins and inspection outcomes described below are observed.

For a policy-history state, let `r[a]` be the last stage at which asset `a` was maintained, or `-1` if it has never been maintained. Immediately before the inspection at stage `t`, scenario `s` has damage

`D(s,t,a,r) = min(damage_cap, base + sum(shock[s][u][a], u=r[a]+1..t))`,

where `base = initial_damage[a]` when `r[a] = -1`, and `base = 0` otherwise.

Maintenance at stage `t` occurs after inspection and before that stage's operating cost is incurred. A maintained asset contributes its maintenance cost, contributes no damage-risk cost or severe-asset count for that stage, and its last-service value becomes `t` for all later stages.

The top level also supplies `bulletin_coeff[a]` and the increasing array `bulletin_thresholds`. Given scenario `s`, stage `t`, and the current last-service vector `r`, form

`score(s,t,r) = scenarios[s].bulletin_bias[t] + sum_a bulletin_coeff[a] * D(s,t,a,r)`.

The public bulletin is the decimal string representation of the number of thresholds strictly below this score. Thus a score at or below the first threshold emits `"0"`; crossing one threshold emits `"1"`, and so on. Because `D` depends on prior maintenance, the public information process is itself decision-dependent: two histories with different service vectors can induce different bulletin partitions from the same latent scenario set.

## Information chronology

The planner starts before the stage-0 public bulletin, with every scenario possible.

At each stage `t`:

1. The policy-state-dependent public bulletin for stage `t` is observed. If `t > 0`, any laboratory result sampled at stage `t-1` arrives at the same information epoch. Scenarios inconsistent with this joint information are removed before a new inspection is chosen. At stage 0 there is no pending laboratory result.
2. The planner chooses one inspection panel from `stages[t].panels` whose `units` do not exceed the remaining **total-horizon** `inspection_budget`. The panel's monetary `cost` is incurred immediately and its `units` are permanently removed from the remaining budget.
3. The **quick** part of the selected panel returns immediately. Scenarios inconsistent with that quick observation are removed. Any **lab** modes merely take samples now; their values remain unavailable through the maintenance decision.
4. The planner chooses the assets to maintain, subject to `crew_capacity` and `min_operating`.
5. Stage operating costs are incurred. If `t < horizon-1`, the lab results sampled before this maintenance decision arrive at the beginning of stage `t+1` and are observed jointly with the stage-`t+1` public bulletin computed from the **post-maintenance service vector**.

A decision may depend only on information already observed at that point. In particular, two scenarios still present in the same information set must receive the same inspection decision or the same maintenance decision, respectively. The policy must not use latent scenario ids, future public bulletins, future shocks, or unobserved inspection values.

## Inspection observations

A panel has an id, a `modes` array with one entry per asset, a budget-unit cost `units`, and a monetary `cost`.

For an asset with mode:

- `none`: the panel emits nothing for this asset;
- `lab`: the panel takes a sample whose exact integer damage `D(s,t,a,r)` is revealed **one stage later**, at the beginning of stage `t+1`. The value is the pre-maintenance damage at the sampling stage even if that asset is maintained before the result arrives;
- `quick`: first form `z = clamp(D(s,t,a,r) + scenarios[s].quick_bias, 0, damage_cap)`. The emitted value is `0` when `z <= 1`, `1` when `2 <= z <= 3`, and `2` when `z >= 4`.

The immediate panel observation is the tuple of emitted **quick** values in asset-array order. Lab samples do not appear in that immediate tuple. Scenarios with the same quick tuple remain indistinguishable through the maintenance decision. At the next stage, scenarios are then partitioned jointly by the delayed lab-result tuple (in asset-array order over the sampled lab assets) and the next public bulletin. The same scenario-level `quick_bias` affects every quick mode, so quick observations of different assets are statistically coupled through the finite scenario set.

Valid inputs guarantee that `units` is consistent with the panel modes: quick uses one unit, lab uses two units, and none uses zero.

## Maintenance feasibility and stage cost

At a maintenance decision in stage `t`, choose a subset `M` of asset ids satisfying

- `|M| <= stages[t].crew_capacity`, and
- `A - |M| >= stages[t].min_operating`.

For scenario `s`, the immediate stage cost is

`sum(stages[t].maintenance_cost[a], a in M)`

plus, for every asset `a` not in `M`,

`risk_cost[a][D(s,t,a,r)]`.

Let `q` be the number of unmaintained assets whose damage is at least `severe_threshold`. Add

`stages[t].system_penalty[q]`.

At the final stage only, also add the terminal cost

`sum(terminal_scale[a] * damage_after[a]^2, a=0..A-1)`,

where `damage_after[a] = 0` for a maintained asset and otherwise equals its current pre-maintenance damage.

The system penalty couples the assets: the objective is not a sum of independent single-asset planning problems.

## Conditional weights

For any current information set `B`, normalize the input scenario weights only over scenarios in `B`:

`p_s(B) = weight[s] / sum(weight[q], q in B)`.

No probability mass is renormalized across scenarios that have already been ruled out by observations.

## Nested risk operator

The top-level `risk` object defines

`alpha = alpha_num / alpha_den`,

`lambda = lambda_num / lambda_den`,

with `0 < alpha < 1` and `0 <= lambda <= 1`.

For a finite conditional distribution with values `z_j` and probabilities `p_j`, define upper-tail CVaR for costs by

`CVaR_alpha(z) = min_eta [ eta + (1/(1-alpha)) * sum_j p_j * max(z_j-eta, 0) ]`.

Then

`rho(z) = (1-lambda) * sum_j p_j z_j + lambda * CVaR_alpha(z)`.

The objective is **nested at the information chronology above**:

- At a maintenance decision, for each still-possible scenario, form its immediate stage cost plus the optimal continuation value conditional on the **joint next-stage information** consisting of the delayed lab result from the samples just taken and the next public bulletin, where that bulletin is computed from the service vector after the current maintenance action. Apply `rho` over those scenario values, then choose the feasible maintenance subset with minimum result.
- At an inspection decision, each possible inspection observation leads to its own optimal maintenance value. Apply `rho` over those observation-branch values using each branch's total scenario weight, add the panel's monetary cost, then choose the panel with minimum result.
- Before the first public bulletin, each possible stage-0 bulletin computed from the initial service vector leads to its own optimal inspection value. Apply `rho` over those bulletin branches. This is the reported `optimal_value`.

This recursive definition is the objective. Replacing any one of these conditional risk evaluations by ordinary expectation, using one global CVaR over complete scenario trajectories, or optimizing each latent scenario separately defines a different problem.

## Canonical optimal decisions

If two feasible decisions have exactly equal objective value, use these deterministic rules:

- inspection: choose the lexicographically smallest panel `id`;
- maintenance: convert the chosen asset indices to asset ids in input asset order and choose the lexicographically smallest tuple of ids.

The supplied instances keep distinct reachable decision values separated well above floating-point roundoff. The tie rules remain part of the contract for completeness.

## Policy-state representation

The output policy contains exactly the decision states reachable from some observation sequence when the canonical optimal policy is followed.

A policy record has:

- `phase`: `inspect` or `maintain`;
- `stage`: the zero-based stage;
- `belief`: the current information set as a lowercase hexadecimal bit mask with no `0x` prefix and no leading zeroes. Bit `i` corresponds to `scenarios[i]`;
- `last_service`: the array `r` in asset order;
- `budget`: remaining total-horizon inspection units **before** the decision represented by this record;
- `pending_lab`: for `inspect`, always `[]`; for `maintain`, the asset ids whose lab samples were taken by the just-selected panel and are still pending, in asset order;
- `action`:
  - for `inspect`, the chosen panel id string;
  - for `maintain`, the chosen asset-id list in asset order.

For an inspection record, `budget` is the amount before paying that panel's units. For every maintenance record reached from it, `budget` is the amount after paying those units.

Do not emit unreachable states. Do not omit a reachable uncertainty branch merely because several branches later merge to the same state; the state itself is emitted once.

Sort the complete policy list by the tuple

`(stage, phase_rank, belief, tuple(last_service), budget, tuple(pending_lab), compact_json(action))`,

where `phase_rank = 0` for `inspect`, `1` for `maintain`, `belief` is compared as its hexadecimal string, and `compact_json` uses JSON separators `(',', ':')`.

## Output

Write one JSON object with:

- `format_version`: integer `1`;
- `instance_id`: copied exactly from the input;
- `optimal_value`: the ex-ante nested-risk optimum described above;
- `policy_nodes`: the number of records in `policy`;
- `policy_sha256`: SHA-256 hex digest of `json.dumps(policy, sort_keys=True, separators=(',', ':')).encode()`;
- `policy`: the canonical reachable optimal-policy records above.

Numbers must be finite. Hidden instances are generated so that a correct double-precision implementation is stable. The verifier requires the policy exactly and checks `optimal_value` to tight numerical tolerance.
