import json
from pathlib import Path

import jsonschema

SCHEMA = json.loads(Path("schemas/node.schema.json").read_text(encoding="utf-8"))
VALID_EXAMPLES = (
    "established_mass_energy.json",
    "hypothesis_8hz.json",
    "quadralith.json",
)


def test_schema_is_valid() -> None:
    jsonschema.Draft202012Validator.check_schema(SCHEMA)


def test_example_records_validate() -> None:
    validator = jsonschema.Draft202012Validator(SCHEMA)
    for name in VALID_EXAMPLES:
        path = Path("data/examples") / name
        validator.validate(json.loads(path.read_text(encoding="utf-8")))


def test_hypotheses_require_nonempty_falsification_conditions() -> None:
    examples = (
        (
            "schemas/node.schema.json",
            {
                "address": "UPI<test,1,test,node>",
                "title": "Test hypothesis",
                "description": "Schema fixture.",
                "status": "HYP",
            },
        ),
        (
            "schemas/bridge.schema.json",
            {
                "source": "UPI<test,1,test,source>",
                "target": "UPI<test,1,test,target>",
                "relation": "DERIVED_FROM",
                "status": "HYP",
            },
        ),
        (
            "schemas/theory.schema.json",
            {
                "address": "UPI<test,1,test,theory>",
                "title": "Test theory",
                "description": "Schema fixture.",
                "status": "HYP",
                "domain": "test",
                "scope": "test",
            },
        ),
    )
    for schema_path, record in examples:
        schema = json.loads(Path(schema_path).read_text(encoding="utf-8"))
        validator = jsonschema.Draft7Validator(schema)
        assert list(validator.iter_errors(record))
        record["falsification_conditions"] = ["   "]
        assert list(validator.iter_errors(record))
        record["falsification_conditions"] = ["A declared result contradicts the hypothesis."]
        assert not list(validator.iter_errors(record))
