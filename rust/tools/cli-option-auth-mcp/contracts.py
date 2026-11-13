"""Concrete preparation contracts; produces data only, never launches fixtures."""
import base64
import hashlib
import json
import tarfile
from pathlib import Path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def ref(path, data):
    return {"path": str(path), "bytes": len(data), "sha256": digest(data)}


def complete(documents, read, report, manifest):
    for path in ["specs/rust-m0r1-option-auth-mcp-implementation-amendment-v114.md", "specs/rust-m0r1-option-auth-mcp-implementation-amendment-v113.md", "specs/rust-m0r1-auth-residual-test-operation.md", "specs/rust-m0r1-mcp-auth-tester-brief.md", "specs/rust-m0r1-mcp-logout-tester-brief.md"]:
        read(Path(path))
    qualification_path = Path("specs/rust-m0r1-auth-v15-qualification.json")
    qualification_bytes = read(qualification_path)
    qualification = json.loads(qualification_bytes)
    if not qualification["accepted"] or qualification["report_sha256"] != "a61f52ea6270068dffd085060838cbccef87e511b27aab96ceaf55d3ad0cdf37":
        raise ValueError("auth qualification mismatch")
    rows = documents["case-plan.json"]["cases"]
    fixtures = documents["fixtures.json"]
    predicates = []
    recipes = []
    bindings = []
    # All derived files remain explicitly distinct from unchanged qualified files.
    account_projection = lambda profile, ids: [
        {"id": "owned-other", "name": "Other Auth", "connections": [{"type": "credential", "id": {"binding": profile + ".S_ID"}, "label": "Other Account", "method": "key"}]},
        {"id": "owned-auth", "name": "Owned Auth", "connections": [{"type": "credential", "id": {"binding": profile + "." + name + "_ID"}, "label": "Owned " + name, "method": "key"} for name in ids] + [{"type": "env", "name": "OWNED_AUTH_TOKEN"}]}]
    for index, row in enumerate(rows):
        case_id = row["id"]
        base = "/sandbox/cases/" + case_id
        row["cwd"] = base + "/cwd"
        row["reset_recipe_id"] = case_id + ".reset"
        row["predicate_ids"] = [case_id + ".literal", case_id + ".preservation", case_id + ".state", case_id + ".lifecycle"]
        row["fixture_id"] = case_id + ".fixtures"
        recipe = {"id": row["reset_recipe_id"], "fresh_root": base, "reject_existing_root": True, "copy_credential_storage": False, "profiles": [], "before_each_row": True,
            "cleanup": {"independent_stages": ["stop-owned-services", "stop-owned-endpoints", "close-callback-listeners", "reap-processes", "close-pipes-and-pty", "remove-owned-root", "observe-no-owned-listeners"], "continue_after_error": True}}
        owner = "login" if case_id.startswith("auth-login") else "logout" if case_id.startswith("auth-logout") else "switch"
        explicit = any(token == "--server" for token in row["argv"])
        selected = "private" if case_id.endswith("-standalone") else "U" if explicit else "V"
        row["selection_contract"] = {"selected_profile": selected, "other_profiles": [p for p in ["U", "V", "private"] if p != selected], "client_environment_profile": "private" if selected == "private" else "V", "evidence": "actual-endpoint-and-public-account-readbacks", "syntax_status": "capture_required"}
        if case_id.startswith("auth-"):
            original_files = next(f["files"] for f in fixtures["qualified_form_fixtures"] if f["id"] == ("qualified-F06" if case_id == "auth-login-answer-omitted" else "qualified-F01"))
            for slot, profile in enumerate(["U", "V", "private"]):
                root = base + "/" + profile
                port = 51000 + index * 4 + slot
                prefix = case_id + "." + profile
                config = root + "/config"
                overlay = {"OPENCODE_TEST_HOME": root + "/home", "XDG_CONFIG_HOME": root + "/xdg-config", "XDG_STATE_HOME": root + "/state", "XDG_DATA_HOME": root + "/data", "XDG_CACHE_HOME": root + "/cache", "OPENCODE_CONFIG_DIR": config, "TMPDIR": root + "/tmp", "TMP": root + "/tmp", "TEMP": root + "/tmp", "OWNED_AUTH_TOKEN": "owned-environment-token", "OPENCODE_DISABLE_AUTOUPDATE": "1", "OPENCODE_DISABLE_MODELS_FETCH": "1"}
                files = []
                for original in original_files:
                    old = base64.b64decode(original["bytes_base64"])
                    text = old.decode()
                    rules = []
                    for before, after in [("/sandbox/config", config), ("/sandbox/markers", root + "/markers"), ("49378", str(port + 1000))]:
                        count = text.count(before)
                        text = text.replace(before, after)
                        rules.append({"from": before, "to": after, "count": count})
                    if original["path"].endswith("/input.json"):
                        value = json.loads(text)
                        value["environment"] = True
                        text = json.dumps(value, indent=2) + "\n"
                        rules.append({"operation": "set-json-field", "pointer": "/environment", "value": True})
                    data = text.encode()
                    files.append({"path": original["path"].replace("/sandbox/config", config).replace("/sandbox/markers", root + "/markers"), "mode": original["mode"], "original_sha256": original["sha256"], "replacement_rules": rules, "sha256": digest(data), "bytes_base64": base64.b64encode(data).decode(), "qualification": "derived-not-unchanged-qualified"})
                service = {"hostname": "127.0.0.1", "port": port, "password": "auth-residual-test-password", "env": {"OWNED_AUTH_TOKEN": "owned-environment-token"}}
                service_bytes = (json.dumps(service, indent=2) + "\n").encode()
                files.append({"path": config + "/service-local.json", "mode": 384, "sha256": digest(service_bytes), "bytes_base64": base64.b64encode(service_bytes).decode(), "qualification": "declared-synthetic"})
                ops = [{"id": prefix + ".launch", "kind": "cli", "argv": ["service", "start"], "cwd": row["cwd"], "environment": overlay, "deadline_seconds": 150},
                    {"id": prefix + ".ready", "kind": "http", "method": "GET", "path": "/api/model/default", "expected_status": 200},
                    {"id": prefix + ".catalog", "kind": "http", "method": "GET", "path": "/api/integration", "expected_status": 200, "required_methods": [{"integration_id": "owned-auth", "type": "key"}, {"integration_id": "owned-other", "type": "key"}, {"integration_id": "owned-form", "type": "oauth", "id": "form"}]}]
                for name, integration, key, label in [("A", "owned-auth", "owned-key-a", "Owned A"), ("B", "owned-auth", "owned-key-b", "Owned B"), ("S", "owned-other", "owned-other-key", "Other Account")]:
                    ops += [{"id": prefix + ".seed-" + name, "kind": "http", "method": "POST", "path": "/api/integration/" + integration + "/connect/key", "body": {"key": key, "label": label}, "expected_status": 204},
                        {"id": prefix + ".read-after-" + name, "kind": "http", "method": "GET", "path": "/api/integration/" + integration, "expected_status": 200}]
                    bindings.append({"name": prefix + "." + name + "_ID", "type": "credential_id", "producer_operation": prefix + ".seed-" + name, "readback_operation": prefix + ".read-after-" + name, "selector": {"integration_id": integration, "type": "credential", "method": "key", "label": label, "membership": "sole-new-id"}, "constraints": ["nonempty", "distinct-from-existing", "stable-after-binding", "distinct-from-all-other-profile-credential-bindings"], "failure": "setup-failure-on-missing-or-ambiguous"})
                ops += [{"id": prefix + ".activate-A", "kind": "http", "method": "POST", "path_template": ["/api/credential/", {"binding": prefix + ".A_ID", "encoding": "path-segment"}, "/activate"], "expected_status": 204},
                    {"id": prefix + ".baseline", "kind": "http", "method": "GET", "path": "/api/integration", "expected_status": 200, "authenticated_projection": account_projection(prefix, ["A", "B"])}]
                recipe["profiles"].append({"id": profile, "root": root, "endpoint": "http://127.0.0.1:" + str(port), "plugin_port": port + 1000, "environment": overlay, "preserve_HOME": True, "files": files, "operations": ops,
                    "http_defaults": {"authentication": {"type": "basic", "username": "opencode", "password": "auth-residual-test-password"}, "query": {"location[directory]": row["cwd"]}, "encode_query": "urlencode", "deadline_seconds": 10, "require_location_equality": True},
                    "private_transition": {"before_private_cli": ["public-service-stop", "verify-seed-service-stopped"], "operation": "genuine-standalone-shared-dataset", "after_private_cli": ["launch-readback-service", "public-readback"]} if profile == "private" else None})
            selected_prefix = case_id + "." + selected
            row["argv"] = [{"binding": selected_prefix + "." + token} if token in ["A_ID", "B_ID"] else token.replace("http://127.0.0.1:49375", recipe["profiles"][0]["endpoint"]).replace("http://127.0.0.1:49377", recipe["profiles"][0]["endpoint"]).replace("http://127.0.0.1:49379", "http://127.0.0.1:" + str(51000 + index * 4 + 3)) for token in row["argv"]]
            explicit = any(isinstance(token, str) and token == "--server" for token in row["argv"])
            row["environment_overlay"] = {**next(p["environment"] for p in recipe["profiles"] if p["id"] == ("private" if selected == "private" else "V")), **({"OPENCODE_PASSWORD": "wrong-owned-password" if case_id.endswith("unauthorized") else "auth-residual-test-password", "OPENCODE_SERVER_PASSWORD": "auth-residual-test-password"} if explicit else {})}
            row["environment_unset"] = [] if explicit else ["OPENCODE_PASSWORD", "OPENCODE_SERVER_PASSWORD"]
            recipe["refused_endpoint"] = {"port": 51000 + index * 4 + 3, "precondition": "reserve-then-release-owned-port-and-observe-no-listener"}
            state = {"kind": "selected-auth", "baseline": account_projection(selected_prefix, ["A", "B"]), "unselected": {p: account_projection(case_id + "." + p, ["A", "B"]) for p in ["U", "V", "private"] if p != selected},
                "on_admitted_success": {"login": {"integration_id": "owned-form", "new_credential": {"membership": "sole-new-id", "method": "oauth"}, "preserve_owned_auth": True}, "logout": {"integration_id": "owned-auth", "connection_order": ["B", "env"], "removed": {"binding": selected_prefix + ".A_ID"}}, "switch": {"integration_id": "owned-auth", "connection_order": ["B", "A", "env"], "activated": {"binding": selected_prefix + ".B_ID"}}}[owner], "on_rejection": "entire-baseline-unchanged", "sentinel": {"binding": selected_prefix + ".S_ID"}}
            if "answer-" in case_id:
                value = "base" if case_id.endswith("omitted") else "a=b" if case_id.endswith("single") else "last" if case_id.endswith("repeated") else "c099" if case_id.endswith("100") else None
                state["form"] = {"marker_path": base + "/" + selected + "/markers/form-answer.json", "on_admitted_success": {"v": value} if value is not None else None, "rejection_cases": ["empty", "missing", "101", "malformed"], "rejection_preserves_accounts": True, "hidden_default_fixture": "qualified-F06" if case_id.endswith("omitted") else None}
        else:
            config = {"sentinel": {"owned": "preserve"}, "mcp": {"servers": {"unrelated": {"type": "remote", "url": "http://127.0.0.1:59999/unrelated", "disabled": True}}}}
            recipe["config_baselines"] = [{"path": base + "/cwd/opencode.json", "json": config}, {"path": base + "/config/opencode.json", "json": config}]
            row["environment_overlay"] = {"OPENCODE_CONFIG_DIR": base + "/config", "OPENCODE_TEST_HOME": base + "/home", "XDG_STATE_HOME": base + "/state", "XDG_DATA_HOME": base + "/data", "XDG_CACHE_HOME": base + "/cache", "XDG_CONFIG_HOME": base + "/xdg-config", "TMPDIR": base + "/tmp", "TMP": base + "/tmp", "TEMP": base + "/tmp", "OPENCODE_DISABLE_AUTOUPDATE": "1", "OPENCODE_DISABLE_MODELS_FETCH": "1"}
            state = {"kind": "mcp-config", "name": "owned", "on_rejection": "all-config-bytes-unchanged", "preserve": ["sentinel", "mcp.servers.unrelated"], "command_storage": "exact-argv-tokens-after-double-dash-no-execution", "destination_on_admission": base + ("/config/opencode.json" if case_id == "mcp-add-global-true" else "/cwd/opencode.json")}
            if case_id.startswith("mcp-add"):
                argv = row["argv"]
                def values(flag):
                    return [argv[i + 1] for i, token in enumerate(argv[:-1]) if token == flag]
                state["expected_server_on_admitted_success"] = {"type": "local", "command": argv[argv.index("--") + 1:]} if "--" in argv else {"type": "remote", "url": next(iter(values("--url")), None)}
                for flag, field in [("--header", "headers"), ("--env", "environment")]:
                    pairs = values(flag)
                    if pairs and all("=" in pair for pair in pairs):
                        state["expected_server_on_admitted_success"][field] = dict(pair.split("=", 1) for pair in pairs)
                state["false_negated_destination_requires_admission"] = case_id.endswith(("global-false", "global-negated"))
            else:
                recipe["oauth"] = oauth_recipe(base, case_id, 57000 + index)
                state = {"kind": "mcp-oauth", "config_bytes_unchanged": True, "integration_binding": case_id + ".MCP_INTEGRATION", "credential_binding": case_id + ".MCP_CREDENTIAL", "before": "one-oauth-credential" if "logout" in case_id else "no-credential", "on_admitted_success": "connections-empty" if "logout" in case_id else "sole-new-oauth-credential", "on_rejection": "baseline-unchanged", "unrelated_connections_unchanged": True}
                bindings += recipe["oauth"]["bindings"]
                recipe["config_baselines"][0]["json"]["mcp"]["servers"].update(recipe["oauth"]["configuration"]["mcp"]["servers"])
        for baseline in recipe.get("config_baselines", []):
            content = (json.dumps(baseline["json"], indent=2) + "\n").encode()
            baseline.update({"mode": 384, "bytes_base64": base64.b64encode(content).decode(), "sha256": digest(content)})
        recipe["environment_policy"] = {"preserve_HOME": True, "clear_unrelated_credentials_and_service_overrides": True, "launch_environment": "independent-clean-environment-plus-declared-overlay", "dynamic_values": "typed-bindings-only"}
        recipe["limits_seconds"] = {"cli": 30, "service_start": 150, "service_stop": 90, "http_total": 10, "post_stop": 10, "oauth_url": 90, "oauth_callback": 15}
        for suffix, contract in [("literal", {"argv": row["argv"], "cwd": row["cwd"], "environment_overlay": row["environment_overlay"], "binding_resolution": "typed-only-record-original-source-and-fully-resolved-argv"}), ("preservation", {"files": "all-declared-unrelated-path-bytes", "accounts": "full-unselected-projections-and-sentinel", "no_undeclared_mutations": True}), ("state", state), ("lifecycle", recipe["cleanup"])]:
            predicates.append({"id": case_id + "." + suffix, "contract": contract, "outcome_status": "capture_required"})
        recipes.append(recipe)
    fixtures["reset_recipes"] = recipes
    fixtures["typed_bindings"] = bindings
    fixtures["runtime_fixture_status"] = "frozen-recipes-pending-root-normative-source"
    fixtures["unresolved"] = []
    documents["predicate-contracts.json"]["predicates"] = predicates
    documents["observation-schema.json"] = observation_schema()
    for binding in documents["reuse-bindings.json"]["bindings"]:
        case = next(c for c in report["cases"] if c["id"] == binding["id"])
        binding["qualification"] = {"source": ref(qualification_path, qualification_bytes), "accepted": True, "report_sha256": qualification["report_sha256"], "scope": qualification["scope"]}
        binding["original_environment"] = {"case_overlay": case.get("environment_overlay"), "step_overlay": binding["environment_overlay"], "inherited_values": None, "inherited_names": report["isolation"].get("environment_names")}
        binding["account_observations"] = [{"pointer": "/cases/" + str(report["cases"].index(case)) + "/operations/" + str(i), "method": op.get("method"), "path": op.get("path"), "status": op["result"].get("status"), "body_base64": op["result"].get("body_base64")} for i, op in enumerate(case["operations"]) if op.get("kind") == "http" and op.get("path", "").startswith("/api/integration/owned-form?")]
        binding["eligible_row"] = "auth-login-answer-" + {"F01": "single", "F06": "omitted", "F08": "repeated", "F09": "malformed"}[binding["id"]]
        binding["unresolved"] = ["Root normative eligibility and original inherited environment/cwd schema discrimination"]
    cli_path = Path("specs/rust-m0r1-cli-qualification.json")
    cli_bytes = read(cli_path)
    cli = json.loads(cli_bytes)
    for index, owner in [(41, "auth"), (42, "logout")]:
        case = cli["capture_observation"]["cases"][index]
        documents["reuse-bindings.json"]["bindings"].append({"id": case["id"], "status": "candidate_not_accepted", "qualification": {"source": ref(cli_path, cli_bytes), "status": cli["status"], "capture_case_qualification": case["qualification"]}, "pointer": "/capture_observation/cases/" + str(index), "argv": case["argv"], "cwd": None, "environment_overlay": None, "eligible_row": "mcp-" + owner + "-name-omitted", "purpose": "required-positional-name-omission-only", "result_descriptor": {"kind": "legacy-process-descriptor", **{key: case[key] for key in ["exit_code", "signal", "timed_out", "output_limited"]}}, "stream_descriptors": {stream: {"bytes": len(base64.b64decode(case[stream + "_base64"])), "sha256": digest(base64.b64decode(case[stream + "_base64"]))} for stream in ["stdout", "stderr"]}, "unresolved": ["Root normative eligibility and original inherited environment/cwd schema discrimination"]})
    reconcile_mcp(documents, read)
    apply_approved_reuse(documents)
    finish_contracts(documents, read)
    documents["input-manifest.json"]["unresolved"] = [{"id": "root-normative-source", "requirements": ["OPTC01", "OPTC05", "OPTC06"], "detail": "Root must independently curate/hash-bind normative anchors including exact eligible reuse purposes; candidates never establish their own acceptance."}]
    documents["input-manifest.json"]["version"] = "1.1.4"


