# Dataset candidates beyond IoPT (2026-11-07)

Goal: find real sensor data (no credentialing) that can support a semi-synthetic PresPM benchmark where decisions can be taken at any sensor reading, not only at events. Where no event log exists, we build one by event abstraction.

## 1. Is "real sensors + derived event log" viable?

Yes. It is not a hack: turning sensor data into an event log is an established research area called **event abstraction**.
- van Zelst, Mannhardt, de Leoni & Koschmider (2021), event abstraction survey, *Granular Computing*.
- Brzychczy, Aleknonytė-Resch, Janssen & Koschmider (2025), systematic review of process mining on sensor data, *KAIS* ([link](https://link.springer.com/article/10.1007/s10115-024-02297-y)). It names abstracting raw sensor data into events as the first challenge.
- Bertrand et al. (2022), survey of process mining on smart-space data ([KU Leuven Lirias](https://lirias.kuleuven.be/retrieve/718970)). It treats closing the granularity gap and segmenting into cases as the two conversion steps. This is likely from your own department's network.

Even the IoPT logs are partly built this way: in the smart factory, the events come from control signals.

The idea also fits the research question well. **Event abstraction is exactly what produces the coarse, event-aligned decision points.** The question "decide at events or at any sensor reading?" becomes "decide at the abstraction's granularity or below it?"

### Risks and how to handle them
| Risk | Mitigation |
|---|---|
| **Circularity.** If events are thresholds on the same sensors, the event-aligned baseline is just a coarse sensor policy. | Prefer datasets where some events are *recorded* rather than derived: machine phase or step markers, actuator setpoint changes, scheduled phases, clinical events. Derive only what is missing. State the abstraction rules explicitly as part of the benchmark. |
| **Replay validity.** With real traces you can only replay what happened. A decision that changes the future signal needs a dynamics model. | "When to *stop/end* a phase" decisions truncate the trace, so replay stays valid. That's how `cotton_candy_stop` works. "When to *switch*" decisions need a fitted transition model, like `heating.py`. Prefer stop-type decisions first. |
| **Outcome is invented anyway.** | Same as cotton candy. Prefer datasets with a measured per-case outcome you can anchor the KPI to (purity, quality label, capacity fade, energy). |

## 2. Screening criteria
1. Real sensor data, open or free-registration only.
2. Repeated instances with a clear case notion (batch, cycle, session, surgery).
3. Sensor rate much higher than the phase/event rate (the ratio that killed the tram dataset).
4. A plausible decision whose *timing* matters, ideally a stop/end decision.
5. A measured per-case outcome to anchor the KPI.
6. Ideally some recorded events or phases; a built-in variety of historical policies is a bonus.

## 3. Ranked candidates

### Tier 1: strong fit
**A. Batch distillation, RPTU Kaiserslautern (Zenodo 17395544, 2025; *Scientific Data* 2026).**
- 119 real runs on a lab-scale, industry-like plant. 1 s sampling, 18 sensors and **13 actuators**, so setpoint changes are recorded events. Also includes NMR concentration profiles (a product-purity outcome), images and audio.
- Faulty runs come paired with fault-free twins.
- A follow-up (arXiv 2604.09166) builds a **simulation of all 119 experiments**. That could serve as the transition model for counterfactuals.
- Decision: when to switch from total reflux to withdrawal, or when to cut or stop. This is a textbook timing problem in batch distillation.
- Caveats: 85.8 GB; n = 119 is about the same as cotton candy.
- [Zenodo](https://zenodo.org/records/17395544) · [arXiv](https://arxiv.org/abs/2510.18075v1)

**B. Battery fast-charging, Severson et al. 2019 (TRI/MIT/Stanford, data.matr.io).**
- 124 cells, 150 to 2,300 cycles each, so tens of thousands of cycles in total. Every cycle has voltage, current and temperature traces.
- The cycler logs protocol steps, which gives real events.
- **72 different charging protocols are a ready-made set of historical policies.**
- Decisions: when to switch the charging current step (needs a dynamics model), or when to stop charging (replay-friendly).
- Outcomes: per-cycle charge time and temperature rise, or per-cell capacity fade (long-horizon credit assignment).
- Access: free download. Still to check: the exact file layout of the in-cycle traces.
- [Nature Energy paper](https://www.doi.org/10.1038/S41560-019-0356-8) · [TRI page](https://tri.global/research/data-driven-prediction-battery-cycle-life-capacity-degradation)

**C. Sequencing batch reactor, wastewater (Eawag / Zenodo 3248962).**
- 107 real pilot cycles with pH, dissolved oxygen and redox (ORP) sensors. Phases are scheduled (fill, react, settle, draw), so the events are real.
- Decision: **when to end aeration**. This is the same structure as the cotton candy stop decision and gives a clean energy-vs-effluent trade-off. The literature already detects the end of aeration from the "ammonia valley" in pH.
- Caveats: small (1.6 MB, 107 cycles); licence listed as unknown on one aggregator, so check it. Good as a cheap second "stop" case that tests whether the cotton candy findings generalise.
- [Zenodo](https://zenodo.org/records/3248962)

**D. VitalDB (PhysioNet, Open Access, no training course needed).**
- 6,388 surgical cases with high-resolution vital signs (196 monitoring parameters), recorded drug infusions and clinical events (anaesthesia and surgery start/end), plus perioperative outcomes.
- Largest n by far. The sensor rate is far above the event rate.
- Decision: timing of an intervention for low blood pressure, or of drug titration.
- Caveats: a medical domain, far from IoT and manufacturing; clinically sensitive framing.
- [PhysioNet](https://physionet.org/content/vitaldb/) · [paper](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9178032/)

### Tier 2: usable with compromises
- **Injection moulding, SKZ/Fraunhofer (B2SHARE).** 564 parts (and a 303-part variant) with pressure curves at 200 Hz and OK/NOK labels. Decision: switchover or end of holding pressure. The settings come from a designed experiment, not a real operating policy, and n is small. [564-part set](https://b2share.eudat.eu/records/k0v7s-jf859) · [303-part set](https://b2share.eudat.eu/records/v64sz-f0f41)
- **ACN-Data EV charging (Caltech).** A free API token gives tens of thousands of sessions with plug-in/unplug events and charging-rate time series. Decision: when to charge or pause. Weak state information, because the sensor is mostly the controlled variable itself. [ev.caltech.edu](https://ev.caltech.edu/dataset)
- **Resistance spot welding (Mendeley rwh8kjzdch).** Process parameters, infrared images, and nugget diameter as the outcome. Not yet verified whether dynamic resistance curves are included. [Mendeley](https://data.mendeley.com/datasets/rwh8kjzdch/3)
- **Coffee roast profiles (Hugging Face).** A perfect analogue ("when to drop" the roast), but the origin and licence are unclear. [HF](https://huggingface.co/datasets/luispoveda93/coffee-roast-profiles)

### Rejected
- **MetroPT (Porto metro compressor).** A single continuously operating unit, only a handful of failures, no case notion.
- **Electric arc furnace.** No open per-heat dataset found.
- **Run-to-failure and test-rig data** (bearings, UCI hydraulic). Few runs or no decision.
- **IndPenSim.** Fully simulated (your criterion).
- **MIMIC.** Needs credentialing.

## 4. Recommendation
- Keep **cotton candy** as the primary testbed.
- Add **batch distillation (A)** as the main second case: a real industrial-style process with recorded actuator events and a simulation twin for counterfactuals.
- If time allows, add **SBR (C)** as a quick third "stop" case.
- Use **battery (B)** if scale or policy diversity becomes the bottleneck.
- Next step for each pick: download a sample, check sensor rate against event rate, and confirm the licence.
