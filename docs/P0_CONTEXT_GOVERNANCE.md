# P0 context governance

`verification_type: software_test`. This report records a local measurement. It does not assign `EST` and it does not change canonical `data/`.

Baseline is `origin/main` `f79f22420cbbb8f1785f4ad5b89d591e9ef9abfb`. The P0 command is:

```bash
python -m upi.cli context --task bridge-validation --format json
```

## Tokenizer

`tiktoken` and `tokenizers` were not installed. No model provider was called. Every token figure uses `utf8-bytes-div-4`: `(utf8_bytes + 3) // 4`. The package field `usage.estimate` is `true`. `tool_calls` is `0` because the selector does not invoke a model or an external tool.

## Context

| Measure | Published baseline | P0 `bridge-validation` |
|---|---:|---:|
| Decision | Command does not exist | `CONTEXT_READY` |
| Files | 588 text files of 689 tracked | 8 opened |
| Estimated tokens | 914241 for the tracked text | peak 1644 (input 25, retrieved 1619, output 2353) |
| Rules in the package | none | 11 |
| Tool calls | 0 | 0 |
| Local read time | 0.0097 s | 0.0055 s |

The baseline token count is the cost of reading the tracked text in this checkout. P0 opens the pinned sources for the selected rules and returns their statements. It does not open the rest of the repository.

## Quality

The same five records were judged by `validate_bridge_json`, `validate_node_json` and `check_record` on `f79f224` and on this branch. No legacy accept/reject flipped. `regression_count` was `0`.

| Fixture | Baseline validator | P0 validator | P0 context |
|---|---|---|---|
| Bridge `HYP` without falsification | reject | reject | `STOP` |
| Bridge `DER` with evidence | accept | accept | `CONTEXT_READY` |
| Bridge `DER` without evidence | accept | accept | `STOP` |
| Node `DER` without evidence | reject | reject | `STOP` |
| Node `EST` with evidence | reject | reject | `STOP` |

The evidenceless bridge is a tighter task rule. `validate_bridge_json` still accepts it, on both commits. The context task stops and names `evidence`, `primary_sources` and `provenance`. A false equation that already carries an evidence field is not detected by this layer.

## Tests on this branch

`pytest tests`: 447 passed, 11.10 s, Python 3.14.10. That run includes the tests present on `f79f224` plus `tests/test_context_governance.py`. `ruff check` on the touched Python files passed. `mypy` on `context_governance.py`, `cli.py` and `remote.py` passed.

The full suite appended rows to `data/research/mirror_loop_checkpoints.jsonl`. Those rows were restored and are not part of this change.