def oauth_recipe(base, case_id, port):
    origin = "http://127.0.0.1:" + str(port)
    return {"origin": origin, "configuration": {"mcp": {"servers": {"owned": {"type": "remote", "url": origin + "/mcp", "disabled": True, "oauth": {"client_id": "MCPAUTH_CLIENT", "auth_server_metadata_url": origin + "/metadata"}}}}},
        "service": {"hostname": "127.0.0.1", "password": "auth-residual-test-password", "port": port + 1000},
        "routes": [{"path": "/metadata", "status": 200, "json": {"issuer": origin, "authorization_endpoint": origin + "/authorize", "token_endpoint": origin + "/token", "response_types_supported": ["code"], "grant_types_supported": ["authorization_code"], "token_endpoint_auth_methods_supported": ["none"], "code_challenge_methods_supported": ["S256"]}},
            {"path": "/mcp", "method": "POST", "status": 401, "headers": {"WWW-Authenticate": "Bearer"}, "retain_initialize": True},
            {"path": "/authorize", "method": "GET", "status": 302, "validate": ["client_id=MCPAUTH_CLIENT", "response_type=code", "nonempty-state", "owned-loopback-redirect-uri", "S256-challenge"], "redirect_query": {"state": {"binding": "request.state"}, "code": "owned-fixture-code"}},
            {"path": "/token", "method": "POST", "status": 200, "validate": ["grant_type=authorization_code", "code=owned-fixture-code", "client_id=MCPAUTH_CLIENT", "same-redirect-uri", "sha256-verifier-matches-challenge"], "json": {"access_token": "owned-synthetic-access", "token_type": "Bearer"}}],
        "public_operations": [{"id": case_id + ".mcp-list", "method": "GET", "path": "/api/mcp"}, {"id": case_id + ".integration-read", "method": "GET", "path_template": ["/api/integration/", {"binding": case_id + ".MCP_INTEGRATION", "encoding": "path-segment"}]}],
        "bindings": [{"name": case_id + ".MCP_INTEGRATION", "type": "integration_id", "readback_operation": case_id + ".mcp-list", "selector": {"name": "owned", "field": "integrationID", "membership": "sole-match"}}, {"name": case_id + ".MCP_CREDENTIAL", "type": "credential_id", "producer_operation": case_id + ".genuine-oauth", "readback_operation": case_id + ".integration-read", "selector": {"type": "credential", "method": "oauth", "membership": "sole-new-id"}, "constraints": ["nonempty", "stable-after-restart"]}],
        "setup": ["start-owned-endpoint", "configure-disabled-remote", "start-owned-service", "activate-integration-catalog", "bind-integration-from-api-mcp"] + (["genuine-oauth-accept", "bind-sole-new-credential", "restart-service", "verify-same-credential"] if "logout" in case_id else []),
        "http_defaults": {"authentication": "Basic opencode:auth-residual-test-password", "query": {"location[directory]": base + "/cwd"}, "encode_query": "urlencode"},
        "browser": "controller-owned-loopback-http-only", "callback": {"accept_status": 200, "owned_loopback_only": True}, "privacy": "transcript-method-path-status-validation-booleans-only-no-code-token-verifier", "cleanup": ["public-service-stop", "callback-listener-closed", "endpoint-stop", "reap-all-owned-processes"]}


