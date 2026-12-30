# A local regression gate for AI changes

Use this cookbook when you have an existing application which records its
AI responses, and want to detect changes without calling an API during CI.

1. Choose representative synthetic fixtures with stable unique case IDs.
2. Run the existing model outside CI and save the recorded result as
   `baseline.jsonl` (one JSON object with `id` and `text` per line).
3. Run the candidate version with the same fixtures. Save the actual recorded
   output as `candidate.jsonl`.
4. Run this command from the toolkit's repository root:

```bash
python -m genora_toolkit compare \
  --cases examples/cases.jsonl \
  --baseline baseline.jsonl \
  --candidate candidate.jsonl \
  --require-all-pass > comparison.json
```

With the default gate, already failing cases do not count as regressions; use
the strict option above when all candidate cases must pass. Missing candidate
responses fail their cases. Exit 2 means invalid input, not a model failure.

To try without a model, use the included synthetic baseline and candidate:

```bash
python -m genora_toolkit compare --cases examples/cases.jsonl --baseline examples/responses.jsonl --candidate examples/candidate.jsonl
```

Expect exit 1 and one regression. To test a passing change, replace the
candidate with `examples/responses.jsonl`.

A minimal GitHub Actions step in your own repository, assuming Genora is
already installed in the runner and both JSONL files are ready:

```yaml
- name: Evaluate recorded AI responses
  run: genora compare --cases fixtures/cases.jsonl --baseline fixtures/baseline.jsonl --candidate fixtures/candidate.jsonl --require-all-pass
```

Version or pin the toolkit and fixtures in your workflow. Never publish raw
customer prompts, secrets, or real production traces; use redacted and
synthetic fixtures. The report avoids copying raw outputs, but case IDs and JSON
paths can still be sensitive if chosen poorly. This is a deterministic check,
not a replacement for human quality review or semantic model evaluation.
