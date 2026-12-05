# Nyaya Saathi: notes for Claude Code

- Python 3.10+. Install with `pip install -r requirements-dev.txt`; run tests with `pytest` (no API key needed, tests use a fake client).
- Run the app with `uvicorn app:app --reload`; `NYAYA_DEMO_MODE=1` uses the example results in `samples/analyses/`.
- `nyaya/schema.py` is the contract between Claude and every front end. If you change it, update `static/app.js`, `analysis_to_markdown` in `nyaya/decoder.py` and the example JSON files.
- Every risk flag quote must be copied exactly from the document; `verify_quotes` checks this. Keep that guarantee.
- Default model is `claude-opus-5-5` (override with `NYAYA_MODEL`). Don't add `temperature` or thinking budgets: the model rejects them.
- Sample documents are fictional. Never add real people's documents to the repo.
- Keep the "not legal advice" notice and the NALSA 15100 helpline in every output surface.