def observation_schema():
    string = {"type": "string"}
    boolean = {"type": "boolean"}
    integer = {"type": "integer"}
    def obj(properties):
        return {"type": "object", "required": list(properties), "properties": properties, "additionalProperties": False}
    def arr(items):
        return {"type": "array", "items": items}
    nullable_string = {"type": ["string", "null"]}
    clock = obj({"started_monotonic_ns": integer, "finished_monotonic_ns": integer, "deadline_seconds": {"type": "number"}, "elapsed_ms": {"type": "number"}})
    process = obj({"pid": {"type": ["integer", "null"]}, "start_identity": nullable_string, "reaped": boolean, "fallback_attempted": boolean, "exit_code": {"type": ["integer", "null"]}, "signal": nullable_string, "timed_out": boolean, "output_limited": boolean, "read_error": nullable_string, "clock": clock})
    file = obj({"path": string, "exists": boolean, "mode": {"type": ["integer", "null"]}, "bytes_base64": nullable_string, "sha256": nullable_string})
    connection = {"oneOf": [obj({"type": {"const": "credential"}, "id": string, "label": string, "method": string}), obj({"type": {"const": "env"}, "name": string})]}
    account = obj({"id": string, "name": string, "connections": arr(connection)})
    state = obj({"files": arr(file), "accounts": arr(account), "location_directory": string})
    http = obj({"operation_id": string, "method": string, "url": string, "status": {"type": ["integer", "null"]}, "headers": arr(arr(string)), "body_base64": string, "complete": boolean, "read_error": nullable_string, "clock": clock})
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", "id": "observation-v1", "status": "frozen-input-schema", **obj({"case_id": string, "argv": arr(string), "cwd": string, "environment_overlay": {"type": "object", "additionalProperties": string}, "result": obj({"process": process, "stdout_base64": string, "stderr_sha256": string, "stderr_bytes": integer}), "before": state, "after": state, "unselected_before": arr(state), "unselected_after": arr(state), "selection": obj({"endpoint_id": string, "evidence": arr(string)}), "bindings": arr(obj({"name": string, "type": string, "value": string, "source_operation_id": string, "source_observation_pointer": string})), "support_operations": arr(obj({"operation_id": string, "argv": arr(string), "process": process})), "http_operations": arr(http), "clock": clock, "cleanup": obj({"owned_processes_absent": boolean, "owned_root_absent": boolean, "callback_listeners_closed": boolean, "endpoint_listeners_closed": boolean, "stages": arr(obj({"name": string, "attempted": boolean, "success": boolean, "error": nullable_string, "clock": clock}))})})}


