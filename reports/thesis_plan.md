# Thesis plan (proposal, 2026-11-11)

Status: a proposal to discuss, not yet agreed with you or your supervisors. Sections 2 and 4 contain new results and new ideas; the rest organises what already exists.

## 1. The thesis in one sentence

> In a process monitored by sensors, the events in the log are just one of many possible sets of decision moments. Whether deciding *between* events pays off depends on how three time scales compare (how often the sensor reads, how far apart the events are, and how fast the outcome changes when a decision shifts in time) and on how much logged data there is. This thesis builds a benchmark to measure that, shows what it is worth, and shows which learning methods still work when decisions are allowed at every reading.

Working title: *Deciding between events: decision granularity in prescriptive process monitoring on IoT-enriched event logs.*

Why this sentence: you currently have a benchmark builder, two datasets, two decision types, seven learners and many result tables, but no single claim that everything serves. Every chapter and experiment below either supports this sentence or goes to an appendix.

## 2. What I checked today (new evidence)

Two small scripts, both run from `presbench/` with the project venv:
- `presbench/ceiling_diagnostic.py`
- `presbench/reading_noise_check.py`

### 2.1 The "oracle" in presbench is a hindsight oracle

`generator.py` takes, per case, the best decision point over the whole real path (`argmax(g["kpi"])`). A real policy has to decide with the path so far. So "share of the oracle gap closed" compares learners with something no policy can reach.

To see how much is reachable, I trained a **full-information learner**: on the training cases it sees the true expected KPI of *every* decision point (no confounding, no censoring, no outcome noise), learns a stopping rule with boosted trees, and is graded on the test cases. Whatever gap remains to the hindsight oracle cannot be blamed on offline learning. It is a lower bound on the best reachable value, since it is itself learned from 117 or 76 streams.

Cotton candy, when to stop spinning (3 seeds, 50 test cases each, true expected KPI in grams):

| grid | hindsight oracle | full-information learner | one-step look-ahead, full information | offline LSM-GBM (your earlier report, 5 seeds) |
|---|---|---|---|---|
| every reading (2.3 s) | 8.380 | 8.315 | **5.93** | 8.25 |
| every 11.5 s | 8.321 | 8.294 | 8.27 | 8.23 |
| events only | 8.146 | 8.129 | 8.13 | 8.16 |

Always waiting until the window closes gives 7.85.

Paired per-seed differences of the full-information learner: every reading minus every 11.5 s = +0.04, −0.01, +0.04; every reading minus events = +0.18, +0.23, +0.15.

What this says:
- **On cotton candy the hindsight oracle is nearly reachable** (within 0.02 to 0.07). I expected a larger gap; the data say otherwise.
- **Your offline learner is already close to the full-information one** (8.25 against 8.32). The remaining cost of learning from a log is small at full data.
- **The robust effect is events against a periodic sensor grid** (about 0.19 g, more than a third of the total headroom of about 0.5 g). Between 2.3 s and 11.5 s the difference is about 0.02 g and not distinguishable from noise.
- **A rule that looks one reading ahead collapses at the finest grid** (5.93, far below doing nothing) and works at 11.5 s (8.27). It has full information, so this isn't an offline-learning problem. It is a time-step problem (section 4.3).

Wastewater SBR, when to end aeration (3 seeds, 33 test cases each):

| grid | hindsight oracle | full-information learner | one-step look-ahead, full information | always wait until the window closes |
|---|---|---|---|---|
| every reading (10 s) | −6.34 | −6.89 | −6.82 | −6.72 |
| every 10 min | −6.34 | −6.74 | −6.58 | −6.72 |
| events | −6.34 | −6.82 | −6.61 | −6.72 |

What this says:
- **On SBR, even with full information, nothing beats "wait until the window closes" by more than seed noise** (the sd between seeds is about 0.6). The 0.38 between that and the oracle is mostly hindsight: the outcome penalises stopping before a pH valley that is only identified afterwards, so any real policy pays a detection delay.
- Your offline linear FQI (−6.58 to −6.69) is therefore already at the reachable level, and the tree learner's "failure" (−8.85) is the only real effect there.
- Caveat: the tree settings are untuned and three seeds are few. The direction is clear, the exact numbers are not.

### 2.2 The head temperature fluctuates strongly from reading to reading

