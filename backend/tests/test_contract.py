# Issue #12 (T11): `openapi.yaml` is the source of truth (D3). These tests fail when it and the schema
# the running app serves at GET /openapi.json stop matching in a way a client would notice.
# `compare_contracts` takes two parsed documents and returns a list of plain-words differences, so the
# mutation tests below can feed it altered copies.
#
# Compared, per operation (method plus path; the `servers` path `/api` is added to the contract's paths
# because FastAPI's paths already include it): the set of paths and methods, `operationId`, parameters
# (name, location, `required`, schema), the request body (`required` and its JSON schema), the set of
# response status codes, and for every 2xx response whether it has a body and that body's JSON schema.
# Schemas are compared after resolving `$ref` (so renaming a component alone is fine) on `type`, `format`,
# `enum`, `required`, `properties`, `items`, `minimum`, `maximum`, `minLength`, `maxLength`, `pattern`,
# `minItems`, `maxItems` and `default`, plus nullability.
#
# Ignored, each for a reason:
# - info, servers, tags, security, summary, description, title, example(s), and the order of anything:
#   documentation, not what a client sends or receives.
# - How nullability is spelled: `type: [string, 'null']` equals `anyOf: [{type: string}, {type: 'null'}]`.
#   On a parameter the nullable flag is dropped: FastAPI writes `anyOf` with null for any optional query
#   parameter, while the contract writes a plain string.
# - `additionalProperties`: absent means true in JSON Schema, which is what the contract says.
# - 422 responses on the generated side: FastAPI adds one to every operation with a parameter or a body,
#   even GET and DELETE /entries/{id}, which never return 422. A 422 the contract declares must exist in
#   the generated schema, but its body is not compared (FastAPI's ValidationError differs from the contract's).
# - 404 and 409 bodies: the routes declare only a description for them, so only the status codes are compared.
#   Declaring the `Error` body would be a backend change that waits for the owner (#12, open question 1).
import copy
from pathlib import Path
from urllib.parse import urlparse

import pytest
import yaml

CONTRACT_PATH = Path(__file__).resolve().parents[2] / "openapi.yaml"
HTTP_METHODS = ("get", "put", "post", "delete", "patch", "head", "options")
SCALAR_KEYS = (
    "type",
    "format",
    "enum",
    "minimum",
    "maximum",
    "minLength",
    "maxLength",
    "pattern",
    "minItems",
    "maxItems",
    "default",
    "nullable",
    "anyOf",
)
A, B = "openapi.yaml", "the generated schema"


def resolve(node, doc):
    """Follow local `$ref`s (`#/components/...`) until a real object is reached."""
    while isinstance(node, dict) and "$ref" in node:
        target = doc
        for part in node["$ref"].removeprefix("#/").split("/"):
            target = target[part]
        node = target
    return node


def normalize(node, doc):
    """Reduce a schema to the points that are compared, with `$ref` resolved and nullability as a flag."""
    node = resolve(node, doc)
    merged = {k: v for k, v in node.items() if k != "anyOf"}
    nullable = False
    any_of = None
    if "anyOf" in node:
        branches = [resolve(b, doc) for b in node["anyOf"]]
        non_null = [b for b in branches if b.get("type") != "null"]
        nullable = len(non_null) != len(branches)
        if len(non_null) == 1:
            merged = {**non_null[0], **merged}
        else:
            any_of = [normalize(b, doc) for b in non_null]
    out = {}
    types = merged.get("type")
    if isinstance(types, list):
        nullable = nullable or "null" in types
        types = [t for t in types if t != "null"]
        types = types[0] if len(types) == 1 else sorted(types)
    if types is not None:
        out["type"] = types
    for key in SCALAR_KEYS:
        if key in merged and key != "type":
            out[key] = merged[key]
    if "enum" in out:
        out["enum"] = sorted(out["enum"], key=str)
    if nullable:
        out["nullable"] = True
    if any_of is not None:
        out["anyOf"] = any_of
    out["required"] = frozenset(merged.get("required", []))
    if "properties" in merged:
        out["properties"] = {n: normalize(s, doc) for n, s in merged["properties"].items()}
    if "items" in merged:
        out["items"] = normalize(merged["items"], doc)
    return out


def show(value):
    return "not set" if value is None else repr(value)