def reconcile_mcp(documents, read):
    import io
    members = {
        "add": "m0r1-mcp-add-v101-r1/observations/test_mcp_add_McpAddTests_test_mcp_add_public_contract-evidence.json",
        "auth": "m0r1-mcp-auth-v104-r1/observations/mcp-auth-test_accept_persist-818347-1794381727956070137.json",
        "logout": "observations/mcp-auth-test_accept_persist-830286-1794384896647777455.json",
    }
    candidates = documents["reuse-bindings.json"]["bindings"]
    for owner, member in members.items():
        path = Path("specs/rust-m0r1-mcp-" + owner + "-qualification.json")
        qualified_bytes = read(path)
        qualification = json.loads(qualified_bytes)
        archive_path = Path("specs/evidence/rust-m0r1-mcp-" + owner + "/public-observations.tar.gz")
        archive_bytes = read(archive_path)
        if digest(archive_bytes) != qualification["archive_sha256"]:
            raise ValueError("MCP qualification archive hash mismatch")
        with tarfile.open(fileobj=io.BytesIO(archive_bytes)) as archive:
            data = archive.extractfile(member).read()
        evidence = json.loads(data)
        entries = evidence["invocations"] if owner == "add" else evidence["commands"]
        for index, entry in enumerate(entries):
            argv = entry["argv"]
            if "mcp" not in argv:
                continue
            local = argv[argv.index("mcp"):]
            if local[1] != owner:
                continue
            candidates.append({"id": "qualified-mcp-" + owner + "-" + str(index), "status": "candidate_not_accepted", "qualification": {"source": ref(path, qualified_bytes), "accepted": qualification["accepted"], "scope": qualification["handler_reference"]},
                "archive": ref(archive_path, archive_bytes), "member": {"path": member, "bytes": len(data), "sha256": digest(data)}, "pointer": "/" + ("invocations" if owner == "add" else "commands") + "/" + str(index),
                "argv": local, "original_launcher_argv": argv[:argv.index("mcp")], "cwd": entry.get("cwd"), "environment_overlay": entry.get("environment"),
                "purpose": entry.get("label", entry.get("name")), "result_descriptor": {"kind": "legacy-process-descriptor", "exit_code": entry.get("exit_code"), "signal": entry.get("signal"), "timed_out": entry.get("timed_out", entry.get("timeout")), "stderr_sha256": entry.get("stderr_sha256")},
                "state_evidence": {key: {"pointer": "/" + key, "canonical_sha256": digest(json.dumps(evidence[key], sort_keys=True, separators=(",", ":")).encode())} for key in ["config_snapshots", "readbacks", "mcp_logout"] if key in evidence},
                "unresolved": ["exact prospective literal/reset match and Root normative eligibility"]})
            if (owner, index) in [("auth", 8), ("logout", 14)]:
                candidates[-1]["result_descriptor"] = {"kind": "legacy-mcp-managed-command", **{key: entry[key] for key in ["exit_code", "duration_seconds", "fallback_termination", "reaped", "signal", "timed_out", "termination", "stdout_sha256", "stderr_sha256"] if key in entry}}
                candidates[-1]["qualification_observation_pointer"] = "/cases/0/auth" if owner == "auth" else "/cases/first"
                candidates[-1]["purpose"] = "genuine-owned-oauth-auth-success-and-persistence" if owner == "auth" else "first-owned-oauth-logout-removal-and-durable-absence"
    masks = []
    for row in documents["case-plan.json"]["cases"]:
        comparisons = []
        for candidate in candidates:
            argv = candidate.get("argv")
            eligible = candidate.get("eligible_row") == row["id"]
            same_owner = argv and len(argv) > 1 and row["id"].startswith("mcp-" + argv[1]) and argv[0] == "mcp"
            if not eligible and not same_owner:
                continue
            differences = []
            if argv != row["argv"]:
                differences.append("literal argv differs")
            if candidate.get("cwd") is None:
                differences.append("legacy cwd unknown; schema-discriminated descriptor only")
            elif candidate["cwd"] != row["cwd"]:
                differences.append("cwd differs from independently reset prospective dataset")
            if candidate.get("environment_overlay") is None:
                differences.append("legacy environment unknown; schema-discriminated descriptor only")
            elif candidate["environment_overlay"] != row["environment_overlay"]:
                differences.append("environment differs from independently reset prospective dataset")
            differences.append("prospective reset/state preservation obligations require declared fresh baseline")
            comparisons.append({"candidate_id": candidate["id"], "eligible_purpose_only": candidate.get("purpose"), "disposition": "execute", "reasons": differences})
        masks.append({"case_id": row["id"], "disposition": "execute", "candidate_comparisons": comparisons, "reason": "No identical qualified literal/environment/cwd/reset-purpose join" if comparisons else "No accepted evidence for this exact prospective parameter purpose"})
    documents["execution-mask.json"]["rows"] = masks