Estimated from second differences of the real signal (165 cases):
- reading-to-reading fluctuation: median sd 1.14 °C (90th percentile 1.78 °C)
- median rise per reading: 0.36 °C, so the fluctuation is about 3 times the trend per reading
- the cold penalty (0.45 g/°C below 70 °C) is active at 36% of decision points and uses the raw reading at the stop
- hindsight gain over stopping at the end: 0.51 g on the raw KPI profile, 0.39 g when the stop is picked on a 5-point smoothed profile

What this means:
- A policy that decides at every reading can stop on a reading that happens to be high and collect up to about 0.5 g for it. If that fluctuation is measurement noise of the infrared sensor, the real candy would not weigh more, and part of the value of every-reading decisions is an artefact of the outcome model.
- It also explains the collapse of the one-step rule: at 2.3 s the next reading differs from the current one mostly by fluctuation, at 11.5 s mostly by real heating.
- I don't know whether the fluctuation is noise or real temperature variation. That needs a look at the sensor documentation or a question to the dataset authors.

**Action (first thing to do):** add a knob that makes the outcome use a smoothed head temperature (a causal average over the last N seconds) and rerun the granularity and learnability tables with it. The claim that survives smoothing is the one to put in the thesis.

## 3. Research questions

| | Question | Answer comes from | State |
|---|---|---|---|
| RQ1 | How can a semi-synthetic PresPM benchmark be built from sensor streams, so that decisions are possible at any reading and the true value of every policy is known? | presbench: stream generator, decision grids, two adapters, validation reports | about 90% built |
| RQ2 | What is deciding between events worth, and what determines it? | value of each grid for *reachable* policies; the three time scales (4.2); sweeps of the outcome shape | first tables exist, need the reachable ceiling and sweeps |
| RQ3 | Can that value be learned from a historical log, and what breaks when the grid gets finer? | the gap decomposition (4.1); the failure modes you found; time-step-robust design (4.3, 4.4) | first results exist, need statistical hardening |
| RQ4 (optional) | Can the right granularity be chosen from the log alone? | a selector based on cross-validated value estimates | not started; only if time allows |

RQ2 and RQ3 are the core. RQ1 is the tool. RQ4 is a stretch goal that makes a good final chapter but isn't needed for a complete thesis.

## 4. New angles

Ordered by value for effort. Each entry says whether it is checked or still a hypothesis.

### 4.1 Split the gap to the oracle into named parts (checked in part, section 2.1)

Report, per grid, a ladder of values instead of one "gap closed" number:

| Level | What it knows | Gap to the level above is the cost of |
|---|---|---|
| hindsight oracle | the whole path, including the future | (top) |
| full-information learner | true KPI of every point on training cases | not knowing the future |
| offline learner, randomised log (`delta = 0`) | one logged decision and outcome per case | seeing one outcome per case, and no data after the logged stop |
| offline learner, realistic log (`delta = 0.95`) | same, with a historical policy | poor overlap and confounding |
| historical policy | | (bottom) |

Then the granularity question becomes precise: **at which level does a finer grid start to hurt?** Section 2.1 suggests that on cotton candy almost nothing is lost between the top levels, so the interesting losses are in the lower two. This table, per grid and per dataset, can be the central result of the learning chapter.

Related literature for the top of the ladder: information relaxation bounds (Brown, Smith & Sun 2010, *Operations Research*) and dual bounds for optimal stopping (Rogers 2002; Haugh & Kogan 2004). The hindsight oracle is the simplest such bound. Citing these places the benchmark's oracle correctly; implementing the tighter bounds is not needed.

### 4.2 Three time scales predict when granularity matters (hypothesis, with supporting evidence)

Define, per process:
- **sensor interval** h_s: time between readings
- **event gap** h_e: typical time between events inside the decision window
- **decision time scale** τ: how far the decision can shift in time before a relevant amount of KPI is lost. It can be read off the curve "KPI against decision time" around its best point.

Claims to test:
1. Deciding between events pays off only when h_e is large compared with τ, and the sensor is fast enough (h_s at most about τ).
2. For a smooth KPI curve with curvature κ at its best point, a grid with spacing h costs about κh²/6 when the policy acts at the first grid point after the best moment, so the cost grows with the *square* of the spacing. For noisy, diffusion-like signals the known rate is linear in h for the value and √h for the stopping boundary (Dupuis & Wang 2005, *Annals of Applied Probability*; verified).
3. Events are not just a coarse grid. They are placed by the state of the process (a threshold is crossed), so a few well-placed events can beat many evenly spaced points. Your result that `events + every 23 s` matches every reading with seven times fewer points fits this.

