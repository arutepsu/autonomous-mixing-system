"""Read-only objective gain calculation port (C2b, ADR-068 Proposed).

Invocation is deterministic computation over immutable records: no filesystem, clock, identity, provider, mutation,
action, callback or arbitrary-candidate projection, and not a charged provider tool turn. A report grants no
approval, availability, permission or measured verdict.
"""

from typing import Protocol

from autonomous_mixing.core.records.decision import Situation
from autonomous_mixing.core.records.identifiers import VersionRef
from autonomous_mixing.core.records.objective_calculation import ObjectiveGainCalculation
from autonomous_mixing.core.records.objectives import ObjectiveEvidence


class ObjectiveGainCalculator(Protocol):
    @property
    def algorithm(self) -> VersionRef: ...

    def calculate(
        self, situation: Situation, objectives: tuple[ObjectiveEvidence, ...]
    ) -> ObjectiveGainCalculation: ...