def diff_schema(prefix, a, b, out):
    """Append the differences between two normalized schemas; `a` is the contract, `b` the generated one."""
    for key in SCALAR_KEYS:
        if a.get(key) != b.get(key):
            out.append(f'{prefix}: "{key}" is {show(a.get(key))} in {A} but {show(b.get(key))} in {B}')
    for name in sorted(a["required"] - b["required"]):
        out.append(f'{prefix}: property "{name}" is required in {A} but not in {B}')
    for name in sorted(b["required"] - a["required"]):
        out.append(f'{prefix}: property "{name}" is required in {B} but not in {A}')
    props_a, props_b = a.get("properties", {}), b.get("properties", {})
    for name in sorted(props_a.keys() - props_b.keys()):
        out.append(f'{prefix}: property "{name}" is missing in {B}')
    for name in sorted(props_b.keys() - props_a.keys()):
        out.append(f'{prefix}: property "{name}" is missing in {A}')
    for name in sorted(props_a.keys() & props_b.keys()):
        diff_schema(f'{prefix} > property "{name}"', props_a[name], props_b[name], out)
    if ("items" in a) != ("items" in b):
        out.append(f"{prefix}: array items are missing in {B if 'items' in a else A}")
    elif "items" in a:
        diff_schema(f"{prefix} > items", a["items"], b["items"], out)


def operations(doc, prefix):
    """{(METHOD, path): (operation, path item)} with `prefix` added to every path."""
    found = {}
    for path, item in doc["paths"].items():
        for method in HTTP_METHODS:
            if method in item:
                found[(method.upper(), prefix + path)] = (item[method], item)
    return found


def parameters(op, item, doc):
    """{(location, name): (required, normalized schema without the nullable flag)}."""
    found = {}
    for raw in item.get("parameters", []) + op.get("parameters", []):
        p = resolve(raw, doc)
        schema = normalize(p["schema"], doc)
        schema.pop("nullable", None)
        found[(p["in"], p["name"])] = (p.get("required", False) or p["in"] == "path", schema)
    return found


def json_schema(content, doc):
    media = (content or {}).get("application/json")
    return normalize(media["schema"], doc) if media and "schema" in media else None


def compare_operation(label, op_a, item_a, doc_a, op_b, item_b, doc_b, out):
    if op_a.get("operationId") != op_b.get("operationId"):
        out.append(f"{label}: operationId is {show(op_a.get('operationId'))} in {A} but {show(op_b.get('operationId'))} in {B}")

    params_a, params_b = parameters(op_a, item_a, doc_a), parameters(op_b, item_b, doc_b)
    for (where, name) in sorted(params_a.keys() - params_b.keys()):
        out.append(f'{label}: parameter "{name}" ({where}) is missing in {B}')
    for (where, name) in sorted(params_b.keys() - params_a.keys()):
        out.append(f'{label}: parameter "{name}" ({where}) is missing in {A}')
    for key in sorted(params_a.keys() & params_b.keys()):
        where, name = key
        (req_a, schema_a), (req_b, schema_b) = params_a[key], params_b[key]
        if req_a != req_b:
            out.append(f'{label}: parameter "{name}" ({where}): required is {req_a} in {A} but {req_b} in {B}')
        diff_schema(f'{label}: parameter "{name}" ({where}) schema', schema_a, schema_b, out)

    body_a, body_b = resolve(op_a.get("requestBody"), doc_a), resolve(op_b.get("requestBody"), doc_b)
    if (body_a is None) != (body_b is None):
        out.append(f"{label}: request body is missing in {B if body_a else A}")
    elif body_a is not None:
        if body_a.get("required", False) != body_b.get("required", False):
            out.append(f"{label}: request body required is {body_a.get('required', False)} in {A} but {body_b.get('required', False)} in {B}")
        schema_a, schema_b = json_schema(body_a.get("content"), doc_a), json_schema(body_b.get("content"), doc_b)
        if (schema_a is None) != (schema_b is None):
            out.append(f"{label}: request body schema is missing in {B if schema_a else A}")
        elif schema_a is not None:
            diff_schema(f"{label}: request body schema", schema_a, schema_b, out)

    codes_a, codes_b = set(op_a["responses"]), set(op_b["responses"])
    if "422" not in codes_a:
        codes_b.discard("422")
    for code in sorted(codes_a - codes_b):
        out.append(f"{label}: {code} response is missing in {B}")
    for code in sorted(codes_b - codes_a):
        out.append(f"{label}: {code} response is missing in {A}")
    for code in sorted(c for c in codes_a & codes_b if c.startswith("2")):
        schema_a = json_schema(resolve(op_a["responses"][code], doc_a).get("content"), doc_a)
        schema_b = json_schema(resolve(op_b["responses"][code], doc_b).get("content"), doc_b)
        if (schema_a is None) != (schema_b is None):
            out.append(f"{label}: {code} response body is missing in {B if schema_a else A}")
        elif schema_a is not None:
            diff_schema(f"{label}: {code} response schema", schema_a, schema_b, out)


