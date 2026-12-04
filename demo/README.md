# Recordings for replay

Real AI answers can be recorded once and replayed later, for demos without the cloud and
without cost. Recordings are kept in `demo/recordings/<name>/<agent>/*.json` (folder:
`KCT_RECORDINGS_ROOT`). They hold only the AI's answers about fake sample data, never documents.

1. Set up a real provider in `.env` (for example `KCT_AI_PROVIDER=gemini`, `KCT_PROJECT_ID`,
   `KCT_LOCATION`).
2. Record: set `KCT_AI_RECORD=<name>`, then run, for example, a bench run in
   `notebooks/03_bench.ipynb` on the fake case.
3. Replay: `KCT_AI_PROVIDER=replay KCT_AI_REPLAY=<name>`. The same prompts get the recorded answers.

Never record on real ING evidence: recordings are committed and the repository is public.
