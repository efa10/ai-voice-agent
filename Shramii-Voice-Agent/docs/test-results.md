# Eight assignment test cases — offline business-rule test run

Each case starts from an independent fresh mock dataset. Case 3 first confirms; cases 4–5 first choose reschedule.

| Case | Input | Observed result | Reason |
|---|---|---|---|
| 1 | 7 | booked, invalid-option prompt | Invalid key; booking retained |
| 2 | no_answer event | no_answer, human handoff | Slot held for confirmation |
| 3 | 1, then “Actually, I will not be home” | cancelled; P01 promoted | Freed slot offered to first eligible waiting customer |
| 4 | “Come sometime after lunch, maybe” | human_review | No definite slot |
| 5 | Request 9 AM from original 11 AM | human_review | 9 AM already full; original slot retained |
| 6 | “There is a burning smell” | human_review | Urgent potential hazard |
| 7 | “How much will the repair cost?” | human_review | FAQ contains no verified repair total |
| 8 | “Do not call me again” | do_not_call, human handoff | Persistent opt-out; existing slot held |

All seven unittest methods passed (one method covers all eight cases; remaining methods cover Hindi, partial extraction, FAQ, opt-out, reschedule and cancellation idempotence). See test_results.json for exact outputs and schedule rows. Live services were not tested in this environment.