def compare_contracts(contract, generated):
    """Return the differences between `openapi.yaml` (parsed) and the generated schema; empty means they match."""
    out = []
    prefix = urlparse(contract["servers"][0]["url"]).path.rstrip("/")
    ops_a, ops_b = operations(contract, prefix), operations(generated, "")
    paths_a, paths_b = {p for _, p in ops_a}, {p for _, p in ops_b}
    for path in sorted(paths_a - paths_b):
        out.append(f"{path}: path is missing in {B}")
    for path in sorted(paths_b - paths_a):
        out.append(f"{path}: path is missing in {A}")
    for method, path in sorted(ops_a.keys() - ops_b.keys()):
        if path in paths_b:
            out.append(f"{method} {path}: operation is missing in {B}")
    for method, path in sorted(ops_b.keys() - ops_a.keys()):
        if path in paths_a:
            out.append(f"{method} {path}: operation is missing in {A}")
    for key in sorted(ops_a.keys() & ops_b.keys()):
        (op_a, item_a), (op_b, item_b) = ops_a[key], ops_b[key]
        compare_operation(f"{key[0]} {key[1]}", op_a, item_a, contract, op_b, item_b, generated, out)
    return out


@pytest.fixture
def contract():
    return yaml.safe_load(CONTRACT_PATH.read_text(encoding="utf-8"))


@pytest.fixture
def generated(client):
    response = client.get("/openapi.json")
    assert response.status_code == 200
    return response.json()


def test_generated_schema_matches_openapi_yaml(contract, generated):
    differences = compare_contracts(contract, generated)
    assert not differences, "openapi.yaml and the generated schema differ:\n" + "\n".join(differences)


# ---- Mutation tests: each change is applied to a deep copy, to either side in turn ----

SIDES = ("contract", "generated")


def operation(spec, side, method, path):
    return spec["paths"][path if side == "contract" else "/api" + path][method]


def schema(spec, name):
    return spec["components"]["schemas"][name]


def rename_property(spec, name, old, new):
    s = schema(spec, name)
    s["properties"][new] = s["properties"].pop(old)
    if old in s.get("required", []):
        s["required"] = [new if r == old else r for r in s["required"]]


def remove_path(spec, side):
    del spec["paths"]["/review-events" if side == "contract" else "/api/review-events"]


def remove_put(spec, side):
    item = spec["paths"]["/entries/{id}" if side == "contract" else "/api/entries/{id}"]
    del item["put"]


def rename_path(spec, side):
    old, new = ("/review-queue", "/review-queues") if side == "contract" else ("/api/review-queue", "/api/review-queues")
    spec["paths"][new] = spec["paths"].pop(old)


def post_201_to_200(spec, side):
    responses = operation(spec, side, "post", "/entries")["responses"]
    responses["200"] = responses.pop("201")


def delete_204_to_200(spec, side):
    responses = operation(spec, side, "delete", "/entries/{id}")["responses"]
    responses["200"] = responses.pop("204")


def drop_404(spec, side):
    del operation(spec, side, "get", "/entries/{id}")["responses"]["404"]


def drop_201_body(spec, side):
    del operation(spec, side, "post", "/entries")["responses"]["201"]["content"]


def change_operation_id(spec, side):
    operation(spec, side, "get", "/review-queue")["operationId"] = "getQueue"


def request_body_optional(spec, side):
    operation(spec, side, "post", "/entries")["requestBody"]["required"] = False


def remove_request_field(spec, side):
    del schema(spec, "EntryInput")["properties"]["term"]


def rename_request_field(spec, side):
    rename_property(spec, "EntryInput", "term", "word")


