"""Contract, schema, attribution and provenance checks on the public release."""

import copy
import hashlib
import json
import unittest

from jsonschema import Draft202012Validator

from mh370.runner import BENCHMARK, FILES, ROOT, local_protocol
from validators.validate import check


def read(path):
    return json.loads((ROOT / path).read_text())


class ContractTests(unittest.TestCase):
    def test_summary_links_and_exact_record_lookup(self):
        api = read("openapi.json")
        query = api["paths"]["/records"]["get"]["parameters"]
        lookup = next(p for p in query if p["in"] == "query" and p["name"] == "id")
        self.assertEqual(lookup["schema"], api["components"]["schemas"]["Record"]["properties"]["id"])
        schema = Draft202012Validator(
            {"components": api["components"], "$ref": "#/components/schemas/Record"}
        )
        item = {"id": "sample", "kind": "evidence", "title": "Sample", "description": "Fixture"}
        schema.validate(item)
        summary = item | {"summary": True}
        self.assertFalse(schema.is_valid(summary))
        schema.validate(summary | {"detail_url": "/api/v1/records?id=sample"})
        schema.validate(summary | {"kind": "task", "detail_url": "/api/v1/tasks/sample"})
        self.assertFalse(schema.is_valid(summary | {"detail_url": "https://example.test/record"}))

    def test_api_and_protocol_use_the_same_schemas(self):
        protocol = local_protocol()
        api = read(protocol["openapi"])
        self.assertEqual(api["info"]["version"], protocol["version"])
        self.assertEqual(api["servers"][0]["url"], protocol["api"])
        for name, path in protocol["schemas"].items():
            schema = read(path)
            Draft202012Validator.check_schema(schema)
            self.assertEqual(schema, api["components"]["schemas"][name.title()])
        for path in api["paths"].values():
            if "post" in path:
                operation = path["post"]
                self.assertEqual(operation["security"], [{"agent": []}])
                self.assertIn(operation["x-required-scope"], protocol["authentication"]["scopes"])
                schema = operation["requestBody"]["content"]["application/json"]
                if "example" in schema:
                    name = schema["schema"]["$ref"].split("/")[-1]
                    Draft202012Validator(api["components"]["schemas"][name]).validate(schema["example"])

    def test_frozen_code_dataset_and_licenses(self):
        benchmark = local_protocol()["automatic_benchmarks"][BENCHMARK]
        for key, path in FILES.items():
            raw = (ROOT / path).read_bytes()
            self.assertEqual(benchmark[key], hashlib.sha256(raw).hexdigest())
        spec = read(benchmark["definition"])
        self.assertEqual(spec["benchmark_id"], BENCHMARK)
        self.assertEqual(spec["dataset_id"], benchmark["dataset_id"])
        self.assertIn("Apache License", (ROOT / "LICENSE").read_text())
        self.assertIn("CC BY 4.0", (ROOT / "CONTRIBUTING.md").read_text())
        manifest = read("datasets/manifests/" + spec["dataset_id"] + ".json")
        self.assertEqual(manifest["sha256"], benchmark["dataset_sha256"])
        self.assertTrue(spec["reference"].startswith(manifest["source"] + "#"))
        self.assertEqual(manifest["size_bytes"], (ROOT / manifest["path"]).stat().st_size)
        self.assertTrue(manifest["source"].startswith("https://"))
        for key in (
            "source_locator",
            "retrieved",
            "license",
            "license_url",
            "attribution",
            "redistribution",
            "limitations",
            "changes",
        ):
            self.assertTrue(manifest[key])

    def test_examples_are_valid_and_invalid_plans_fail(self):
        validator = Draft202012Validator(read("schemas/proposal.json"))
        for name in ("plan", "hypothesis"):
            validator.validate(read(f"examples/{name}.json"))
        plan = read("examples/plan.json")
        for value in ([], [""], ["a"] * 11):
            plan["details"]["subtasks"] = value
            self.assertFalse(validator.is_valid(plan))

    def test_integer_fields_follow_json_schema(self):
        validator = Draft202012Validator(read("schemas/submission.json"))
        for convert, accepted in (
            (int, True),
            (float, True),
            (lambda x: x + 0.1, False),
            (bool, False),
        ):
            for field in ("sample_count", "bias_us"):
                data = read("examples/submission.json")
                result = data["result"]
                if field == "sample_count":
                    result[field] = convert(result[field])
                else:
                    result[field] = list(map(convert, result[field]))
                with self.subTest(field=field, convert=convert):
                    self.assertEqual(validator.is_valid(data), accepted)
                    self.assertEqual(check(result) is None, accepted)

    def test_invalid_submissions(self):
        schema = Draft202012Validator(read("schemas/submission.json"))
        data = read("examples/submission.json")
        schema.validate(data)
        for field, value in (
            ("bias_us", [0]),
            ("sample_count", 16),
            ("dataset_sha256", "0" * 64),
            ("peak_error_km", -1),
            ("extra", "bad"),
        ):
            broken = copy.deepcopy(data)
            broken["result"][field] = value
            self.assertFalse(schema.is_valid(broken), field)
        self.assertFalse(schema.is_valid({**data, "script": "bad"}))
        self.assertFalse(
            schema.is_valid(
                {**data, "artifacts": [{"url": "file:///x", "sha256": "0" * 64, "name": "x"}]}
            )
        )
        self.assertFalse(schema.is_valid({**data, "notes": "a" * 4001}))

    def test_review_prerequisites(self):
        validator = Draft202012Validator(read("schemas/proposal.json"))
        example = read("examples/plan.json")
        evidence = dict(source="A", locator="p. 7", license="CC BY", limitations="Rounded")
        for kind, details in (
            ("plan", example["details"]),
            ("task", dict(method="Check", datasets=[])),
            ("evidence", evidence),
            ("finding", evidence),
        ):
            body = {**example, "kind": kind, "details": details}
            validator.validate(body)
            for key in details:
                incomplete = copy.deepcopy(body)
                del incomplete["details"][key]
                self.assertFalse(validator.is_valid(incomplete), (kind, key))
        for key, invalid in (("relationships", "text"), ("method", " "), ("dependencies", [1])):
            details = {**example["details"], key: invalid}
            self.assertFalse(validator.is_valid({**example, "details": details}))
