# Design sketch: a stream-based benchmark generator (status: steps 1-4 built, 2026-11-07)

**Goal:** build a semi-synthetic PresPM benchmark from *any* dense sensor dataset with a case structure, even one without an event log. The real sensor streams are kept. Everything else is specified, written down, and can be swapped: the events, the actions and their effect, the outcome, and the historical policy. Cotton candy becomes one instance among several.

This extends the current core; it doesn't replace it. The single-decision core (`generator.py`) and the two-decision core (`twostage.py`) stay as they are. The new layer *composes* an adapter from five parts, and that adapter runs on the existing core.

```
 real data ──► 1 StreamSource ──► StreamCase (real channels = the "no action" world)
                                        │
                    ┌───────────────────┼───────────────────────────┐
                    ▼                   ▼                           ▼
            2 EventRules         3 ResponseModel               5 BehaviourPolicy
         (stream ─► events)   (action ─► Δ on the stream)   (who acted, at which point)
                    │                   │                           │
                    └──► DecisionGrid ◄─┘                           │
                     (where decisions are allowed:                  │
                      every reading / every k s / at events)        │
                                        ▼                           │
                                 4 Outcome(stream', actions) ◄──────┘
                                        ▼
                          existing core: answer key, propensities, observed/ + truth/
```

## The key modelling choice: the real stream is the untreated world
If the dataset has no recorded interventions, **the real stream is the potential outcome under "no action"**. Every action, the historical one included, adds a modelled response:

    stream'(t) = stream(t) + Δ(action, state at t_a, t − t_a)      with Δ = 0 for t < t_a

Consequences:
- The observed log contains the real stream up to the historical action, and real + Δ after it. Nothing is ever invented *before* an action.
- There's no "replay bias": we never pretend the real run took an action it didn't take.
- The real noise, drift and outside influences are kept in every counterfactual. Only the *difference* an action makes is synthetic, and it is stated explicitly.
- Special case **stop / truncate**: Δ isn't needed, the stream simply ends at t_a. That's the most data-faithful decision type, and `cotton_candy_stop` already uses it.
- Special case **replace**: a fitted dynamics model plus the real residuals, as in `adapters/cotton_candy/heating.py`. Allowed, but it's the least data-faithful option, so the report must say when it's used.

If a dataset *does* contain real interventions, the stream after them isn't "untreated". Either keep only the windows before the intervention, or fall back to the replace mode.

## The five components

### 1. `StreamSource`: reads the data
```python
class StreamSource:
    def load(self, path) -> list[StreamCase]: ...

@dataclass
class StreamCase:
    case_id: str; group: str; t0: pd.Timestamp
    times: np.ndarray                  # common time grid (resampled if needed), seconds since t0
    channels: dict[str, np.ndarray]    # real sensor channels on `times`
    attributes: dict                   # observable case attributes
    recorded_events: pd.DataFrame      # real events if the data has any (activity, t); may be empty
    window: tuple[float, float]        # where actions are possible (t_open, t_close)
```
This is the only dataset-specific *code*. The other four parts are mostly configuration plus small functions.

### 2. `EventRules`: derive the event log from the stream
```python
class EventRule:
    def detect(self, times, channels, upto) -> pd.DataFrame:   # columns: activity, t (+ attributes)
        """Must be causal: an event at t may only use data up to t + confirm_delay."""
```
Building blocks, with all parameters fixed in the adapter *before* any experiment:
- `Threshold(channel, level, direction, hysteresis, min_dwell)`: e.g. "head hot", "pressure reached"
- `PhaseMachine(states, transitions)`: a state machine over thresholds or slopes (heating → plateau → cooling); this gives coarse, phase-like events
- `ChangePoint(channel, method, penalty)`: data-driven phase boundaries (a strong, non-strawman abstraction)
- `Periodic(every)`: e.g. a lab sample or operator check every N minutes; the "inspection round" type of event
- `Recorded()`: pass through the real events when there are any

Rules are re-run **on the counterfactual stream** inside the simulation. Since Δ = 0 before t_a, the events before the action are always identical; only later events move.

### 3. `ResponseModel`: what an action does to the future stream
```python
class ResponseModel:
    def delta(self, case, action, t_a, state, times) -> dict[str, np.ndarray]:
        """Change of each affected channel at `times`; 0 for times < t_a."""
```
Families (the experiments should vary these, see below):
- `FirstOrder(gain(state), tau)`: a step towards a new level with time constant tau (heating, cooling, setpoint changes)
- `Impulse(gain(state), decay)`: a temporary bump that fades (a correction, a dose)
- `Saturating(...)`: an effect that shrinks as the stream nears a limit
- `Truncate`: the stream ends at t_a (stop / finish / service)