def apply_approved_reuse(documents):
    approved = {
        "auth-login-answer-single": "F01",
        "auth-login-answer-omitted": "F06",
        "auth-login-answer-repeated": "F08",
        "auth-login-answer-malformed": "F09",
        "mcp-auth-name-omitted": "mcp-auth-missing-name",
        "mcp-logout-name-omitted": "mcp-logout-missing-name",
        "mcp-auth-name-valid": "qualified-mcp-auth-8",
        "mcp-logout-name-valid": "qualified-mcp-logout-14",
    }
    candidates = documents["reuse-bindings.json"]["bindings"]
    historical_predicates = []
    legacy_fixtures = []
    for row in documents["case-plan.json"]["cases"]:
        candidate_id = approved.get(row["id"])
        if candidate_id is None:
            continue
        candidate = next(binding for binding in candidates if binding["id"] == candidate_id)
        managed_success = candidate_id in ["qualified-mcp-auth-8", "qualified-mcp-logout-14"]
        context_schema = "qualified-form-process-step" if candidate_id.startswith("F") else "legacy-mcp-managed-command" if managed_success else "legacy-cli-parser-process-descriptor"
        candidate.update({"status": "accepted_reuse", "new_u_execution_claimed": False, "new_execution_claimed": False,
            "eligible_row": row["id"], "unresolved": [], "approval": {"source_path": "specs/rust-m0r1-option-auth-mcp-implementation-amendment-v114.md", "scope": "exact historical qualified observation and purpose only; independent normative anchors remain Root-owned"}})
        row.update({"disposition": "accepted_reuse", "reuse_binding_id": candidate_id, "new_u_execution_claimed": False,
            "new_execution_claimed": False, "argv": candidate["argv"], "cwd": candidate.get("cwd"),
            "environment_overlay": candidate.get("environment_overlay"), "environment_unset": None,
            "original_context_schema": context_schema,
            "fixture_id": "qualified-" + candidate_id if candidate_id.startswith("F") or managed_success else "legacy-cli-parser-" + candidate_id,
            "reset_recipe_id": None, "reset_policy": "historical-observation-no-new-execution",
            "selection_contract": {"kind": "historical-qualified-purpose-only", "new_u_v_private_selection_claimed": False},
            "outcome_status": "qualified_historical_observation", "observation_schema": context_schema, "predicate_ids": [row["id"] + ".historical-purpose"]})
        historical_predicates.append({"id": row["id"] + ".historical-purpose", "contract": {"reuse_binding_id": candidate_id,
            "purpose": candidate["purpose"], "qualification": candidate["qualification"], "pointer": candidate["pointer"],
            "result_descriptor": candidate["result_descriptor"], "marker": candidate.get("marker"),
            "account_observations": candidate.get("account_observations"), "context_schema": row["original_context_schema"],
            "new_execution_claimed": False}, "outcome_status": "qualified_historical_observation"})
        if not candidate_id.startswith("F"):
            legacy_fixtures.append({"id": row["fixture_id"], "kind": "legacy-managed-context-descriptor" if managed_success else "legacy-parser-context-descriptor", "qualification_source": candidate["qualification"]["source"], "observation_pointer": candidate["pointer"], "cwd": candidate.get("cwd"), "environment_overlay": candidate.get("environment_overlay"), "new_execution_claimed": False})
    legacy_schema = {"type": "object", "required": ["argv", "cwd", "environment_overlay", "result_descriptor"], "properties": {
        "argv": {"type": "array", "items": {"type": "string"}}, "cwd": {"type": ["string", "null"]},
        "environment_overlay": {"type": ["object", "null"], "additionalProperties": {"type": "string"}},
        "result_descriptor": {"type": "object", "required": ["kind", "exit_code", "signal", "timed_out", "output_limited"], "properties": {
            "kind": {"type": "string"}, "exit_code": {"type": ["integer", "null"]}, "signal": {"type": ["string", "null"]},
            "timed_out": {"type": "boolean"}, "output_limited": {"type": "boolean"}}}}}
    documents["observation-schema.json"]["$defs"] = {"qualified-form-process-step": legacy_schema, "legacy-cli-parser-process-descriptor": legacy_schema}
    documents["observation-schema.json"]["$defs"]["legacy-mcp-managed-command"] = {"type": "object", "required": ["argv", "cwd", "environment_overlay", "result_descriptor"], "properties": {
        "argv": {"type": "array", "items": {"type": "string"}}, "cwd": {"type": ["string", "null"]}, "environment_overlay": {"type": ["object", "null"]},
        "result_descriptor": {"type": "object", "required": ["kind", "exit_code", "duration_seconds", "fallback_termination", "reaped", "signal", "timed_out"], "properties": {
            "kind": {"const": "legacy-mcp-managed-command"}, "exit_code": {"type": "integer"}, "duration_seconds": {"type": "number"}, "fallback_termination": {"type": "boolean"}, "reaped": {"type": "boolean"}, "signal": {"type": ["string", "null"]}, "timed_out": {"type": "boolean"}, "stdout_sha256": {"type": "string"}, "stderr_sha256": {"type": "string"}, "stdout": {"type": "object"}, "stderr": {"type": "object"}}}}}
    fixtures = documents["fixtures.json"]
    fixtures["legacy_contexts"] = legacy_fixtures
    fixtures["reset_recipes"] = [recipe for recipe in fixtures["reset_recipes"] if recipe["id"].removesuffix(".reset") not in approved]
    fixtures["typed_bindings"] = [binding for binding in fixtures["typed_bindings"] if not any(binding["name"].startswith(case_id + ".") for case_id in approved)]
    documents["predicate-contracts.json"]["predicates"] = [predicate for predicate in documents["predicate-contracts.json"]["predicates"] if not any(predicate["id"].startswith(case_id + ".") for case_id in approved)] + historical_predicates
    for mask in documents["execution-mask.json"]["rows"]:
        if mask["case_id"] not in approved:
            continue
        mask.update({"disposition": "accepted_reuse", "reuse_binding_id": approved[mask["case_id"]], "reason": "Approved exact historical qualification/purpose; prospective cwd/environment does not require rerun", "new_u_execution_claimed": False, "new_execution_claimed": False, "candidate_comparisons": []})
    documents["reuse-bindings.json"]["accepted_reuse_count"] = 8
    documents["input-manifest.json"].update({"execute_count": 72, "accepted_reuse_count": 8})
    if len(fixtures["reset_recipes"]) != 72 or sum(row["disposition"] == "accepted_reuse" for row in documents["case-plan.json"]["cases"]) != 8:
        raise ValueError("v1.1.4 requires 72 execute resets and 8 historical reuse rows")


