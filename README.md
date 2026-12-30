# Genora AI Toolkit

[![CI](https://github.com/fergussonalex840-source/genora-ai-toolkit/actions/workflows/test.yml/badge.svg)](https://github.com/fergussonalex840-source/genora-ai-toolkit/actions/workflows/test.yml)

A small, provider-independent Python toolkit for regression-testing AI responses,
rendering repeatable prompt fixtures, and estimating token costs locally. It is
designed for developers who already have a way to call their AI model and want a
reproducible, inspectable quality gate before shipping changes.

**Status:** early-stage v0.2.0. Feedback and reproducible use cases are welcome.
Python 3.10+; zero runtime dependencies, no required API key, no telemetry.

## Quick start

From the repository root:

```bash
python -m genora_toolkit render --template examples/template.txt --cases examples/cases.jsonl
python -m genora_toolkit check --cases examples/cases.jsonl --responses examples/responses.jsonl
python -m genora_toolkit cost --usage examples/usage.jsonl --rates examples/rates.json
python -m unittest discover -s tests -v
```

Optional local installation: `python -m pip install .`. Then use `genora` instead
of `python -m genora_toolkit`. Installing may require build tools; running from
the source tree does not.

## 1. Render repeatable prompts

Each JSONL case has a unique string `id`, a `variables` object containing string
values, and assertions. Templates use Python's safe `string.Template` syntax:
`$name` or `${name}`. A literal dollar sign is `$$`. Missing variables fail
instead of silently substituting empty values.

Example case:

```json
{"id":"billing","variables":{"message":"Incorrect invoice"},"assertions":[{"op":"json_equals","path":"/category","value":"billing"}]}
```

The render command writes one JSONL object with `id` and `prompt` per case. Send
those prompts using your own model or service; capture its **actual** output
as JSONL rows with a string `text` and matching `id`. The built-in example
responses are illustrative fixtures, not outputs from a live AI model.

## 2. Check saved responses

```bash
python -m genora_toolkit check --cases examples/cases.jsonl --responses examples/responses.jsonl > report.json
```

The report contains pass/fail counts plus individual assertion outcomes. It
does not repeat response content. All comparisons are case-sensitive, and
JSON assertions require the entire response to be valid JSON (not markdown).
JSON comparisons distinguish booleans from integers and integers from floats.

| Assertion | Fields | Meaning |
| --- | --- | --- |
| `contains` | value (string) | Text contains substring |
| `not_contains` | value (string) | Text does not contain substring |
| `equals` | value (string) | Exact text match |
| `json_valid` | none | Strict JSON parse succeeds |
| `json_exists` | path | JSON pointer resolves, including null values |
| `json_type` | path, value | Type matches (string, number, integer, boolean, null, object, array) |
| `json_equals` | path, value | Exact recursive JSON equality |

Paths use JSON Pointer syntax: `/items/0/name`, with `~1` for slash and `~0`
for tilde; an empty path addresses the whole document.

Exit codes: 0 = success; 1 = at least one response failed or is missing;
2 = malformed input, unknown response ID, duplicate ID or other usage error.
This makes the tool suitable for CI without an API call. It does not evaluate
semantic meaning, safety, factual accuracy or model hallucinations.

## 3. Compare two runs before shipping an AI change

Record a baseline and candidate from the same fixtures, for example before and
after a prompt or model update. The included candidate deliberately introduces
one synthetic regression so you can see how the quality gate behaves.

```bash
python -m genora_toolkit compare --cases examples/cases.jsonl --baseline examples/responses.jsonl --candidate examples/candidate.jsonl
```

Expected summary: 2 baseline passes, 1 candidate pass, 1 regression,
1 unchanged pass. The command exits with status 1 for this example.
The output identifies case IDs and failing assertion indices without copying raw
responses. Exit 0 means no **new regressions**, not necessarily that every case
passed. Use `--require-all-pass` to fail on any candidate failure.
Invalid input exits 2. See [CI cookbook](docs/ci.md) for a working integration.

## 4. Estimate cost from usage logs

Supply JSONL rows with `model`, `input_tokens` and `output_tokens`, and a JSON
object mapping model names to input/output prices **per million tokens**, in a
single currency of your choice. Example rates are fictional. All calculations
use decimal arithmetic; rates are not fetched from vendors. Cached tokens,
tools, images, audio, taxes and other pricing components are not included.

The cost report groups usage by model and returns exact decimal strings for
the estimated totals. It is not a billing statement.

## Privacy and security

Commands run offline. No API credentials, model responses or prompts are sent
to a third party. Keep real customer messages, production logs, API keys and
personal data out of public repositories; use synthetic or properly redacted
fixtures. Output redirection can persist prompts and reports on your disk.
Treat prompts as data: this toolkit does not execute them or eliminate prompt
injection from any downstream model.

## Contributing

Try the quick start and share feedback using the
[GitHub issue tracker](https://github.com/fergussonalex840-source/genora-ai-toolkit/issues/new/choose).
What workflow are you testing, and what did you need that the toolkit does not
yet support? Synthetic reproductions are particularly helpful.
See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).
MIT licensed; independent project, not affiliated with any model provider.
