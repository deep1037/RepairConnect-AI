# Assignment test results

Executed with actual LangGraph, LangChain offline extraction and SQLite; fresh shared mock fixture.

| Case | Expected | Actual | Result | Decision reason |
|---|---|---|---|---|
| 01 · Wrong key | invalid_key | invalid_key | PASS | Invalid key logged; ask for 1, 2 or 3. Reservation retained. |
| 02 · No answer | no_answer | no_answer | PASS | No answer logged; keep unconfirmed reservation for review/retry. |
| 03 · Customer changes mind | cancelled | cancelled | PASS | Customer cancelled; freed slot offered to matching FIFO waitlist. |
| 04 · Unclear time | unclear_details | unclear_details | PASS | Missing or vague problem, landmark or exact time; request human clarification. |
| 05 · Full slot | slot_full | slot_full | PASS | Requested slot is full; keep original reservation, ask human for alternatives. |
| 06 · Burning smell | urgent_handoff | urgent_handoff | PASS | Potential safety concern; stop routine scheduling and alert human. |
| 07 · Unknown price | unknown_faq | unknown_faq | PASS | Question not supported by FAQ; no price invented. |
| 08 · Contact opt-out | do_not_call | do_not_call | PASS | Contact opt-out saved; booking unchanged pending manual review. |

**8/8 cases passed.**
Cancellation transferred B03's 09:00 slot to V-W01. Full-slot scenario retained B05's 11:00 reservation.
Run `python -m pytest -q` for additional assertions and concurrency/rollback tests.
