# Actual Test & Evaluation Report

Date: 2026-12-30  
Environment: Linux (Ubuntu 24.04), Python 3.12.16, Node.js 22.23.5, PostgreSQL 16 (Docker), MongoDB 7 (Docker)

## Backend Pytest Suite (`PYTHONPATH=. pytest -v`)
Result: **16 passed, 0 failed, 1 warning (Starlette deprecation)** in `4.22s`

| Test | Status |
| --- | --- |
| `test_case_1_invalid_key_press_7` | PASS |
| `test_case_2_no_answer` | PASS |
| `test_case_3_confirm_then_cancel` | PASS |
| `test_case_4_unclear_details_after_lunch_maybe` | PASS |
| `test_case_5_requested_slot_full_preserves_original` | PASS |
| `test_case_6_burning_smell_urgent_safety` | PASS |
| `test_case_7_unknown_repair_cost_escalates` | PASS |
| `test_case_8_do_not_call_me_again_sets_dnd` | PASS |
| `test_bilingual_hindi_and_hinglish_extraction` | PASS |
| `test_jsonl_examples_valid` (14/14 valid HI/EN/Hinglish rows) | PASS |
| `test_rag_hybrid_search_and_guardrails` | PASS |
| `test_concurrent_double_booking_prevented` (6 threads → 1 winner, 5 conflicts) | PASS |
| `test_real_postgres_and_mongo_integration` | PASS |
| `test_api_health_dashboard_and_eval` (8/8 scenarios, 6/6 RAG benchmarks) | PASS |
| `test_auth_login_and_invalid_token` | PASS |
| `test_signed_webhook_and_idempotency` | PASS |

## Frontend Verification
- `npm test` (Vitest): **2 passed, 0 failed** (`src/UI.test.tsx`)
- `npm run build` (`tsc -b && vite build`): **Succeeded cleanly in 4.95s**

## Bugs Discovered & Fixed During Testing
1. **`numpy.float64` msgpack serialization in LangGraph `MemorySaver`:** Cast hybrid RAG similarity and RRF scores explicitly to native Python `float`.
2. **`.local` dev email rejected by Pydantic `EmailStr`:** Replaced with pattern validation accepting `.local` development accounts.
3. **Regex false match on `"repairs"` / `"boilers"` matching `"rs"`:** Added `\b` word boundaries to `PRICE_QUERY_PATTERNS`.
4. **Stopword inflation in BM25 & RRF ranking:** Added English stopword filtering and calibrated semantic (`>= 0.12`) + BM25 (`>= 2.5`) support thresholds — `"burning smell"` jumped cleanly to `safety_policy.md` rank #1, and out-of-scope industrial boiler queries dropped cleanly below threshold (`sem=0.069, lex=0.526`).

## LangSmith Note
`LANGSMITH_API_KEY` was not configured in this environment. Traces are transparently recorded locally and in MongoDB (`mode: local_only`, `langsmith_url: null`), including one intentional failed demo trace (`eval_intentional_failure_demo:invalid_slot_format`).
