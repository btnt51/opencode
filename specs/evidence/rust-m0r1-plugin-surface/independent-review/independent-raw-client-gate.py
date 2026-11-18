import hashlib
import json
import re
import subprocess
from pathlib import Path

PIN = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
SOURCE = "packages/client/src/promise/generated/client.ts"
ROOT = Path(__file__).resolve().parent


def fail(case, detail):
    print(json.dumps({"status": "FAIL", "case": case, "detail": detail}))
    raise SystemExit(1)


def require(condition, case, detail):
    if not condition:
        fail(case, detail)


def digest(data):
    return {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}


source_read = subprocess.run(
    ["git", "show", PIN + ":" + SOURCE], capture_output=True
)
require(
    source_read.returncode == 0,
    "pinned-source-read",
    {"pin": PIN, "path": SOURCE, "exit_code": source_read.returncode},
)
source_bytes = source_read.stdout
candidate_bytes = (ROOT / "inventory-draft.json").read_bytes()
script_bytes = Path(__file__).read_bytes()
print(json.dumps({
    "inputs": {
        "script": digest(script_bytes),
        "candidate": digest(candidate_bytes),
        "source": {"pin": PIN, "path": SOURCE, **digest(source_bytes)},
    }
}))
source = source_bytes.decode()
candidate = json.loads(candidate_bytes)
require(candidate["baseline_commit"] == PIN, "candidate-pin", candidate["baseline_commit"])

pattern = re.compile(
    r"/\*[\s\S]*?\*/|//[^\n]*"
    r"""|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`"""
    r"|=>|[A-Za-z_$][\w$]*|[^\s]"
)
tokens = [
    (match.group(), match.start(), match.end())
    for match in pattern.finditer(source)
    if not match.group().startswith(("/*", "//"))
]
opening = {"(": ")", "[": "]", "{": "}", "<": ">"}
closing = set(opening.values())


def token_text(items):
    return source[items[0][1]:items[-1][2]] if items else ""


def paired(items, start, case):
    stack = []
    for index in range(start, len(items)):
        token = items[index][0]
        if token in opening:
            stack.append(opening[token])
        elif token in closing:
            require(
                bool(stack) and stack[-1] == token,
                "balanced-delimiters",
                {"case": case, "token": token, "offset": items[index][1]},
            )
            stack.pop()
            if not stack:
                return index
    fail("unclosed-delimiter", {"case": case, "offset": items[start][1]})


def fields(items, case):
    result = []
    start = 0
    stack = []
    for index, item in enumerate(items):
        token = item[0]
        if token in opening:
            stack.append(opening[token])
        elif token in closing:
            require(
                bool(stack) and stack[-1] == token,
                "field-delimiters",
                {"case": case, "offset": item[1], "token": token},
            )
            stack.pop()
        elif token == "," and not stack:
            require(index > start, "empty-interior-field", case)
            result.append(items[start:index])
            start = index + 1
    require(not stack, "unclosed-field", case)
    if start < len(items):
        result.append(items[start:])
    return result


def normalize(value):
    return re.sub(r"\s+", "", value)


make = source.find("export function make(")
require(make >= 0, "make-declaration", SOURCE)
roots = list(re.finditer(r"^  return \{$", source[make:], re.M))
require(len(roots) == 1, "public-return-object", len(roots))
brace_offset = make + roots[0].end() - 1
root_index = next(
    index for index, token in enumerate(tokens) if token[1] == brace_offset
)
root_end = paired(tokens, root_index, "public-return-object")
methods = {}