Evidence so far:
- cotton candy: τ is tens of seconds, events are minutes apart, readings every 2.3 s. Events lose 0.19 g; 11.5 s loses about 0.02 g.
- SBR: nitrification takes about an hour, readings every 10 s. A 10-minute grid loses 0.004.
- your dataset screening already used this implicitly: the Vienna tram was weak because 60 s readings against 90 s between stops leaves no room.

Why this is useful for the thesis: it gives one x-axis (h divided by τ) on which results from different datasets and outcome settings can be put in a single figure. It also turns the dataset screening into a positive result: a screening rule for when sensor-level PresPM is worth considering.

How to test: sweep the outcome sharpness (in cotton candy `cold_slope`, `T_cold`, `stress_price`; in SBR the rate) so that τ moves, measure the cost of each grid for the full-information learner, and plot cost against h/τ.

### 4.3 Step-count hyperparameters must be expressed in seconds (checked for one case, section 2.1)

Three of your findings and one of mine are the same problem:
- one-step FQI needed as many iterations as grid points (your Result 2)
- tree rules fire early when there are many looks (your Result 2)
- the lag features are counted in readings
- a one-step look-ahead rule with full information collapses at 2.3 s and works at 11.5 s (section 2.1)

In each case a quantity defined in *steps* silently changes meaning when the grid changes. The reinforcement learning literature knows this for Q-learning (Tallec et al. 2019; Farrahi & Mahmood 2023, both in your bibliography). For a stopping decision the mechanism is different and, as far as I found, not written down: stopping is irreversible, so the value of "stop" against "continue" doesn't shrink with the step. What shrinks is the real change between two readings, while the reading-level fluctuation stays the same. Section 2.2 measured exactly that ratio (3.2 at 2.3 s).

Design rule to state and test in the thesis: look-ahead horizon, feature lags, confirmation windows and smoothing are all set in seconds, and a learner built that way should give the same policy on any grid fine enough to resolve τ.

One honest negative result: I tried two simple fixes on the full-information learner (require the rule to hold for 2 or 3 consecutive points; smooth the score over time). They rescued the one-step rule only partly (5.93 to 7.84) and made the good learner slightly worse (8.32 to 8.19). So the fix belongs in how the model is trained (path-wise targets, as your LSM-GBM does), not in a filter on top.

### 4.4 Decision timing is a continuous treatment: this reconnects to the original topic (hypothesis, untested)

The stop time is a continuous "dose" whose covariates are revealed over time. A decision grid is a discretisation of that dose. Seen this way:
- Your Result 3 (importance weights explode on fine grids, mean 1/p of 551 on SBR) is the standard problem of weighting on an exact match with a continuous treatment. The standard fix is kernel-smoothed weighting (Kallus & Zhou 2018, already in your bibliography): give weight to logged cases whose decision time is *within b seconds* of the policy's, divided by the logging density per second.
- With that, the variance depends on the bandwidth b in seconds, not on the sensor rate. Choosing the granularity for evaluation becomes choosing a bandwidth, with a well-understood bias-variance trade-off.
- One detail specific to your setting: the log stops at the historical decision, so for a case where the policy has not fired yet we don't know when it would. The kernel therefore has to be one-sided (only cases where the policy fired within b seconds *before* the logged stop).

In `learning.py` this is a small change to `snips` (replace `policy.point(lc) == lc.j_obs` by a one-sided kernel weight on the time difference, and `p_obs` by `p_obs` divided by the local grid spacing). Prediction to test: the IPW-tuned learners stop degrading with finer grids.

Why it matters beyond the fix: the assigned topic was dose-response estimation for continuous treatments, and the supervisors moved you to IoT-specific challenges. This shows the two are the same problem seen from two sides, which gives you a link back to the official topic text and its references.

### 4.5 Separate what the sensor adds: information against decision opportunities (new experiment)

IoT enrichment adds two different things to an event log: the method *knows* more (the stream), and it can *act* at more moments. Prior work on IoT-enriched logs looks at the first only. Your benchmark currently gives every method the full stream on every grid, so it isolates the second. A 2×2 experiment shows both and their interaction:

