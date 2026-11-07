"""presbench.stream: build a benchmark from sensor streams out of five parts (docs/STREAM_GENERATOR.md).

  case.py      StreamCase (real channels = the world without action), Counterfactual (after an action)
  events.py    event rules: Threshold, PhaseMachine, ChangePoint, Periodic, Recorded, EventRules
  response.py  response models: Truncate, FirstOrder, Impulse, Saturating, Combined
  outcome.py   StreamOutcome (KPI of a counterfactual stream) and the bridge to the core's Outcome
  compose.py   StreamSource and ComposedAdapter (runs on the existing single-decision core)
  multi.py     several actions per case: Action, MultiActionEnv (simulator), generate_log, offpolicy_value
"""
from .case import StreamCase, Counterfactual
from .events import EventRule, EventRules, Threshold, PhaseMachine, ChangePoint, Periodic, Recorded
from .response import ResponseModel, Truncate, FirstOrder, Impulse, Saturating, Combined
from .outcome import StreamOutcome, StreamOutcomeBridge
from .compose import StreamSource, ComposedAdapter
from .multi import (Action, StepPolicy, RandomTiming, MultiActionEnv, apply_actions, rollout, evaluate, generate_log, write_log,
                    offpolicy_value, WAIT)