def walk(items, path):
    for field in fields(items, path):
        require(
            len(field) >= 3 and field[1][0] == ":"
            and re.fullmatch(r"[A-Za-z_$][\w$]*", field[0][0]),
            "public-field-form",
            {"path": path, "field": token_text(field)},
        )
        member = path + [field[0][0]]
        value = field[2:]
        if value[0][0] == "{":
            end = paired(value, 0, member)
            require(end == len(value) - 1, "object-field-tail", member)
            walk(value[1:end], member)
            continue
        if value[0][0] == "async":
            value = value[1:]
        require(value and value[0][0] == "(", "method-parameters", member)
        parameter_end = paired(value, 0, member)
        parameters = token_text(value[:parameter_end + 1])
        rest = value[parameter_end + 1:]
        require(bool(rest), "method-arrow-missing", member)
        annotation = None
        if rest[0][0] == ":":
            stack = []
            arrow = None
            for index, item in enumerate(rest[1:], 1):
                token = item[0]
                if token == "=>" and not stack:
                    arrow = index
                    break
                if token in opening:
                    stack.append(opening[token])
                elif token in closing:
                    require(
                        bool(stack) and stack[-1] == token,
                        "return-annotation-delimiters",
                        member,
                    )
                    stack.pop()
            require(arrow is not None, "owning-arrow-missing", member)
            annotation = token_text(rest[1:arrow])
            body = rest[arrow + 1:]
        else:
            require(rest[0][0] == "=>", "owning-arrow", member)
            body = rest[1:]
        require(bool(body), "empty-method-body", member)
        if annotation is not None:
            output = annotation
        else:
            calls = [
                index for index in range(len(body) - 1)
                if body[index][0] in ("request", "sse")
                and body[index + 1][0] == "<"
            ]
            require(len(calls) == 1, "inferred-return-call", member)
            call = calls[0]
            generic_end = paired(body, call + 1, member)
            require(
                generic_end + 1 < len(body)
                and body[generic_end + 1][0] == "(",
                "inferred-return-invocation",
                member,
            )
            result = token_text(body[call + 2:generic_end])
            wrapped = re.fullmatch(
                r"\{\s*readonly\s+data:\s*(\w+)\s*\}", result
            )
            if wrapped:
                require(
                    ".then(" in normalize(token_text(body))
                    and "value.data" in normalize(token_text(body)),
                    "data-wrapper-projection",
                    member,
                )
                result = wrapped[1]
            container = "AsyncIterable" if body[call][0] == "sse" else "Promise"
            output = container + "<" + result + ">"
        key = tuple(member)
        require(key not in methods, "duplicate-source-method", member)
        methods[key] = {
            "signature": parameters + " => " + output,
            "explicit_return": annotation is not None,
        }


walk(tokens[root_index + 1:root_end], [])
entities = {}
for entity in candidate["entities"]:
    path = tuple(entity["literal_path"])
    entities.setdefault(path, []).append(entity)

facades = [
    ["@opencode/plugin/tui", "Plugin", "Context", "client"],
    ["@opencode/plugin/tui/index", "Plugin", "Context", "client"],
    ["@opencode/plugin/tui/context", "Context", "client"],
    ["@opencode/plugin/tui/plugin", "Context", "client"],
]
checked = 0
replaced = []
for path, expected in methods.items():
    if path[0] == "event":
        replaced.append(list(path))
        continue
    for facade in facades:
        public_path = tuple(facade) + path
        matches = [
            entity
            for entity in entities.get(public_path, [])
            if entity["surface"] == "tui" and entity["kind"] == "callable"
        ]
        require(
            len(matches) == 1,
            "expected-public-method",
            {
                "path": list(public_path),
                "matching_callable_count": len(matches),
            },
        )
        actual = matches[0]
        require(
            normalize(actual["signature_or_type_identity"])
            == normalize(expected["signature"]),
            "public-method-signature",
            {
                "path": list(public_path),
                "expected": expected["signature"],
                "actual": actual["signature_or_type_identity"],
            },
        )
        checked += 1

print(json.dumps({
    "status": "PASS",
    "source_methods": len(methods),
    "explicit_return_methods": sum(
        item["explicit_return"] for item in methods.values()
    ),
    "compared_occurrences": checked,
    "wrapped_event_branch_requires_separate_review": replaced,
    "limits": "Raw-client declaration comparison only; no runtime qualification.",
}))