| | sees event attributes only | sees the sensor stream |
|---|---|---|
| **decides at events** | classic PresPM | IoT as information |
| **decides at readings** | (not meaningful) | IoT as decision opportunities |

Add a second variant where the *historical* decision-maker acted on the sensor between events (`policy_grid = readings`) while the learner works at event level. Then the event-level log misses what the operator reacted to, which is a confounding problem created by the coarse grid itself. This is a known result in causal inference for continuously evolving processes observed at discrete times (Zhang, Joffe & Small 2011, *Annals of Statistics*; verified). presbench already has `grid` and `policy_grid` as independent knobs; so far every experiment sets them equal.

This framing speaks directly to a process mining audience and needs little new code (a feature set restricted to event-level snapshots).

### 4.6 Make the comparisons statistically solid (needed before any claim)

- Test sets are 50 (cotton candy) and 33 (SBR) real cases. The sd between seeds (0.1 and 0.6) is as large as the effects of interest.
- Fix 1: k-fold over real cases, so every real case is a test case once (167 and 109 test cases instead of 50 and 33).
- Fix 2: report paired differences (same test cases, grid A minus grid B, learner A minus learner B) with bootstrap intervals over real cases, not mean ± sd over seeds.
- Also be explicit that `resamples_per_case = 20` shows the same real stream 20 times with different historical stops. A real log has one stop per stream. The data-budget axis should separate "number of distinct streams" from "logged decisions per stream".

### 4.7 Optional: path signatures as grid-independent features (untested)

Signature features summarise a path in a way that doesn't depend on how densely it was sampled, and stopping rules that are *linear* in them are provably rich enough for path-dependent problems (Bayer, Hager, Riedel & Schoenmakers 2023, *Annals of Applied Probability*; verified). That matches two of your observations: the linear learner was the stable one, and the SBR valley is a path-dependent feature ("rise from the running minimum") that single-reading rules miss. With about 100 real streams it may not beat your hand-made features, so treat it as an optional method comparison, not as a core claim.

### 4.8 Optional: a granularity selector (RQ4)

Choose the grid by a cross-validated, model-based value estimate, and prefer the coarsest grid whose value is within one standard error of the best. Baseline to compare with: the persistence selection heuristic of Metelli et al. 2020. Only start this after 4.1 to 4.6 are done.

## 5. Experiments and what each produces

| | Experiment | Output for the thesis | Depends on |
|---|---|---|---|
| E0 | Outcome on smoothed temperature (2.2); k-fold and paired intervals (4.6) | corrected versions of all existing tables | nothing |
| E1 | Value of each grid for hindsight oracle and full-information learner, both datasets | table "what granularity is worth" (RQ2) | E0 |
| E2 | Sweep outcome sharpness, plot grid cost against h/τ | the central figure of RQ2 | E1 |
| E3 | Ladder (4.1) per grid, with `delta` in {0, 0.5, 0.95} and several data budgets | the central table of RQ3 | E0 |
| E4 | Learners with all step-counts in seconds, against the current ones | evidence for the design rule (4.3) | E3 |
| E5 | Kernel-weighted evaluation against exact-match weighting | fix for the weighting failure; link to continuous treatments (4.4) | E3 |
| E6 | 2×2 information against decision opportunities, with mismatched historical grid | the process-mining-facing result (4.5) | E0 |
| E7 (optional) | signatures; selector | extra chapter | E3 |

## 6. Chapter outline

| Chapter | Content | What already exists |
|---|---|---|
| 1 Introduction | sensors make decision moments a design choice; the thesis sentence; contributions | this plan |
| 2 Background and related work | PresPM and causal evaluation; IoT-enriched logs; optimal stopping and when-to-treat; time discretisation in RL and causal inference | `reports/PresPM IoT literature study.md` and the six topic notes |
| 3 Problem formulation | decision grids; the three time scales; the ladder of values; timing as a continuous treatment | `docs/CORE.md` (grids), sections 4.1, 4.2, 4.4 here |
| 4 Benchmark | stream generator design, the "real stream is the untreated world" choice, adapters, validation, limits | `docs/STREAM_GENERATOR.md`, validation reports |
| 5 The value of granularity (RQ2) | E1, E2, E6 | granularity reports, section 2 |
| 6 Learning at fine granularity (RQ3) | E3, E4, E5 | `reports/learnability_first_results.md` |
| 7 (optional) Choosing the granularity | E7 | |
| 8 Discussion and conclusion | guidelines for practitioners; limits of semi-synthetic evaluation; future work | |
| Appendices | dataset screening; two linked decisions (start and stop); several actions per case | screening reports, `twostage.py`, `stream/multi.py` |

