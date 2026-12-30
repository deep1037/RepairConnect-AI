# Shramii AI/ML Intern Assignment — Submission Checklist

| Requirement ("What to submit") | Status | Repository Location |
| --- | :-: | --- |
| Code repository with README & setup steps | Ready locally (commit ready to push) | [`README.md`](../README.md), [`docs/WINDOWS_SETUP.md`](WINDOWS_SETUP.md), [`docs/DOCKER_GUIDE.md`](DOCKER_GUIDE.md) |
| 3-minute demo video | Ready (`185.94 s`, `1280×720`, `en-IN` neural voiceover) | [`docs/demo/repairconnect_ai_3min_demo.mp4`](demo/repairconnect_ai_3min_demo.mp4) |
| Two LangSmith traces (1 successful, 1 failed) | Local trace JSON exported; add free `LANGSMITH_API_KEY` to `.env` for hosted LangSmith links | [`docs/langsmith_traces/local_traces_sample.json`](langsmith_traces/local_traces_sample.json) |
| Flow diagram & 1-page integration design | Ready (Mermaid diagrams + no-code blueprint) | [`docs/INTEGRATION_DESIGN.md`](INTEGRATION_DESIGN.md), [`docs/ARCHITECTURE.md`](ARCHITECTURE.md) |
| Results for all 8 mandatory test cases | **8/8 PASS** verified via Pytest & live eval API | [`docs/TEST_REPORT.md`](TEST_REPORT.md) |
| 10+ JSONL fine-tuning examples (Hindi/English) | **14/14 valid** (EN, HI Devanagari, Hinglish) | [`data/finetuning/extraction_examples.jsonl`](../data/finetuning/extraction_examples.jsonl) |
| PostgreSQL + MongoDB required queries & rationale | Verified live via `scripts/verify_dbs.py` | [`README.md`](../README.md), [`docs/ARCHITECTURE.md`](ARCHITECTURE.md), [`scripts/verify_dbs.py`](../scripts/verify_dbs.py) |
| 20-minute review preparation | Ready | [`docs/INTERVIEW_PREP.md`](INTERVIEW_PREP.md) |

## Quick Steps Before Clicking Send
1. Connect GitHub (or push locally) so `https://github.com/deep1037/RepairConnect-AI` contains all commits and GitHub Actions CI passes.
2. *(Optional but recommended for Shramii's LangSmith links)* Add a free `LANGSMITH_API_KEY` and `LANGCHAIN_TRACING_V2=true` in `.env`, run `POST /api/v1/evaluation/run`, and paste the two generated `smith.langchain.com` trace URLs into your email.
3. Replace `[YOUR FULL NAME]` and upload/link the MP4 demo video (`docs/demo/repairconnect_ai_3min_demo.mp4`) if you host it on Google Drive or YouTube (Unlisted).