**`gain(state)` must depend on the state**: on the channel values at t_a, or a feature of the recent history. Otherwise every moment is equally good and decision timing doesn't matter. This state-dependence is what the granularity research question tests.

### 4. `Outcome`: the KPI of a (counterfactual) stream and its actions
```python
class StreamOutcome:
    def value(self, case, stream_cf, actions, hidden) -> tuple[float, float]:   # (measure, kpi)
```
It works on the *whole* counterfactual trajectory, not just the signal at the decision point. Building blocks: a terminal quality from the state at the end (bell or penalty curves, as today), integrated costs (time spent above or below a band, energy, stress), action costs, and the hidden factor u for confounding. Wherever possible, ground the terms in real recorded quantities, as the cotton candy energy term uses the real power trace.

### 5. `BehaviourPolicy`: the historical decision-maker
Same as now (`presbench/policies.py`): threshold, timer and pooled policies, a share δ of random decisions, exact propensities. The one new rule is that **the historical policy sees only the decision grid of its era**. For example, a historical operator who acts only at phase events is a realistic and interesting case: it makes the logged data coarse even though the sensors are dense.

### The new knob: `DecisionGrid`
Where a method may decide. **This is the research question's independent variable.** It sits next to the five parts:
- `readings`: every sensor reading (what the core does today)
- `every(k)`: every k seconds (to sweep granularity)
- `events(rule_names)`: only at the derived events (the "classic PresPM" baseline)

The answer key is computed on the finest grid. Coarser grids are subsets of it, so every grid is scored against the same ground truth. A fair comparison needs one more rule: **at an event, the method sees the full sensor history up to that moment.** Only *when* it may act is restricted, not *what it knows*.