## 7. What to stop doing

- **No more dataset search.** Two testbeds with opposite time-scale ratios are what the thesis sentence needs. The screening becomes an appendix table that supports claim 1 of section 4.2.
- **The two-decision (start and stop) work goes to an appendix.** Its headline result is that deciding jointly gains 0.05, which doesn't serve the main claim.
- **Several actions per case stays as built, as future work.**
- **No more learners for their own sake.** Add a learner only when an experiment in section 5 needs it.

## 8. Timeline

Assumes submission around early June 2027; adjust if your faculty's date differs.

| When | Work | Writing in parallel |
|---|---|---|
| Nov 2026 | agree on the thesis sentence and RQs with supervisors; E0 | chapter 2 from the literature study |
| Dec 2026 | E1, E3 (ladder into `learnability.py`) | chapter 4 from the design docs |
| Jan 2027 (exams) | E2 sweeps run unattended | chapter 3 |
| Feb 2027 | E4, E5, E6 | chapter 5 |
| Mar 2027 | optional E7; rerun everything with final settings | chapter 6 |
| Apr 2027 | no new experiments | full draft to supervisors |
| May 2027 | revisions | introduction, conclusion, abstract |

## 9. Risks

| Risk | How to handle it |
|---|---|
| The outcome models are partly chosen, so any single number can be questioned | claim patterns across sweeps (E2), label every term as fitted, from literature, or chosen, as the adapters already do |
| Cotton candy effects are small in absolute terms (0.2 g on 8 g) | report them relative to the reachable headroom, and show how they scale with outcome sharpness |
| After smoothing the temperature (E0), every-reading decisions may no longer beat 11.5 s | that is still a result: it supports section 4.2 (h_s far below τ adds nothing) and the events-against-periodic effect remains |
| SBR cannot show learning gains near the ceiling | keep it as the contrasting "slow process" case, and say so; don't present its oracle gap as learnable |
| The historical log has almost no early stops (87% at the window end) | this is real and worth stating; `delta` and the number of logged decisions per stream are the knobs that show its effect |

## 10. Questions for the supervisors

1. Do they accept the thesis sentence and RQ1 to RQ3 as the scope?
2. Is a single decision per case (when to stop) enough for the main line, with two linked decisions in an appendix?
3. Is the fluctuation in the infrared head temperature measurement noise or real? (They may know the dataset authors.)
4. Do they want the link to continuous treatments (4.4) developed, given the original topic text?
5. Is the optional selector (RQ4) something they care about, or is a set of guidelines enough?

## 11. References added today

Verified by search today:
- Dupuis & Wang (2005), "On the convergence from discrete to continuous time in an optimal stopping problem", *Annals of Applied Probability* 15(2). [arXiv math/0505241](https://arxiv.org/abs/math/0505241)
- Bayer, Hager, Riedel & Schoenmakers (2023), "Optimal stopping with signatures", *Annals of Applied Probability* 33(1). [arXiv 2105.00778](https://arxiv.org/abs/2105.00778)
- Zhang, Joffe & Small (2011), "Causal inference for continuous-time processes when covariates are observed only at discrete times", *Annals of Statistics* 39(1). [arXiv 1103.1472](https://arxiv.org/abs/1103.1472) (this resolves the "unconfirmed" entry in `causal_ml_treatments.md`)

From memory, not re-opened today (check before citing):
- Brown, Smith & Sun (2010), "Information relaxations and duality in stochastic dynamic programs", *Operations Research* 58(4)
- Rogers (2002), "Monte Carlo valuation of American options", *Mathematical Finance* 12(3)
- Haugh & Kogan (2004), "Pricing American options: a duality approach", *Operations Research* 52(2)

Overlap check: searches today for 2026 work on PresPM with decisions between events, on offline learning of stopping rules from logs, and on choosing the decision frequency from logged data found nothing that covers your combination. The closest remain the ones in your literature study (Frost et al. 2026, Burns et al., Metelli et al. 2020).
