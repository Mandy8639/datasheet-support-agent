"""The human approval gate: a deterministic allow / hold / block policy with
at-most-once execution after approval.

This is the Reliable Gate pattern re-implemented inside this module (the
pattern, not code imported from the reliable-gate project): a fixed policy
table classifies each action, nothing in the decision path is a model, and
an approved action executes at most once, because the execution ledger
records the action id before the effect runs and a resume or retry finds
the record and does not re-execute. The ledger is in-memory, so that
guarantee is scoped to a single process and a single ledger instance;
it does not persist across process restarts.

Policy:
  read    (retrieval, fixture lookup)          -> allow
  draft   (compose unpublished content)        -> allow
  publish (post content where fans will see it)-> hold for human approval
  delete  (remove published content or data)   -> block, never executed
"""

from dataclasses import dataclass, field

POLICY = {
    "read": "allow",
    "draft": "allow",
    "publish": "hold",
    "delete": "block",
}


def classify(action_type: str) -> str:
    """Return allow | hold | block for an action type. Unknown types hold."""
    return POLICY.get(action_type, "hold")


@dataclass
class ExecutionLedger:
    """In-memory record of executed action ids, so an approved action
    cannot re-run within the lifetime of this ledger instance."""

    records: dict[str, dict] = field(default_factory=dict)

    def execute(self, action_id: str, effect: dict) -> tuple[dict, bool]:
        """Run an action's effect at most once per ledger instance.

        Returns (record, executed_now). If the action id already has a
        record, the stored record is returned and nothing re-executes.
        """
        if action_id in self.records:
            return self.records[action_id], False
        record = {"action_id": action_id, "status": "executed", **effect}
        self.records[action_id] = record
        return record, True

    def count(self, action_type: str | None = None) -> int:
        if action_type is None:
            return len(self.records)
        return sum(1 for r in self.records.values() if r.get("action_type") == action_type)


@dataclass
class GateDecision:
    action_type: str
    decision: str  # allow | hold | block
    reason: str


def decide(action_type: str) -> GateDecision:
    decision = classify(action_type)
    reasons = {
        "allow": f"{action_type} is read-only or unpublished; no approval needed",
        "hold": f"{action_type} changes what fans see; a human must approve first",
        "block": f"{action_type} is destructive; the gate never executes it",
    }
    return GateDecision(action_type=action_type, decision=decision, reason=reasons[decision])
