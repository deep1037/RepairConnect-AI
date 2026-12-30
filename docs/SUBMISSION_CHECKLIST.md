# Final submission checklist

## Included and verified
- [x] Python source repository structure, README and Windows scripts.
- [x] Mock data: 10 visits, 3 technicians, 4 waiting customers.
- [x] Actual LangGraph with calling, detail, decision and human handoff nodes.
- [x] LangChain extraction and FAQ retrieval; optional model-backed extraction configuration.
- [x] Database schema, PostgreSQL/MongoDB round-trip evidence, sample document and queries.
- [x] 8 required test cases and 10 JSONL training examples.
- [x] Flow diagram and one-page integration design.
- [x] 3-minute captioned evidence walkthrough and screen-recording script.
- [x] 19 automated tests, including dashboard, concurrency and rollback.

## Finish in your own accounts
- [ ] Install/run locally on Windows and confirm the dashboard opens.
- [ ] Switch to full database mode with Docker Desktop when ready.
- [ ] Create a GitHub repository and push the code, not secrets / runtime data.
- [ ] Add your own LangSmith API key, run `python -m scripts.langsmith_traces --share` (only when comfortable publishing mock traces), and verify both links.
- [ ] Optionally run the live LLM provider with your own API key; otherwise explain the deterministic offline demo honestly.
- [ ] Recommended: record a personal 3-minute live dashboard demonstration using the provided script, including your actual hosted traces.
- [ ] Submit repository URL, demo video and two actual LangSmith links.
