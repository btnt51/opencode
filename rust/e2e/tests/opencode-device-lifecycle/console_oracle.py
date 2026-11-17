"""Public Console-result oracle for the owned OpenCode device-flow fixture."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit


CASES = ("OC01", "OC02", "OC03", "OC04", "OC05", "OC06")
ACCESS1 = "OC_ACCESS_1"
REFRESH1 = "OC_REFRESH_1"
ACCESS2 = "OC_ACCESS_2"
REFRESH2 = "OC_REFRESH_2"
DEVICE = "OC_DEVICE"
USER = "OC_USER"


class PublicOracleError(Exception):
    """A sanitized mismatch between a public result record and its contract."""


def validate_result(path: Path, case: str) -> dict:
    if case not in CASES:
        raise PublicOracleError("unknown case")
    try:
        result = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise PublicOracleError("result.json is unavailable or invalid JSON") from None
    _require(isinstance(result, dict), "result must be an object")
    _require(result.get("schemaVersion") == 1 and result.get("kind") == "OPENCODE_DEVICE", "result identity mismatch")
    _require(result.get("case") == case, "result case mismatch")
    _validate_wire(result.get("wire"), case)
    _validate_credentials(result, case)
    _validate_resolution(result, case)
    _validate_status_attempt(result, case)
    _validate_phases(result, case)
    _validate_cleanup(result, case)
    _validate_receiver(result)
    _validate_errors(result, case)
    _validate_lifecycle(path.parent / "lifecycle.jsonl", result)
    return result


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise PublicOracleError(message)


def _headers(items: object) -> dict[str, str]:
    _require(isinstance(items, list), "headers must be an array")
    output = {}
    for pair in items:
        _require(isinstance(pair, list) and len(pair) == 2 and all(isinstance(x, str) for x in pair), "invalid header pair")
        output[pair[0].lower()] = pair[1]
    return output


def _body(item: dict) -> dict:
    try:
        parsed = json.loads(item["bodyText"] or "{}")
    except (KeyError, TypeError, json.JSONDecodeError):
        raise PublicOracleError("request body is invalid JSON") from None
    _require(isinstance(parsed, dict), "request body must be an object")
    return parsed


def _response(item: dict) -> dict:
    response = item.get("response")
    _require(isinstance(response, dict), "response record missing")
    try:
        parsed = json.loads(response.get("bodyText") or "{}")
    except (TypeError, json.JSONDecodeError):
        raise PublicOracleError("response body is invalid JSON") from None
    return response | {"json": parsed}


def _validate_wire(wire: object, case: str) -> None:
    count = {"OC01": 7, "OC02": 1, "OC03": 2, "OC04": 4, "OC05": 6, "OC06": 1}[case]
    _require(isinstance(wire, list) and len(wire) == count, "Console request count mismatch")
    expected_paths = {
        "OC01": ["/auth/device/code", "/auth/device/token", "/auth/device/token", None, None, "/api/v2/config", "/auth/device/token"],
        "OC02": ["/auth/device/code"],
        "OC03": ["/auth/device/code", "/auth/device/token"],
        "OC04": ["/auth/device/code", "/auth/device/token", None, None],
        "OC05": ["/auth/device/code", "/auth/device/token", None, None, "/api/v2/config", "/auth/device/token"],
        "OC06": ["/auth/device/code"],
    }[case]
    observed_paths = [urlsplit(item["url"]).path for item in wire]
    if case == "OC01":
        _require(observed_paths[:3] == expected_paths[:3], "device grant request order mismatch")
    if case in ("OC03", "OC04", "OC05"):
        _require(observed_paths[:2] == expected_paths[:2], "device grant request order mismatch")
    if case in ("OC01", "OC05"):
        _require(observed_paths[-1] == "/auth/device/token", "refresh request order mismatch")
    _require(sum(1 for path in observed_paths if path == "/api/user") == (1 if case in ("OC01", "OC04", "OC05") else 0), "user request count mismatch")
    _require(sum(1 for path in observed_paths if path == "/api/orgs") == (1 if case in ("OC01", "OC04", "OC05") else 0), "organization request count mismatch")
    _require(sum(1 for path in observed_paths if path == "/api/v2/config") == (1 if case in ("OC01", "OC05") else 0), "configuration request count mismatch")
    origin = None
    for seq, item in enumerate(wire, 1):
        _require(isinstance(item, dict) and item.get("sequence") == seq, "Console request sequence mismatch")
        _require("?" not in item.get("url", ""), "Console request must not have a query")
        split = urlsplit(item.get("url", ""))
        _require(split.scheme == "http" and split.hostname == "127.0.0.1" and split.port is not None, "Console request escaped owned loopback")
        current_origin = f"{split.scheme}://{split.netloc}"
        _require(origin is None or origin == current_origin, "Console origin changed")
        origin = current_origin
        _require(expected_paths[seq - 1] is None or split.path == expected_paths[seq - 1], "Console request order mismatch")
        headers = _headers(item.get("headers"))
        _require(headers.get("accept", "").lower().find("application/json") >= 0, "Accept header mismatch")
        method, path = item.get("method"), split.path
        body = _body(item)
        auth = headers.get("authorization")
        if path == "/auth/device/code":
            _require(method == "POST" and auth is None and body == {"client_id": "opencode-cli", "supports_org_scope": True}, "device-code request mismatch")
            _check_content_type(headers)
        elif path == "/auth/device/token" and body.get("grant_type") == "urn:ietf:params:oauth:grant-type:device_code":
            _require(method == "POST" and auth is None and body == {"grant_type": "urn:ietf:params:oauth:grant-type:device_code", "device_code": DEVICE, "client_id": "opencode-cli"}, "device-token request mismatch")
            _check_content_type(headers)
        elif path == "/auth/device/token" and body.get("grant_type") == "refresh_token":
            _require(method == "POST" and auth is None and body == {"grant_type": "refresh_token", "refresh_token": REFRESH1, "client_id": "opencode-cli"}, "refresh request mismatch")
            _check_content_type(headers)
        elif path in ("/api/user", "/api/orgs", "/api/v2/config"):
            _require(method == "GET" and not body and auth == f"Bearer {ACCESS1}", "authenticated request mismatch")
            if path == "/api/v2/config":
                _require(headers.get("x-org-id") == "org-a", "configuration organization mismatch")
            else:
                _require(headers.get("x-org-id") is None, "unexpected organization header")
        else:
            raise PublicOracleError("unexpected Console route")
        response = _response(item)
        _require(isinstance(response.get("status"), int), "response status missing")
        _require(isinstance(response.get("completedAt"), str) and response["completedAt"].endswith("Z"), "response completion time missing")
        _require("application/json" in _headers(response.get("headers")).get("content-type", "").lower(), "response content type mismatch")
        _validate_response(case, wire, seq, path, response)
    _require(origin is not None, "Console origin missing")


def _check_content_type(headers: dict[str, str]) -> None:
    _require("application/json" in headers.get("content-type", "").lower(), "request content type mismatch")


def _validate_response(case: str, wire: list, seq: int, path: str, response: dict) -> None:
    status, data = response["status"], response["json"]
    if path == "/auth/device/code":
        if case == "OC02":
            _require(status == 500 and data == {"error": "owned-device-failure"}, "device failure response mismatch")
        elif case == "OC06":
            _require(status == 200 and data == {"device_code": DEVICE, "user_code": USER, "verification_uri_complete": "javascript:owned", "expires_in": 60, "interval": 0}, "invalid verification URL response mismatch")
        else:
            _require(status == 200 and data == {"device_code": DEVICE, "user_code": USER, "verification_uri_complete": _origin(wire) + "/verify?user_code=" + USER, "expires_in": 60, "interval": 0}, "device response mismatch")
    elif path == "/auth/device/token" and data.get("error") == "authorization_pending":
        _require(case == "OC01" and seq == 2 and status == 200 and data == {"error": "authorization_pending"}, "pending response mismatch")
    elif path == "/auth/device/token" and _body(wire[seq - 1]).get("grant_type") == "urn:ietf:params:oauth:grant-type:device_code" and "access_token" in data:
        if case == "OC04":
            _require(status == 200 and data == {"access_token": ACCESS1, "refresh_token": REFRESH1, "expires_in": 3600, "org_id": "org-missing"}, "unknown-organization grant mismatch")
        else:
            _require(status == 200 and data == {"access_token": ACCESS1, "refresh_token": REFRESH1, "expires_in": 3600}, "device grant mismatch")
    elif path == "/auth/device/token":
        if case == "OC03":
            _require(status == 200 and data == {"error": "access_denied"}, "denial response mismatch")
        elif case == "OC05":
            _require(status == 500 and data == {"error": "owned-refresh-failure"}, "refresh failure response mismatch")
        else:
            _require(status == 200 and data == {"access_token": ACCESS2, "refresh_token": REFRESH2, "expires_in": 3600, "org_id": "org-r"}, "refresh response mismatch")
    elif path == "/api/user":
        _require(status == 200 and data == {"id": "user-owned", "email": "owned@example.invalid"}, "user response mismatch")
    elif path == "/api/orgs":
        _require(status == 200 and data == [{"id": "org-z", "name": "Zulu"}, {"id": "org-a", "name": "Alpha"}], "organization response mismatch")
    elif path == "/api/v2/config":
        _require(status == 200 and data == {"providers": {}}, "configuration response mismatch")


def _origin(wire: list) -> str:
    split = urlsplit(wire[0]["url"])
    return f"{split.scheme}://{split.netloc}"


def _oauth(info: object) -> dict:
    _require(isinstance(info, dict), "credential info missing")
    _require(isinstance(info.get("id"), str) and info.get("integrationID") == "opencode" and info.get("label") == "OC owned", "credential identity mismatch")
    value = info.get("value")
    _require(isinstance(value, dict) and value.get("type") == "oauth" and value.get("methodID") == "device", "OAuth value mismatch")
    return value


def _validate_credentials(result: dict, case: str) -> None:
    creds = result.get("credentials")
    _require(isinstance(creds, dict), "credential snapshots missing")
    after_login, after_expiry, after_resolve = (creds.get(k) for k in ("afterLogin", "afterExpiry", "afterResolve"))
    active = result.get("active")
    if case in ("OC01", "OC05"):
        _require(isinstance(after_login, list) and len(after_login) == 1, "login credential snapshot mismatch")
        original = after_login[0]
        value = _oauth(original)
        _require(value == {"type": "oauth", "methodID": "device", "access": ACCESS1, "refresh": REFRESH1, "expires": value.get("expires"), "metadata": {"server": _origin(result.get("wire", [])), "accountID": "user-owned", "email": "owned@example.invalid", "orgID": "org-a", "orgName": "Alpha"}}, "login OAuth material mismatch")
        _require(isinstance(value.get("expires"), int), "login expiration missing")
        _require(isinstance(after_expiry, list) and len(after_expiry) == 1, "expiry snapshot mismatch")
        expired_value = _oauth(after_expiry[0])
        _require(after_expiry[0].get("id") == original.get("id") and expired_value == (value | {"expires": 0}), "expired credential mismatch")
        _require(after_resolve is not None and len(after_resolve) == 1, "resolve snapshot mismatch")
        resolved_value = _oauth(after_resolve[0])
        if case == "OC01":
            _require(after_resolve[0].get("id") == original.get("id") and after_resolve[0].get("label") == original.get("label"), "rotated credential identity mismatch")
            _require(resolved_value.get("access") == ACCESS2 and resolved_value.get("refresh") == REFRESH2 and isinstance(resolved_value.get("expires"), int) and resolved_value.get("expires") > 0, "rotated OAuth material mismatch")
            _require(resolved_value.get("metadata") == (value["metadata"] | {"orgID": "org-r", "orgName": "org-r"}), "rotated metadata mismatch")
        else:
            _require(after_resolve[0].get("id") == after_expiry[0].get("id") and after_resolve[0].get("label") == after_expiry[0].get("label") and resolved_value == expired_value, "failed refresh changed stored credential")
        _require(isinstance(active, dict) and active == {"type": "credential", "id": original["id"], "label": "OC owned", "method": "oauth"}, "active credential projection mismatch")
    else:
        _require(after_login == [] and after_expiry == [] and after_resolve == [], "failed case stored credentials")
        _require(active is None, "failed case has a credential connection")


def _validate_resolution(result: dict, case: str) -> None:
    resolution = result.get("resolution")
    _require(isinstance(resolution, dict), "resolution record missing")
    if case == "OC01":
        valid, expired = resolution.get("valid"), resolution.get("afterExpiry")
        _require(isinstance(valid, dict) and valid.get("_tag") == "Success", "valid resolve failed")
        _require(isinstance(valid.get("value"), dict) and valid.get("value") == result["credentials"]["afterLogin"][0]["value"], "valid resolve material mismatch")
        _require(isinstance(expired, dict) and expired.get("_tag") == "Success", "post-expiry resolve failed")
        _require(isinstance(expired.get("value"), dict) and expired.get("value") == result["credentials"]["afterResolve"][0]["value"], "post-expiry resolve material mismatch")
    elif case == "OC05":
        valid = resolution.get("valid")
        _require(isinstance(valid, dict) and valid.get("_tag") == "Success" and valid.get("value") == result["credentials"]["afterLogin"][0]["value"], "valid resolve material mismatch")
        failure = resolution.get("afterExpiry")
        _public_failure(failure, "Integration.Authorization")
    else:
        _require(resolution == {"valid": None, "afterExpiry": None}, "unexpected resolution in failed case")


def _public_failure(record: object, tag: str) -> None:
    _require(isinstance(record, dict) and record.get("_tag") == "Failure", "expected public failure")
    error = record.get("error")
    _require(isinstance(error, dict) and error.get("_tag") == tag and isinstance(error.get("message"), str), "public failure shape mismatch")
    _require(set(record) == {"_tag", "error"} and set(error) == {"_tag", "message"}, "failure leaked non-public details")


def _validate_status_attempt(result: dict, case: str) -> None:
    statuses = result.get("statuses")
    _require(isinstance(statuses, list), "status history missing")
    attempt = result.get("attempt")
    if case in ("OC02", "OC06"):
        _public_failure(attempt, "Integration.Authorization")
        if case == "OC06":
            _require(attempt["error"]["message"] == "Invalid device verification URL: expected HTTP(S)", "invalid verification URL error mismatch")
        _require(statuses == [], "failed begin has status history")
        return
    _require(isinstance(attempt, dict) and attempt.get("_tag") == "Success", "attempt creation failed")
    value = attempt.get("value")
    _require(isinstance(value, dict) and isinstance(value.get("attemptID"), str) and value.get("mode") == "auto", "attempt metadata mismatch")
    _require(isinstance(value.get("url"), str) and value.get("url") == _origin(result["wire"]) + "/verify?user_code=OC_USER", "verification URL mismatch")
    _require(value.get("instructions") == "Enter code: OC_USER", "verification instructions mismatch")
    times = value.get("time")
    _require(isinstance(times, dict) and isinstance(times.get("created"), int) and isinstance(times.get("expires"), int) and times["expires"] > times["created"], "attempt time mismatch")
    _require(statuses and all(isinstance(x, dict) and isinstance(x.get("observedAt"), str) and x["observedAt"].endswith("Z") for x in statuses), "invalid status samples")
    last = statuses[-1].get("status")
    _require(isinstance(last, dict), "status discriminant missing")
    last_state = last.get("status")
    last_message = last.get("message")
    _require(isinstance(last.get("time"), dict), "status time missing")
    if case == "OC01":
        _require(last_state == "complete", "successful login status mismatch")
    elif case in ("OC03", "OC04"):
        _require(last_state == "failed" and last_message == ("Device authorization failed: access_denied" if case == "OC03" else "OpenCode organization not found: org-missing"), "expected terminal failure status mismatch")
    else:
        _require(last_state == "complete", "refresh-failure login status mismatch")


def _validate_phases(result: dict, case: str) -> None:
    phases = result.get("phaseBounds")
    _require(isinstance(phases, dict), "phase bounds missing")
    if case in ("OC01", "OC05"):
        for name in ("login", "refresh"):
            phase = phases.get(name)
            _require(isinstance(phase, dict) and isinstance(phase.get("startedAtEpochMs"), int) and isinstance(phase.get("completedAtEpochMs"), int) and phase["completedAtEpochMs"] >= phase["startedAtEpochMs"], "phase timing mismatch")
        saved = result["credentials"]["afterLogin"][0]["value"]["expires"]
        login = phases["login"]
        _require(login["startedAtEpochMs"] + 3_600_000 <= saved <= login["completedAtEpochMs"] + 3_600_000, "login expiry outside allowed phase bound")
        if case == "OC01":
            rotated = result["credentials"]["afterResolve"][0]["value"]["expires"]
            refresh = phases["refresh"]
            _require(refresh["startedAtEpochMs"] + 3_600_000 <= rotated <= refresh["completedAtEpochMs"] + 3_600_000, "refresh expiry outside allowed phase bound")
        else:
            _require(result["credentials"]["afterExpiry"][0]["value"]["expires"] == 0, "expired value mismatch")
    else:
        _require(phases == {"login": None, "refresh": None}, "failed-login phases must be null")


def _validate_cleanup(result: dict, case: str) -> None:
    cleanup = result.get("attemptCleanup")
    _require(isinstance(cleanup, dict), "attempt cleanup missing")
    if case in ("OC02", "OC06"):
        _require(cleanup == {"attemptID": None, "startedAt": None, "completedAt": None, "result": None}, "cleanup for absent attempt mismatch")
        return
    _require(cleanup.get("attemptID") == result["attempt"]["value"]["attemptID"], "cleanup attempt identity mismatch")
    _require(isinstance(cleanup.get("startedAt"), str) and isinstance(cleanup.get("completedAt"), str), "cleanup timestamps missing")
    _require(cleanup.get("result") == {"_tag": "Success"}, "attempt cleanup failed")


def _validate_receiver(result: dict) -> None:
    receiver = result.get("receiver")
    _require(isinstance(receiver, dict) and isinstance(receiver.get("port"), int) and 1 <= receiver["port"] <= 65535, "receiver port missing")
    refusal = receiver.get("refusal")
    _require(isinstance(refusal, dict) and refusal.get("code") == "ECONNREFUSED", "receiver did not refuse TCP after stop")
    _require(all(isinstance(receiver.get(key), str) for key in ("stopStartedAt", "stoppedAt")) and all(isinstance(refusal.get(key), str) for key in ("startedAt", "observedAt")), "receiver timestamps missing")
    _require(all(value.endswith("Z") for value in (receiver["stopStartedAt"], receiver["stoppedAt"], refusal["startedAt"], refusal["observedAt"], result.get("completedAt", ""))), "receiver timestamps must be UTC")
    _require(_utc(receiver["stopStartedAt"]) <= _utc(receiver["stoppedAt"]) <= _utc(refusal["startedAt"]) <= _utc(refusal["observedAt"]) <= _utc(result.get("completedAt", "")), "receiver cleanup order mismatch")


def _validate_errors(result: dict, case: str) -> None:
    _require(result.get("operationError") is None, "unexpected operation error")
    _require(result.get("cleanupError") is None and result.get("cleanupErrors") == [], "cleanup error recorded")
    expected_wire = {"OC01": 7, "OC02": 1, "OC03": 2, "OC04": 4, "OC05": 6, "OC06": 1}[case]
    _require(len(result["wire"]) == expected_wire, "request count mismatch")


def _validate_lifecycle(path: Path, result: dict) -> None:
    try:
        lines = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    except (OSError, UnicodeError, json.JSONDecodeError):
        raise PublicOracleError("lifecycle markers are unavailable or invalid") from None
    _require(len(lines) == 2, "lifecycle marker count mismatch")
    _require([row.get("event") for row in lines] == ["before-app-disposal", "after-app-disposal"], "lifecycle marker order mismatch")
    for row in lines:
        _require(row.get("pid") == result.get("pid") and isinstance(row.get("at"), str) and row["at"].endswith("Z"), "lifecycle marker identity or time mismatch")
    _require(_utc(lines[0]["at"]) <= _utc(lines[1]["at"]), "lifecycle marker chronology mismatch")
    cleanup = result.get("attemptCleanup")
    if cleanup and cleanup.get("completedAt"):
        _require(_utc(cleanup["completedAt"]) <= _utc(lines[0]["at"]), "attempt cleanup ordering mismatch")
    receiver = result.get("receiver")
    if isinstance(receiver, dict):
        _require(_utc(lines[1]["at"]) <= _utc(receiver.get("stopStartedAt", "")), "scope disposal must finish before receiver shutdown")


def _utc(value: str) -> datetime:
    _require(isinstance(value, str) and value.endswith("Z"), "timestamp must be full UTC ISO-8601")
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError:
        raise PublicOracleError("timestamp is invalid ISO-8601") from None
    _require(parsed.tzinfo == timezone.utc, "timestamp must use UTC")
    return parsed
