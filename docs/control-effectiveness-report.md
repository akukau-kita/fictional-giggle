# Control Effectiveness Report (Template)

> Purpose: assess whether the bank/system is detecting, monitoring, and acting on suspicious fund flows (including suspected illegal online gambling fronts).  
> **Disclaimer:** indicators require human review; not legal determinations of guilt.

## 1. Why detection/monitoring/action fails
- **Detection worked but action failed:** alert generated, no/late triage or STR (see audit log gaps).
- **Fragmented visibility:** only flows within observed rails/entities are visible; cross-institution layering may be missing.
- **Process gaps:** EDD/KYC incomplete, alert backlog, unclear ownership, delayed escalation.
- **Disguise patterns:** mule/pass-through accounts, small-value structuring, “legitimate” business fronts, mismatched purpose.

## 2. Gambling-front misuse indicators (review required)
- Suspected gambling counterparty exposure (AML-001).
- Business/purpose mismatch (AML-002/004).
- Shared ownership with suspected entity (AML-003).
- Rapid pass-through / velocity (AML-005).
- Missing documentation (AML-006).

## 3. Responsibilities & evidence (detect → investigate → report → act)
| Responsibility | Expected control | System evidence |
|---|---|---|
| Detect | Rules/graph flag suspicious patterns | `detection_findings`, dashboard insights/network |
| Monitor/triage | Timely human review, SLA | `triage_status/by/at`, audit logs |
| Investigate | Case, EDD notes, STR draft | `investigation_cases`, STR JSON edits |
| Report/act | STR filed/decision, restrict/exit per law | STR `officer_determination`, `actions_taken`, audit |

## 4. Metrics (fill from dashboard/API)
- Open/untriaged alerts: ___
- High-risk entities: ___
- Cases without STR draft: ___
- Median time-to-triage: ___
- STRs drafted/edited/exported: ___

## 5. Officer determination
- Case/Entity: ___
- Determination: FILE_STR / ESCALATE_EDD / RESTRICT_EXIT / NO_ACTION (documented)
- Rationale: ___
