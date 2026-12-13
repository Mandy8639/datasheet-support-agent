import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "golden" / "matchday_test.jsonl"

MINIMUMS = {
    "multimodal_retrieval": 6,
    "groundedness": 8,
    "task_completion": 6,
    "tool_execution": 6,
    "approval_gate": 6,
    "abstention": 6,
}


def _cases():
    return [json.loads(line) for line in GOLDEN.read_text().splitlines() if line.strip()]


def test_frozen_hash_matches():
    expected = (ROOT / "golden" / "matchday_test.sha256").read_text().split()[0]
    assert hashlib.sha256(GOLDEN.read_bytes()).hexdigest() == expected


def test_category_minimums_and_unique_ids():
    cases = _cases()
    counts = Counter(c["category"] for c in cases)
    for cat, minimum in MINIMUMS.items():
        assert counts[cat] >= minimum, f"{cat}: {counts[cat]} < {minimum}"
    ids = [c["id"] for c in cases]
    assert len(ids) == len(set(ids))