def finish_contracts(documents, read):
    anchors_path = Path("rust/target/qualification/m0r1-option-auth-mcp-preparation-v110/root-reuse-source-anchors-v2.json")
    anchors_bytes = read(anchors_path)
    anchors = json.loads(anchors_bytes)
    by_id = {item["binding_id"]: item for item in anchors["reuse_contracts"]}
    by_case = {item["case_id"]: item for item in anchors["reuse_contracts"]}
    for binding in documents["reuse-bindings.json"]["bindings"]:
        witness = by_id.get(binding["id"], by_case.get(binding.get("eligible_row")))
        if witness is None:
            continue
        by_id[binding["id"]] = witness
        binding["source_witness"] = witness
        binding["source_witness_ref"] = ref(anchors_path, anchors_bytes)
        if binding["id"] in ["qualified-mcp-auth-8", "qualified-mcp-logout-14"]:
            binding.update({"argv": witness["argv"], "cwd": witness["cwd"], "environment_overlay": witness["environment"], "full_argv": witness["full_argv"], "runtime_prefix": witness["runtime_prefix"], "qualification_observation_pointer": witness["qualification_pointer"], "purpose": witness["purpose"], "new_endpoint_execution_claimed": False})
            binding["result_descriptor"] = {"kind": "legacy-mcp-managed-command", **witness["result"]}
            binding["stream_descriptors"] = {name: {"sha256": witness["result"][name + "_sha256"]} for name in ["stdout", "stderr"]}
            row = next(item for item in documents["case-plan.json"]["cases"] if item["id"] == witness["case_id"])
            row.update({"argv": witness["argv"], "cwd": witness["cwd"], "environment_overlay": witness["environment"], "full_argv": witness["full_argv"], "runtime_prefix": witness["runtime_prefix"], "new_endpoint_execution_claimed": False})
            context = next(item for item in documents["fixtures.json"]["legacy_contexts"] if item["id"] == row["fixture_id"])
            context.update({"cwd": witness["cwd"], "environment_overlay": witness["environment"], "schema": witness["schema"], "new_endpoint_execution_claimed": False})
        else:
            binding["stream_descriptors"] = {name: witness["result"][name] for name in ["stdout", "stderr"] if name in witness["result"]}
        if "marker" in witness:
            binding["marker_snapshots"] = witness["marker"]
            binding["account_observations"] = witness["account_observations"]
            binding["credential_method"] = "oauth"
            binding["cli_method_id"] = "form"
        if "qualification_judgment" in witness:
            binding["qualification_judgment"] = witness["qualification_judgment"]
    rows = documents["case-plan.json"]["cases"]
    for predicate in documents["predicate-contracts.json"]["predicates"]:
        binding_id = predicate["contract"].get("reuse_binding_id")
        if binding_id in by_id:
            predicate["contract"]["source_witness"] = by_id[binding_id]
            if binding_id in ["qualified-mcp-auth-8", "qualified-mcp-logout-14"]:
                predicate["contract"]["result_descriptor"] = {"kind": "legacy-mcp-managed-command", **by_id[binding_id]["result"]}
                predicate["contract"]["purpose"] = by_id[binding_id]["purpose"]
                predicate["contract"]["new_endpoint_execution_claimed"] = False
    fixtures = documents["fixtures.json"]
    for recipe in fixtures["reset_recipes"]:
        case_id = recipe["id"].removesuffix(".reset")
        row = next(item for item in rows if item["id"] == case_id)
        if case_id.startswith("mcp-add-"):
            row["selection_contract"] = {"kind": "local-configuration-write", "managed_service_used": False, "destination_on_admission": next(p["contract"]["destination_on_admission"] for p in documents["predicate-contracts.json"]["predicates"] if p["id"] == case_id + ".state"), "false_negated_admission": "capture_required"}
            continue
        if not case_id.startswith("mcp-"):
            continue
        oauth = recipe["oauth"]
        endpoint = "http://127.0.0.1:" + str(oauth["service"]["port"])
        defaults = {"base_url": endpoint, "authentication": {"type": "basic", "username": "opencode", "password": oauth["service"]["password"]}, "query": {"location[directory]": row["cwd"]}, "encode_query": "urlencode", "deadline_seconds": 10, "require_location_equality": True}
        row["selection_contract"] = {"kind": "owned-managed-mcp-service", "selected_profile": "owned-mcp", "endpoint": endpoint, "client_environment_profile": "owned-mcp", "evidence": [case_id + ".ready", case_id + ".integration-read", case_id + ".read-after-target"]}
        service_config = (json.dumps(oauth["service"], indent=2) + "\n").encode()
        ops = [{"id": case_id + ".launch", "kind": "cli", "argv": ["service", "start"], "cwd": row["cwd"], "environment": row["environment_overlay"], "deadline_seconds": 150},
            {"id": case_id + ".ready", "kind": "http", "method": "GET", "path": "/api/model/default", "expected_status": 200},
            {"id": case_id + ".activate-catalog", "kind": "http", "method": "GET", "path": "/api/integration", "expected_status": 200}]
        ops += [{**op, "kind": "http", "expected_status": 200} for op in oauth["public_operations"]]
        producer = {"id": case_id + ".genuine-oauth", "kind": "cli", "argv": ["mcp", "auth", "owned"], "cwd": row["cwd"], "environment": row["environment_overlay"], "controller": {"fixture_origin": oauth["origin"], "mode": "accept", "visit": "printed-owned-loopback-authorization-url-only", "validate_pkce": True}, "deadline_seconds": 90}
        if case_id.startswith("mcp-logout-"):
            ops += [producer, {"id": case_id + ".read-seeded-credential", "kind": "http", "method": "GET", "path_template": oauth["public_operations"][1]["path_template"], "expected_status": 200}]
            readback = case_id + ".read-seeded-credential"
            requirement = "required-setup-binding"
        else:
            producer.update({"role": "target-operation", "argv": row["argv"], "outcome_status": "capture_required"})
            readback = case_id + ".read-after-target"
            requirement = "conditional-on-target-success-never-a-pretarget-setup-requirement"
        row["target_operation_id"] = case_id + ".target"
        target = {"id": row["target_operation_id"], "kind": "cli", "argv": row["argv"], "cwd": row["cwd"], "environment": row["environment_overlay"], "outcome_status": "capture_required", "deadline_seconds": 90}
        if case_id.startswith("mcp-auth-"):
            target.update({"controller": producer["controller"], "producer_alias": producer["id"]})
            ops.append({**producer, "alias_of": target["id"]})
        ops += [target, {"id": case_id + ".read-after-target", "kind": "http", "method": "GET", "path_template": oauth["public_operations"][1]["path_template"], "expected_status": 200}, {"id": case_id + ".stop", "kind": "cli", "argv": ["service", "stop"], "cwd": row["cwd"], "environment": row["environment_overlay"], "deadline_seconds": 90}]
        for binding in fixtures["typed_bindings"]:
            if binding["name"] == case_id + ".MCP_CREDENTIAL":
                binding.update({"readback_operation": readback, "requirement": requirement})
        profile = {"id": "owned-mcp", "root": recipe["fresh_root"], "endpoint": endpoint, "environment": row["environment_overlay"], "files": [{"path": recipe["fresh_root"] + "/config/service-local.json", "mode": 384, "bytes_base64": base64.b64encode(service_config).decode(), "sha256": digest(service_config)}], "operations": ops, "http_defaults": defaults}
        recipe["profiles"] = [profile]
        oauth["http_defaults"] = defaults
        oauth["setup_operation_ids"] = [op["id"] for op in ops if op["id"] not in [target["id"], case_id + ".read-after-target", case_id + ".stop"] and "alias_of" not in op]
        oauth["target_operation_id"] = target["id"]
        oauth["credential_binding_requirement"] = requirement
    consumers = {}
    for row in rows:
        for position, argument in enumerate(row["argv"]):
            if isinstance(argument, dict) and "binding" in argument:
                consumers.setdefault(argument["binding"], []).append({"case_id": row["id"], "operation_id": row.get("target_operation_id", row["id"] + ".target"), "position": position, "permitted_type": "credential_id"})
    for binding in fixtures["typed_bindings"]:
        binding["argv_consumers"] = consumers.get(binding["name"], [])
        binding["permitted_credential_positions"] = [{"case_id": c["case_id"], "operation_id": c["operation_id"], "position": c["position"]} for c in binding["argv_consumers"]] if binding["type"] == "credential_id" else []
    for recipe in fixtures["reset_recipes"]:
        if "oauth" not in recipe:
            continue
        for binding in recipe["oauth"]["bindings"]:
            canonical = next(b for b in fixtures["typed_bindings"] if b["name"] == binding["name"])
            binding.update(canonical)