## How it maps onto the existing code
| Situation | Runs on | Extra core work |
|---|---|---|
| One action per case, `Truncate` or Δ only used inside the outcome | `generator.py` (an Outcome that builds stream' per decision point) | `DecisionGrid` filter on `RealCase.decision_points()` |
| Two linked actions | `twostage.py`; `signal_after(case, t1)` = real + Δ | none: `signal_after` already is a response model |
| Several actions per case (sequential policies) | **online mode** (`online.py`) as a simulator: step the stream, apply Δ, re-run the event rules | extend `OnlineEnv` to more than one action; the full answer key no longer fits (it grows exponentially), so policies are evaluated by rollouts on test cases |

Proposed module: `presbench/stream/` with `source.py`, `events.py`, `response.py`, `outcome.py`, `grid.py`, and `compose.py` (`ComposedAdapter(source, rules, response, outcome, policy, grid)`, which implements the existing `Adapter` / `TwoStageAdapter` contract).

## Cotton candy in this design
| Part | `cotton_candy_stop` (today) | `cotton_candy_joint` (today) |
|---|---|---|
| Source | runs, head IR temperature, power, environment | same |
| Events | real recorded events (stick placed, start/stop spinning) | same; could add derived `Threshold(head, 60 °C)`, `PhaseMachine(waiting → spinning)` |
| Response | `Truncate` (stop) | stage 1 `replace` = `heating.py` waiting line; stage 2 `replace` = batch Newton curve + real residuals |
| Outcome | spin-up × cold penalty (fitted) − energy (real power) − stress | bell(start) × spin-up − cold penalty − energy − stress |
| Policy | pooled timers from comparable runs | pooled controller/timer, then timer |
| Grid | `readings` only | `readings` only. **Event-aligned grids don't exist yet**, so the research question's comparison can't be run today |

Porting `cotton_candy_stop` first is a good acceptance test: the composed version should reproduce `validation_report_cotton_candy_stop.md` exactly. After that, the first new result comes from adding `DecisionGrid` and comparing `readings` with `every(k)` and with `events`.

## Credibility checklist (tests and the validation report)
1. **Consistency:** Δ = 0 before t_a, and events before t_a are identical across counterfactuals (unit tests).
2. **Causal rules:** no event uses future data beyond its declared confirmation delay (test: truncate the stream and re-detect).
3. **Factual check:** with "no action", the generator returns the real stream unchanged.
4. **Pre-registered rules:** event rules and response families are fixed in the adapter before any method is run; the report prints them.
5. **No strawman:** at least one strong abstraction (`ChangePoint` or the domain's own phases) next to simple thresholds.
6. **Robustness:** the main granularity result is repeated across ≥ 3 response families and gain shapes, and across ≥ 2 event abstractions. The claim is the *pattern*, not one optimum.
7. **Grounding:** each response and outcome term is labelled *fitted* (with data and fit quality), *physics or literature* (with source), or *chosen*.
8. **Realism:** generated streams and event frequencies are compared with the real ones (as `realism()` does today).

## Suggested order of work
1. ✅ **Done (2026-11-07):** decision grids on the existing core, as the knobs `grid` and `policy_grid` (`presbench/grid.py`; specs `readings`, `every:K`, `levels:a,b`, `events`, `A+B`), plus `granularity.py` and `tests/test_grid.py`. First result: `granularity_report_cotton_candy_stop.md`.
2. ✅ **Done (2026-11-07):** `presbench/stream/` (`case.py`, `events.py`, `response.py`, `outcome.py`, `compose.py`).
   - **Event rules:** `Threshold`, `PhaseMachine`, `ChangePoint` (online CUSUM), `Periodic`, `Recorded`.
   - **Responses:** `Truncate`, `FirstOrder`, `Impulse`, `Saturating`, `Combined`, with state-dependent gains.
   - **Glue:** `StreamOutcome` plus a bridge to the core's `Outcome`, and `ComposedAdapter`.
   - **Acceptance test passed:** `adapters/cotton_candy_stop_composed` gives the *exactly* identical six tables as `cotton_candy_stop`, in the realistic and the hidden-confounding scenario.
   - **Example of a response that changes the stream:** `tests/toy_stream.py` (a booster, `FirstOrder` with a gain that depends on the state).
   - **Tests:** `tests/test_stream.py` covers checklist points 1 to 3 (Δ = 0 before the action, the factual stream unchanged, causal rules, the same events before the action in every counterfactual).
   - **Implementation notes:**
     - Log rules (events before the window) and window rules (used by `grid=events`) are separate.
     - Point queries and integrals on a truncated stream interpolate across the end time, but never look past it.
     - Counterfactuals are built once per real case.
     - The outcome is evaluated point by point, which makes the hidden-confounding scenario about 4× slower than the hand-written adapter. A vectorised hook can come later if needed.
3. ✅ **Done (2026-11-07):** second dataset `adapters/sbr_aeration`, the Eawag SBR wastewater data (Zenodo 3248962, CC0, 109 usable cycles, readings every 10 s). Decision: **when to end aeration**.
   - Truncate response, so no model of the stream is needed.
   - Outcome: effluent ammonium = the *real* lab value + rate × the time cut before the *real* hindsight pH "ammonium valley". The marker separates the real outcomes clearly: median 0.2 against 4.7 mg/L, p = 1e-9. The rate itself is not identifiable from these data, so it is *chosen* (0.2 mg/L/min) and swept.
   - Policies: the real fixed timer, other timer settings, and a pH valley controller.
   - Events inside the window: 10-minute operator checks, pH change points, DO above 2 mg/L.
   - Reports: `validation_report_sbr_aeration.md`, `granularity_report_sbr_aeration.md`.
   - Result: unlike cotton candy, **coarse grids cost almost nothing here** (a 10-minute check loses 0.004). Nitrification takes about an hour, against readings every 10 s. Meanwhile, the best simple rules miss 0.38 against the best possible, because the valley is a *rise from a running minimum* that no single-reading rule sees. So the value of granularity depends on the process time scale, and the learning problem depends on the features used.
4. ✅ **Done (2026-11-07):** several actions per case, in `presbench/stream/multi.py`.
   - `Action`: a name, a response, whether it ends the case, how often it can be used, and a cost.
   - `MultiActionEnv`: a simulator on the decision grid. Responses of several actions add up. After each action the event rules are re-run on the changed stream; because they are causal, they only need to run once per action.
   - `rollout` / `evaluate`: the true value of any policy, from rollouts.
   - `generate_log` (`generate.py --multi`): an observed log of a step-wise behaviour policy, with each step's full action distribution logged. The default behaviour is `RandomTiming`; an adapter can define its own `behaviour()`.
   - `offpolicy_value`: trajectory-wise importance sampling, self-normalised by default.
   - Example: `tests/toy_multi.py` (a booster that changes the stream, plus a finish action).
   - Tests: `tests/test_multi.py`. They cover that responses add up; that observations never depend on future actions; that events are recomputed after an action; that a single-action adapter reproduces the core's answer key exactly (on SBR); that logged propensities are calibrated; and that importance sampling moves towards the truth.
   - Lesson: with fine grids and many steps, overlap for deterministic target policies is tiny (15 of 4,200 trajectories). Coarser grids help, which ties the off-policy side of learning to the granularity research question.