def remove_response_field(spec, side):
    del schema(spec, "VocabularyEntry")["properties"]["interval_days"]


def rename_response_field(spec, side):
    rename_property(spec, "VocabularyEntry", "interval_days", "interval")


def remove_nested_field(spec, side):
    del schema(spec, "DailyActivity")["properties"]["count"]


def rename_nested_field(spec, side):
    rename_property(spec, "DailyActivity", "count", "total")


def meaning_not_required(spec, side):
    schema(spec, "VocabularyEntry")["required"].remove("meaning")


def term_not_required(spec, side):
    schema(spec, "EntryInput")["required"].remove("term")


def meaning_required_on_input(spec, side):
    schema(spec, "EntryInput")["required"].append("meaning")


def counter_is_string(spec, side):
    schema(spec, "VocabularyEntry")["properties"]["consecutive_remembered"]["type"] = "string"


def term_max_length_99(spec, side):
    schema(spec, "EntryInput")["properties"]["term"]["maxLength"] = 99


def drop_timezone(spec, side):
    operation(spec, side, "get", "/dashboard")["parameters"] = []


def timezone_required(spec, side):
    operation(spec, side, "get", "/dashboard")["parameters"][0]["required"] = True


def non_nullable_meaning(spec, side):
    meaning = schema(spec, "VocabularyEntry")["properties"]["meaning"]
    if side == "contract":
        meaning["type"] = "string"
    else:
        meaning.pop("anyOf")
        meaning["type"] = "string"


def drop_generated_422(spec, side):
    # A 422 the contract declares must exist in the generated schema.
    if side == "contract":
        operation(spec, side, "get", "/review-queue")["responses"]["422"] = {"description": "x"}
    else:
        del operation(spec, side, "get", "/entries")["responses"]["422"]


MUTATIONS = [
    ("path removed", remove_path, ["/api/review-events", "path is missing"]),
    ("method removed", remove_put, ["PUT /api/entries/{id}", "operation is missing"]),
    ("path renamed", rename_path, ["/api/review-queue", "/api/review-queues"]),
    ("POST 201 to 200", post_201_to_200, ["POST /api/entries", "201", "200"]),
    ("DELETE 204 to 200", delete_204_to_200, ["DELETE /api/entries/{id}", "204", "200"]),
    ("404 removed", drop_404, ["GET /api/entries/{id}", "404"]),
    ("2xx body removed", drop_201_body, ["POST /api/entries", "201 response body"]),
    ("operationId changed", change_operation_id, ["GET /api/review-queue", "operationId"]),
    ("request body optional", request_body_optional, ["POST /api/entries", "request body required"]),
    ("request field removed", remove_request_field, ['property "term"', "request body schema"]),
    ("request field renamed", rename_request_field, ['property "term"', 'property "word"']),
    ("response field removed", remove_response_field, ['property "interval_days"', "200 response schema"]),
    ("response field renamed", rename_response_field, ['property "interval_days"', 'property "interval"']),
    ("nested field removed", remove_nested_field, ['property "weekly_activity" > items: property "count" is missing']),
    ("nested field renamed", rename_nested_field, ['property "count"', 'property "total"']),
    ("response field no longer required", meaning_not_required, ['property "meaning" is required']),
    ("request field no longer required", term_not_required, ['property "term" is required']),
    ("request field newly required", meaning_required_on_input, ['property "meaning" is required']),
    ("field type changed", counter_is_string, ['property "consecutive_remembered"', '"type"']),
    ("field no longer nullable", non_nullable_meaning, ['property "meaning"', '"nullable"']),
    ("limit changed", term_max_length_99, ['property "term"', '"maxLength"', "99", "100"]),
    ("parameter removed", drop_timezone, ['parameter "timezone"', "GET /api/dashboard"]),
    ("parameter made required", timezone_required, ['parameter "timezone"', "required"]),
    ("declared 422 not generated", drop_generated_422, ["422 response is missing"]),
]


@pytest.mark.parametrize("side", SIDES)
@pytest.mark.parametrize("mutate, needles", [m[1:] for m in MUTATIONS], ids=[m[0] for m in MUTATIONS])
def test_a_real_difference_is_reported_by_name(mutate, needles, side, contract, generated):
    specs = {"contract": copy.deepcopy(contract), "generated": copy.deepcopy(generated)}
    mutate(specs[side], side)
    differences = compare_contracts(specs["contract"], specs["generated"])
    assert differences, "the change was not reported"
    text = "\n".join(differences)
    for needle in needles:
        assert needle in text, f"{needle!r} is not named in:\n{text}"


