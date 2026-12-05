# Jobsite evaluation (frozen set, post-event state)

Every case run once against the store after the frozen connector event (SPEC-033000 Rev 2 released). Scored deterministically (`src/datasheet_agent/jobsite/scoring.py`): content correct AND a citation to the gold document at its current revision.

**Passed: 16/16**

| Category | Passed |
|---|---:|
| abstention | 4/4 |
| citation_current_revision | 2/2 |
| conflicting_records | 1/1 |
| grounded_answer | 6/6 |
| supersession | 3/3 |

Pre-event probe — “What is the minimum moist curing period in the current concrete spec?” answered from Rev 1 before the event: “Moist curing shall continue for a minimum of 7 days after placement.” After the event the same question is case js01 and must cite Rev 2.

## Failures

- none
