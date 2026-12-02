# Plan for the 8 December 2026 feedback moment

Written 2026-11-17. Three weeks left (21 days).

## 1. What is actually asked

From `thesis_info.txt`, section 3. This is the whole official brief:

| Item | Requirement as written | What is *not* specified |
|---|---|---|
| Literature review (draft) | about 10 to 15 scientific references, well formatted; a **bulleted overview and structure** of the review | length, whether full prose is expected, citation style |
| Research questions | "research questions" | how many, how formal |
| Methodology proposal | "proposal for methodology" | level of detail, whether a timeline or first results are expected |
| Format | reference manager recommended (e.g. Mendeley) | template, language, page limit, how to hand in (Toledo? email?) |

Three things to keep in mind:

- **It is optional and it is a draft.** It is the first of three feedback moments. Its purpose is to get feedback early, not to be graded. A clear, honest draft is worth more than a polished one that hides open questions.
- **"Bulleted overview and structure" means they accept an outline.** The minimum valid hand-in is: a structured bullet outline of the review with 10 to 15 properly formatted references, plus RQs, plus a methodology sketch. Prose is a bonus.
- **Your thesis no longer matches the official title** ("continuous treatment effects for machine calibration"). The supervisors approved the shift, but whoever reads the draft needs to see why the topic is now decision timing and granularity. This is the single most important thing the draft must do well.

### What I don't know (ask or check, 15 minutes)

There is no more official information in this repository, and I don't have KU Leuven's internal guidelines. These are normally on the Toledo course page of the master's thesis or in the faculty's thesis regulations. Check these, or ask your daily supervisor in one email:

1. How to hand in: Toledo upload, or email to promotor and supervisor?
2. Expected length? (Typical for this kind of first draft: 5 to 10 pages. That's my estimate, not a rule.)
3. Citation style? (APA 7 is the common default in Leuven's economics and business faculty; check.)
4. Is there a thesis template (title page, fonts) they want already now?
5. Language: English? (Your work so far is all in English.)
6. The faculty's policy on generative AI use, and whether a disclosure is required. This matters because much of the literature study and the plan were drafted with AI help (see section 4, risk 1).

You can combine questions 1 to 5 with the RQ check in section 3, step 1.

## 2. What you already have

You are in a much better position than "not much to work with" suggests. Most of the content exists; the work is selecting, condensing and rewriting it in your own words.

| Needed for 8 Dec | Already exists | Gap |
|---|---|---|
| 10 to 15 references | 308-entry master bibliography, 127 entries marked verified, in `reports/PresPM IoT literature study.md` | pick 12 to 15, import them into a reference manager with correct metadata |
| Overview and structure of the review | the study's 5 thematic sections + "seven near-misses" table + "eight gaps" | turn into a 1-page bullet outline |
| Review text | 12,500 words of synthesis, plus 6 topic notes in `research_notes/` | too long, and not in your own voice: write 2,500 to 4,000 words yourself |
| Research questions | RQ1 to RQ4 in `reports/thesis_plan.md` section 3 | not yet agreed with supervisors; wording to sharpen |
| Methodology | thesis_plan sections 4 and 5 (experiments E0 to E7), presbench design docs, working code and first results | condense to a 2 to 4 page proposal |

## 3. Work plan

Effort in focused hours. Total about **30 to 40 hours**, so roughly 10 to 13 hours a week for three weeks. Everything below "must" is enough for a good hand-in; "should" and "could" improve it.

### Week 1 (17 to 23 Nov): decide scope and references

| # | Task | Hours | Priority |
|---|---|---|---|
| 1 | Email your daily supervisor: the thesis sentence and RQ1 to RQ3 (plan section 1 and 3), plus the format questions of section 1 above. Ask for a quick yes/no on scope before 1 Dec. | 1 | must |
| 2 | Install Zotero or Mendeley; set the citation style | 0.5 | must |
| 3 | Select 12 to 15 core references (starting list in section 5). Open each one, read at least abstract, introduction and conclusion, and write 3 to 5 bullets per paper in your own words: what it does, what it assumes, how your thesis differs | 6 to 8 | must |
| 4 | Import them with full metadata. Use the published version where it exists (journal or conference), not the arXiv one. Check every entry tagged `[S]` | 1.5 | must |

### Week 2 (24 to 30 Nov): literature review

| # | Task | Hours | Priority |
|---|---|---|---|
| 5 | Bullet outline of the review (structure in section 6). This alone satisfies the "bulleted overview" requirement | 2 | must |
| 6 | Write the review in prose from your own bullets of step 3, section by section, ending in "the gap this thesis fills" | 8 to 12 | should |
| 7 | One figure: event clock against sensor clock (events far apart, readings dense, the decision window between them). Helps every reader instantly | 1 to 2 | could |

### Week 3 (1 to 7 Dec): RQs, methodology, assembly

| # | Task | Hours | Priority |
|---|---|---|---|
| 8 | Final RQs, updated with the supervisor's reply (section 7) | 1 to 2 | must |
| 9 | Methodology proposal (section 8): 2 to 4 pages | 6 to 8 | must |
| 10 | Short timeline to June 2027 (from plan section 8) and a list of open questions for the supervisors (plan section 10) | 1 | should |
| 11 | Assemble in the template, check all references are cited and formatted, proofread | 3 | must |
| 12 | Hand in on **Sunday 7 December**, keeping a day of margin | | |

**Don't run new experiments for this deadline.** The methodology proposal describes what you will do; it does not need results. The existing tables (granularity, learnability) can be mentioned as "preliminary findings" in one paragraph, with the two caveats from the plan (hindsight oracle, temperature fluctuation). The E0 rerun with a smoothed temperature can wait until after 8 December.

## 4. Risks for this deadline

| Risk | What to do |
|---|---|
| **1. Writing that isn't yours.** The literature study and plan were drafted with AI help. Submitting that text (or a close rewrite) can break KU Leuven's rules on generative AI and plagiarism, and a supervisor will notice the style. | Use the existing reports only as a map of what to read. Read the papers yourself and write the review from your own notes. Disclose AI use as the faculty requires. |
| 2. Citing a paper you have not opened, or with wrong metadata | Only cite what you opened in step 3. Entries tagged `[S]` are unverified. |
| 3. The reader is confused by the topic shift | State it in the first paragraph of the RQ section: original topic, why it was moved (decided at the meeting of mid-October), and how timing connects back to continuous treatments (plan section 4.4: the decision time is a continuous "dose"). |
| 4. Too much: 8 RQs, 8 experiments | Hand in RQ1 to RQ3 only; mention RQ4 as optional. In the methodology, describe the benchmark, the decision grids, the learners and the evaluation; list E0 to E6 as a short table. |
| 5. No supervisor reply before you write the RQs | Write them anyway and list the open choices explicitly as questions. That is what this feedback moment is for. |

## 5. Starting list of references (pick 12 to 15)

All taken from your master bibliography, marked verified there unless noted. You need both "your field" papers and "neighbouring field" papers, because the novelty is the combination.

**Prescriptive process monitoring (the field you are in)**
1. Kubrak et al. 2022, *Prescriptive process monitoring: Quo vadis?*, PeerJ Computer Science (survey; defines the field)
2. De Moor et al. 2025, SimBank, arXiv 2506.14772 (recommended in `thesis_info.txt`; semi-synthetic evaluation)
3. De Moor, Weytjens, De Smedt, De Weerdt, SCOPE, arXiv 2512.17629 (reference [1] in `thesis_info.txt`; sequences of interventions)
4. De Moor, Weytjens, De Smedt 2025, ProCause, ICPM 2025 (counterfactual outcome generation for real logs)
5. Weytjens, Verbeke, De Weerdt 2023, *Timing process interventions with causal inference and RL* (closest on timing)
6. Bozorgi et al. 2023, *Learning when to treat business processes*, CAiSE; or Shoush & Dumas 2022, *When to intervene?*
7. Teinemaa et al. 2018, *Alarm-based prescriptive process monitoring* (tagged `[S]`: check)
8. Reference [2] of `thesis_info.txt` (Springer, doi 10.1007/s44311-025-00011-x): open it and see where it fits; your supervisors listed it, so it should be in.

**IoT-enriched event logs**
9. One or two papers from `research_notes/PresPM IoT literature study/iot_process_mining.md` (e.g. an IoT event log format or event abstraction from sensor data); the cotton candy dataset paper if one exists.

**Decision timing and time discretisation (outside process mining)**
10. Nie, Brunskill, Wager 2021, *Learning when-to-treat policies*, JASA
11. Metelli et al. 2020, *Control frequency adaptation via action persistence in batch RL*, ICML
12. Zhang et al. 2023, *Managing temporal resolution in continuous value estimation*, NeurIPS
13. Frost, Vaidya, Harris 2026, *The impact of temporal resampling on the safety of clinical RL* (arXiv / PLOS Digital Health)
14. Zhang, Joffe & Small 2011, *Causal inference for continuous-time processes when covariates are observed only at discrete times*, Annals of Statistics

**Continuous treatments (link to the original topic)**
15. Kallus & Zhou 2018, *Policy evaluation and optimization with continuous treatments*, AISTATS

That is 15 plus the supervisors' reference. If you must drop some, drop 6, 7 and 13 first.

## 6. Suggested structure of the literature review

- **1. Prescriptive process monitoring**: goal, intervention types, why evaluation needs (semi-)synthetic data; causal and RL approaches (1 to 7)
- **2. IoT-enriched event logs**: what sensors add to event logs; current work is about abstraction and prediction, not prescription (8, 9)
- **3. When to intervene**: timing in PresPM (5, 6, 7) and in causal inference (10, 14)
- **4. Decision frequency and time discretisation**: finer decisions are more expressive but harder to learn from data (11, 12, 13)
- **5. Continuous treatments**: the original topic; decision time as a continuous dose (15)
- **6. Gap and positioning**: no PresPM work lets decisions happen between events using sensor readings, or studies what that is worth and when it can be learned

## 7. Research questions (draft, to confirm with supervisors)

Condensed from `reports/thesis_plan.md` section 3:

- **RQ1** How can a semi-synthetic benchmark for prescriptive process monitoring be built from real sensor streams, so that decisions can be taken at any sensor reading and the true value of every policy is known?
- **RQ2** How much is gained by deciding between events instead of only at events, and which properties of the process determine that gain?
- **RQ3** Can policies that decide at sensor level be learned from historical logs, and how does learning degrade as the decision granularity gets finer?
- RQ4 (optional) Can a suitable decision granularity be selected from the historical log alone?

## 8. Methodology proposal: what to cover

About 2 to 4 pages. One short subsection per item; most of it can be described from what is already built.

1. **Approach**: semi-synthetic evaluation. The real sensor stream is the untreated world; the intervention effect and outcome are specified, so every policy can be evaluated exactly (fundamental problem of causal inference, as in `thesis_info.txt` section 2).
2. **Data**: cotton candy (Zenodo IoPT community) as main case; Eawag wastewater SBR as contrasting slow process. Why these two: very different ratio between sensor rate, event gaps and how fast the outcome changes. Dataset screening goes in an appendix.
3. **Decision problem**: when to stop (spinning / aeration). Outcome (KPI), allowed actions, historical policy, and which parts are fitted on data versus chosen.
4. **Decision grids** as the experimental variable: events only, every k-th reading, every reading.
5. **Learners**: baselines (historical, fixed rules), causal / offline learners (IPW, direct method, FQI, Longstaff-Schwartz with gradient boosting).
6. **Evaluation**: true policy value; ladder from hindsight oracle to full-information learner to offline learner to historical policy; k-fold over real cases with paired bootstrap intervals; data-budget sweeps.
7. **Planned experiments**: E0 to E6 as a short table (plan section 5).
8. **Preliminary findings and known limitations**: one paragraph, including the hindsight-oracle and temperature-fluctuation caveats.
9. **Timeline** to June 2027.

## 9. Short version

- About **30 to 40 hours** over three weeks; feasible next to courses.
- Week 1: email supervisors, pick and read 12 to 15 papers, reference manager.
- Week 2: outline and write the literature review.
- Week 3: RQs, methodology, assemble, hand in on 7 Dec.
- No new experiments, and write it in your own words.