def test_renaming_a_component_alone_is_not_a_difference(contract, generated):
    # Compare resolved structure, not component names.
    renamed = copy.deepcopy(generated)
    renamed["components"]["schemas"]["Entry"] = renamed["components"]["schemas"].pop("VocabularyEntry")
    for item in renamed["paths"].values():
        for op in item.values():
            walk_refs(op, "#/components/schemas/VocabularyEntry", "#/components/schemas/Entry")
    assert compare_contracts(contract, renamed) == []


def walk_refs(node, old, new):
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "$ref" and value == old:
                node[key] = new
            else:
                walk_refs(value, old, new)
    elif isinstance(node, list):
        for value in node:
            walk_refs(value, old, new)


# ---- Ignored differences: the comparison reports nothing ----

def nullable_as_any_of(node):
    """Rewrite `type: [X, 'null']` as `anyOf: [{type: X}, {type: 'null'}]`, anywhere in the document."""
    if isinstance(node, dict):
        types = node.get("type")
        if isinstance(types, list) and "null" in types:
            non_null = [t for t in types if t != "null"][0]
            del node["type"]
            node["anyOf"] = [{"type": non_null}, {"type": "null"}]
        for value in node.values():
            nullable_as_any_of(value)
    elif isinstance(node, list):
        for value in node:
            nullable_as_any_of(value)


def any_of_as_nullable(node):
    """Rewrite `anyOf: [{type: X}, {type: 'null'}]` as `type: [X, 'null']`, anywhere in the document."""
    if isinstance(node, dict):
        branches = node.get("anyOf")
        if isinstance(branches, list) and len(branches) == 2 and {"type": "null"} in branches:
            other = [b for b in branches if b != {"type": "null"}][0]
            if "$ref" not in other:
                del node["anyOf"]
                node.update({**other, "type": [other["type"], "null"]})
        for value in node.values():
            any_of_as_nullable(value)
    elif isinstance(node, list):
        for value in node:
            any_of_as_nullable(value)


def reword_documentation(node):
    """Change every description, summary, title and example, and add them where they are missing."""
    if isinstance(node, dict):
        for key in ("description", "summary", "title", "example"):
            if key in node:
                node[key] = "changed"
        if "examples" in node:
            node["examples"] = {"changed": {"value": 1}}
        if "operationId" in node:
            node["description"] = "added"
            node["summary"] = "added"
        for value in node.values():
            reword_documentation(value)
    elif isinstance(node, list):
        for value in node:
            reword_documentation(value)


def add_422_to_get_entry(spec):
    spec["paths"]["/api/entries/{id}"]["get"]["responses"]["422"] = {
        "description": "Validation Error",
        "content": {"application/json": {"schema": {"type": "string"}}},
    }


def test_nullable_spelling_is_not_a_difference(contract, generated):
    as_any_of = copy.deepcopy(contract)
    nullable_as_any_of(as_any_of)
    assert as_any_of != contract
    assert compare_contracts(as_any_of, generated) == []

    as_type_list = copy.deepcopy(generated)
    any_of_as_nullable(as_type_list)
    assert as_type_list != generated
    assert compare_contracts(contract, as_type_list) == []


def test_extra_422_on_the_generated_side_is_not_a_difference(contract, generated):
    mutated = copy.deepcopy(generated)
    add_422_to_get_entry(mutated)
    assert "422" not in contract["paths"]["/entries/{id}"]["get"]["responses"]
    assert compare_contracts(contract, mutated) == []


def test_documentation_changes_are_not_a_difference(contract, generated):
    for side in ("contract", "generated"):
        specs = {"contract": copy.deepcopy(contract), "generated": copy.deepcopy(generated)}
        reword_documentation(specs[side])
        assert specs[side] != {"contract": contract, "generated": generated}[side]
        assert compare_contracts(specs["contract"], specs["generated"]) == [], side
    both = copy.deepcopy(contract), copy.deepcopy(generated)
    for spec in both:
        reword_documentation(spec)
    assert compare_contracts(*both) == []
