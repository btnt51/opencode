"""Public CLI output semantics for the M0.29.b read-only option captures."""

import datetime
import json
import math


def check_public_semantics(bundle: dict) -> list[str]:
    """Compare captured CLI output with independent public fixture expectations."""
    failures = set()
    fixtures = bundle.get("literal_fixtures", {})
    expected_models = fixtures.get("MO", {}).get("models", [])
    reload_text = fixtures.get("RE", {}).get("expected_stdout")
    slices = {
        case.get("id"): case
        for group in bundle.get("literal_slices", {}).get("slices", [])
        for case in group.get("cases", [])
        if isinstance(case, dict) and isinstance(case.get("id"), str)
    }
    projections = fixtures.get("SL", {}).get("expected_list_projection", {})
    auth_projections = fixtures.get("AU", {}).get("expected_list_projection", {})
    oracles = bundle.get("oracles", {})

    def failed(subject: str, guard: str) -> None:
        failures.add(f"{subject}:{guard}")

    def rows(text: str, subject: str, guard: str) -> list[str] | None:
        if not isinstance(text, str):
            failed(subject, guard)
            return None
        return text.splitlines()

    for owner in ("MO", "RE", "SL", "AU", "ST"):
        owner_report = bundle.get("owners", {}).get(owner, {})
        captures = owner_report.get("captures", []) if isinstance(owner_report, dict) else []
        if not isinstance(captures, list):
            continue
        for capture in captures:
            if not isinstance(capture, dict) or not isinstance(capture.get("id"), str):
                continue
            case_id = capture["id"]
            result = capture.get("result", {})
            stdout = result.get("stdout", {}) if isinstance(result, dict) else {}
            text = stdout.get("text") if isinstance(stdout, dict) else None
            if owner == "MO":
                if case_id.startswith("MO-") and result.get("exit") == 0:
                    expected = [] if case_id == "MO-C02" and slices.get(case_id, {}).get("expected_selection") == "private" else expected_models
                    actual = rows(text, case_id, "OPTB03.VALUE")
                    if actual is not None and actual != expected:
                        failed(case_id, "OPTB03.VALUE")
                continue
            if owner == "RE":
                if case_id.startswith("RE-") and result.get("exit") == 0 and text != reload_text:
                    failed(case_id, "OPTB03.VALUE")
                continue
            if owner == "SL":
                _check_sessions(case_id, text, capture, slices, projections, oracles, failed)
                continue
            if owner == "AU":
                _check_auth(case_id, text, capture, slices, auth_projections, failed)
                continue
            if owner == "ST":
                _check_stats(case_id, text, capture, slices, fixtures.get("ST", {}).get("canonical", {}), failed)

    return sorted(failures)


def _check_sessions(case_id, text, capture, slices, projections, oracles, failed):
    if not case_id.startswith("SL-") or capture.get("result", {}).get("exit") != 0:
        return
    selected = _selection_projection(case_id, slices, projections)
    if selected is None:
        return
    argv = slices.get(case_id, {}).get("complete_argv", [])
    limit = _session_limit(case_id, argv, oracles)
    if limit is None:
        failed(case_id, "OPTB03.CARDINALITY")
        return
    expected = selected[:limit]
    actual = _try_json(text)
    if actual is not None:
        if actual != expected:
            failed(case_id, "OPTB04.SESSION_RESULT")
        return
    if not isinstance(text, str):
        failed(case_id, "OPTB04.SESSION_RESULT")
        return
    expected_text = "".join("\t".join((row.get("id", ""), _normalized_title(row.get("title")), _format_updated(row.get("updated")))) + "\n" for row in expected)
    if text != expected_text:
        failed(case_id, "OPTB04.SESSION_RESULT")


def _check_auth(case_id, text, capture, slices, projections, failed):
    if not case_id.startswith("AU-") or capture.get("result", {}).get("exit") != 0:
        return
    selected = _selection_projection(case_id, slices, projections)
    if selected is None:
        return
    actual = _try_json(text)
    if actual is not None:
        if actual != selected:
            failed(case_id, "OPTB04.AUTH_RESULT")
        return
    if not isinstance(text, str):
        failed(case_id, "OPTB04.AUTH_RESULT")
        return
    if not selected:
        if text != "No authenticated integrations\n":
            failed(case_id, "OPTB04.AUTH_RESULT")
        return
    expected_rows = []
    width = max(len(account.get("name", "")) for account in selected) + 2
    for account in selected:
        for connection in account.get("connections", []):
            source = connection.get("label") if connection.get("type") == "credential" else connection.get("name")
            kind = "stored" if connection.get("type") == "credential" else "environment"
            expected_rows.append(account.get("name", "").ljust(width) + str(source or "").ljust(28) + kind)
    if text != "\n".join(expected_rows) + "\n":
        failed(case_id, "OPTB04.AUTH_RESULT")


def _check_stats(case_id, text, capture, slices, canonical, failed):
    if not case_id.startswith("ST-") or not isinstance(text, str):
        return
    argv = slices.get(case_id, {}).get("complete_argv", [])
    options = _options(argv)
    exit_code = capture.get("result", {}).get("exit")
    if exit_code != 0:
        return
    records = list(canonical.get("base_records", []))
    if case_id == "ST-LIMIT-DEFAULT-PROBE":
        records.extend(canonical.get("probe_records", []))
    calendar = canonical.get("calendar", {})
    expected = _stats_expectation(records, canonical.get("literal_messages", {}), calendar, options, case_id, capture, canonical)
    if expected is None:
        return
    actual = _try_json(text)
    if options.get("json", False):
        if actual is None:
            failed(case_id, "OPTB03.FORMAT")
            return
        if not _json_stats_match(actual, expected):
            failed(case_id, "OPTB04.STATS_ARITHMETIC")
        return
    if actual is not None:
        failed(case_id, "OPTB03.FORMAT")
        return
    _check_stats_text(case_id, text, expected, options, failed)


def _stats_expectation(records, messages, calendar, options, case_id, capture, canonical):
    from_ms = calendar.get("J", 0)
    to_ms = calendar.get("frozen_at_ms", 0)
    if options.get("all") is True:
        from_ms = min((messages[name][1]["time"]["created"] for name in messages if len(messages[name]) > 1), default=from_ms)
    if "days" in options:
        from_ms = calendar.get("M", from_ms)
    if "year" in options:
        from_ms = _utc_ms(options["year"], 1, 1)
        to_ms = _utc_ms(options["year"] + 1, 1, 1)
    project_id = canonical.get("before", {}).get("U", {}).get("locations", {}).get("A", {}).get("project", {}).get("id")
    if options.get("project") == "":
        chosen = []
    elif options.get("project") in (None, ".", project_id):
        chosen = [record for record in records if record.get("project") == "A"] if options.get("project") in (".", project_id) else list(records)
    else:
        chosen = [record for record in records if record.get("project") == "B"] if options.get("project") == canonical.get("before", {}).get("U", {}).get("locations", {}).get("B", {}).get("project", {}).get("id") else []
    if "days" in options and options["days"] > 1:
        from_ms = calendar.get("M", from_ms)
        # N-day windows start N-1 days before today's UTC midnight.
        from_ms -= (options["days"] - 1) * 86_400_000
    if "year" not in options and options.get("all") is not True:
        to_ms = calendar.get("frozen_at_ms", to_ms)
    chosen = [record for record in chosen if from_ms <= _message_created(messages, record) < to_ms]
    totals = _aggregate(chosen, messages)
    totals["range"] = {"from": from_ms, "to": to_ms if "year" in options else None}
    totals["_records"] = chosen
    totals["_from_ms"] = from_ms
    totals["_to_ms"] = to_ms
    totals["_wall_before"] = capture.get("wall_before_ms")
    totals["_wall_after"] = capture.get("wall_after_ms")
    totals["_empty_project"] = options.get("project") == ""
    totals["_fixed_to"] = "year" in options
    if options.get("project") == "" or not chosen:
        totals["models"] = []
        totals["tools"]["usage"] = []
    limit = options.get("limit", 5)
    totals["_limit"] = limit
    return totals


def _aggregate(records, messages):
    model_groups = {}
    tool_groups = {}
    tokens = {"input": 0, "output": 0, "reasoning": 0, "cache": {"read": 0, "write": 0}}
    total_cost = 0
    activity = {}
    tool_totals = {"calls": 0, "succeeded": 0, "failed": 0, "unfinished": 0}
    for record in records:
        name = record["name"]
        assistant = messages[name][1]
        created = assistant["time"]["created"]
        date = datetime.datetime.fromtimestamp(created / 1000, datetime.timezone.utc).date().isoformat()
        activity[date] = activity.get(date, 0) + 1
        model = assistant["model"]["id"]
        group = model_groups.setdefault(model, {"model": {"id": model, "providerID": "stats"}, "steps": 0, "tokens": {"input": 0, "output": 0, "reasoning": 0, "cache": {"read": 0, "write": 0}}, "cost": 0})
        group["steps"] += 1
        for key in ("input", "output", "reasoning"):
            group["tokens"][key] += assistant["tokens"][key]
            tokens[key] += assistant["tokens"][key]
        for key in ("read", "write"):
            group["tokens"]["cache"][key] += assistant["tokens"]["cache"][key]
            tokens["cache"][key] += assistant["tokens"]["cache"][key]
        group["cost"] += assistant["cost"]
        total_cost += assistant["cost"]
        for content in assistant.get("content", []):
            if content.get("type") != "tool":
                continue
            status = content.get("state", {}).get("status")
            tool_totals["calls"] += 1
            if status == "completed":
                tool_totals["succeeded"] += 1
            elif status == "error":
                tool_totals["failed"] += 1
            else:
                tool_totals["unfinished"] += 1
            tool = tool_groups.setdefault(content["name"], {"name": content["name"], "calls": 0, "succeeded": 0, "failed": 0, "unfinished": 0, "durations": []})
            tool["calls"] += 1
            if status == "completed":
                tool["succeeded"] += 1
                start = content.get("time", {}).get("ran")
                end = content.get("time", {}).get("completed")
                if isinstance(start, int) and isinstance(end, int):
                    tool["durations"].append(end - start)
            elif status == "error":
                tool["failed"] += 1
                start = content.get("time", {}).get("ran")
                end = content.get("time", {}).get("completed")
                if isinstance(start, int) and isinstance(end, int):
                    tool["durations"].append(end - start)
            else:
                tool["unfinished"] += 1
    model_list = sorted(model_groups.values(), key=lambda item: (-item["tokens"]["input"] - item["tokens"]["output"] - item["tokens"]["reasoning"] - item["tokens"]["cache"]["read"] - item["tokens"]["cache"]["write"], item["model"]["id"]))
    tool_list = []
    for name, tool in tool_groups.items():
        durations = sorted(tool.pop("durations"))
        p50 = None
        if durations:
            middle = len(durations) // 2
            p50 = (durations[middle] if len(durations) % 2 else (durations[middle - 1] + durations[middle]) / 2)
            tool["durationP50"] = p50
        tool_list.append(tool)
    tool_list.sort(key=lambda item: (-item["calls"], item["name"]))
    days = sorted(activity)
    streak = 0
    if days:
        end_date = datetime.date.fromisoformat(days[-1])
        while end_date.isoformat() in activity:
            streak += 1
            end_date -= datetime.timedelta(days=1)
    return {"sessions": len(records), "subagents": 0, "prompts": len(records), "steps": len(records), "tokens": tokens, "cost": total_cost,
            "tools": {"mode": "detail", "totals": tool_totals, "usage": tool_list}, "activeDays": len(activity), "streak": streak,
            "activity": [{"date": day, "steps": activity[day]} for day in days], "models": model_list}


def _json_stats_match(actual, expected):
    if not isinstance(actual, dict):
        return False
    for key in ("sessions", "subagents", "prompts", "steps", "tokens", "cost", "tools", "activeDays", "streak", "activity", "models"):
        if actual.get(key) != expected.get(key):
            return False
    actual_range = actual.get("range")
    if not isinstance(actual_range, dict):
        return False
    actual_from = actual_range.get("from")
    to = actual_range.get("to")
    before = expected.get("_wall_before")
    after = expected.get("_wall_after")
    if expected.get("_empty_project"):
        return isinstance(actual_from, int) and actual_from == to and 1794562910404 <= actual_from <= 1794562917913
    if actual_from != expected["range"]["from"]:
        return False
    if expected.get("_fixed_to"):
        return to == expected["range"]["to"]
    if not isinstance(to, int) or not isinstance(before, int) or not isinstance(after, int):
        return False
    return before <= to <= after


def _check_stats_text(case_id, text, expected, options, failed):
    detail = options.get("full", False) or any(options.get(key, False) for key in ("models", "tools", "cost"))
    if not detail:
        if not expected["sessions"]:
            if "no activity in this range" not in text:
                failed(case_id, "OPTB04.STATS_ARITHMETIC")
            return
        if "activity" not in text:
            failed(case_id, "OPTB04.STATS_ARITHMETIC")
        calendar = _render_calendar(expected["activity"], expected["_from_ms"], expected["_to_ms"])
        if calendar not in text:
            failed(case_id, "OPTB04.STATS_ARITHMETIC")
        if not _stats_summary_matches(text, expected):
            failed(case_id, "OPTB04.STATS_ARITHMETIC")
        return
    expected_sections = []
    if options.get("cost") or options.get("full"):
        expected_sections.append("COST & TOKENS")
        cost = expected["cost"]
        tokens = expected["tokens"]
        fields = {"cost": f"${cost:.2f}", "input": str(tokens["input"]), "output": str(tokens["output"]), "reasoning": str(tokens["reasoning"]), "cache read": str(tokens["cache"]["read"]), "cache write": str(tokens["cache"]["write"])}
        section = _section(text, "COST & TOKENS", "MODELS" if options.get("models") or options.get("full") else "TOOL RELIABILITY" if options.get("tools") else None)
        if section is None or any(not _text_field_matches(section, key, value) for key, value in fields.items()):
            failed(case_id, "OPTB04.STATS_ARITHMETIC")
        else:
            denominator = tokens["input"] + tokens["cache"]["read"] + tokens["cache"]["write"]
            percentage = 0 if not denominator else tokens["cache"]["read"] * 100 / denominator
            if not _text_field_matches(section, "cached input", f"{percentage:.1f}%"):
                failed(case_id, "OPTB04.STATS_ARITHMETIC")
    if options.get("models") or options.get("full"):
        expected_sections.append("MODELS")
        section = _section(text, "MODELS", "TOOL RELIABILITY" if options.get("tools") or options.get("full") else None)
        limit = expected["_limit"]
        expected_rows = expected["models"][:limit]
        if section is None or not _model_rows_match(section, expected_rows):
            failed(case_id, "OPTB04.STATS_ARITHMETIC")
        remainder = len(expected["models"]) - len(expected_rows)
        if remainder and f"+{remainder} more models" not in text:
            failed(case_id, "OPTB04.DEFAULT_LIMIT")
    if options.get("tools") or options.get("full"):
        expected_sections.append("TOOL RELIABILITY")
        section = _section(text, "TOOL RELIABILITY", None)
        expected_rows = expected["tools"]["usage"][:expected["_limit"]]
        if section is None or not _tool_rows_match(section, expected_rows):
            failed(case_id, "OPTB04.STATS_ARITHMETIC")
        finished = expected["tools"]["totals"]["succeeded"] + expected["tools"]["totals"]["failed"]
        unfinished = expected["tools"]["totals"]["unfinished"]
        if f"{finished} finished calls · {unfinished} unfinished" not in text:
            failed(case_id, "OPTB04.STATS_ARITHMETIC")
        remainder = len(expected["tools"]["usage"]) - len(expected_rows)
        if remainder and f"+{remainder} more tool" not in text:
            failed(case_id, "OPTB04.DEFAULT_LIMIT")
    for title in ("COST & TOKENS", "MODELS", "TOOL RELIABILITY"):
        if (title in expected_sections) != (title in text):
            failed(case_id, "OPTB04.STATS_ARITHMETIC")
    if "activity" in text or "less ·░▒▓█ more" in text:
        failed(case_id, "OPTB04.STATS_ARITHMETIC")
    if not expected["sessions"] and "no activity in this range" not in text:
        failed(case_id, "OPTB04.STATS_ARITHMETIC")


def _text_field_matches(section, label, expected):
    for line in section.splitlines():
        fields = line.split()
        if fields and fields[0] == label:
            return fields[-1] == expected
        if len(fields) >= 2 and " ".join(fields[:2]) == label:
            return fields[-1] == expected
    return False


def _model_rows_match(section, expected):
    actual_rows = [line.split() for line in section.splitlines() if line.split() and line.split()[0].startswith("stats/")]
    expected_rows = []
    for row in expected:
        model = "stats/" + row["model"]["id"]
        tokens = row["tokens"]
        total_tokens = sum(tokens[key] for key in ("input", "output", "reasoning")) + tokens["cache"]["read"] + tokens["cache"]["write"]
        expected_rows.append([model, str(total_tokens), str(row["steps"]), f"${row['cost']:.2f}"])
    return actual_rows == expected_rows


def _tool_rows_match(section, expected):
    actual_rows = []
    for line in section.splitlines():
        fields = line.split()
        if not fields or fields[0] == "tool" or fields[0].startswith("+") or fields[0][0].isdigit():
            continue
        actual_rows.append(fields)
    expected_rows = []
    for row in expected:
        finished = row["succeeded"] + row["failed"]
        percent = "-" if finished == 0 else "0.00%" if row["failed"] == 0 else f"{row['failed'] * 100 / finished:.1f}%"
        duration = "-" if row.get("durationP50") is None else f"{row['durationP50']:g}ms"
        expected_rows.append([row["name"], str(row["calls"]), percent, duration])
    return actual_rows == expected_rows


def _stats_summary_matches(text, expected):
    tokens = expected["tokens"]
    total_tokens = sum(tokens[key] for key in ("input", "output", "reasoning")) + tokens["cache"]["read"] + tokens["cache"]["write"]
    finished = expected["tools"]["totals"]["succeeded"] + expected["tools"]["totals"]["failed"]
    success = 0 if not finished else expected["tools"]["totals"]["succeeded"] * 100 / finished
    expected_lines = (
        f"{expected['sessions']} sessions",
        f"{expected['prompts']} prompts · {expected['steps']} steps · {total_tokens} tokens",
        f"{success:.1f}% tool success · {expected['activeDays']} active days · best streak {expected['streak']} days",
    )
    actual_lines = text.splitlines()
    return all(line in actual_lines for line in expected_lines)


def _render_calendar(activity, from_ms, to_ms):
    start_date = datetime.datetime.fromtimestamp(from_ms / 1000, datetime.timezone.utc).date()
    end_date = datetime.datetime.fromtimestamp(max(from_ms, to_ms - 1) / 1000, datetime.timezone.utc).date()
    from_ordinal = start_date.toordinal()
    to_ordinal = end_date.toordinal()
    first_monday = from_ordinal - ((start_date.weekday()) % 7)
    total_weeks = 0 if to_ms <= from_ms else (to_ordinal - first_monday) // 7 + 1
    count = min(total_weeks, 53, max(1, math.floor(80 - 4)))
    start = first_monday + max(0, total_weeks - count) * 7
    counts = {datetime.date.fromisoformat(row["date"]).toordinal(): row["steps"] for row in activity}
    distinct = sorted(set(counts.values()))
    levels = {}
    for rank, number in enumerate(distinct):
        levels[number] = max(1, math.ceil((rank + 1) * 4 / len(distinct)))
    glyphs = "·░▒▓█"
    month_starts = []
    for column in range(count):
        thursday = start + 7 * column + 3
        thursday = min(max(thursday, from_ordinal), to_ordinal)
        month = datetime.date.fromordinal(thursday).month
        if column == 0 or month != previous_month:
            month_names = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
            month_starts.append((column, month_names[month - 1]))
        previous_month = month
    labels = []
    for index, (column, label) in enumerate(month_starts):
        stop = month_starts[index + 1][0] if index + 1 < len(month_starts) else count
        span = stop - column
        visible = span >= len(label) or index + 1 == len(month_starts)
        labels.append((label + " " * max(0, span - len(label))) if visible else (" " * span))
    month_line = ("".join(labels)).rstrip()
    lines = []
    if total_weeks > count:
        lines.append(f"activity · last {count} weeks")
    else:
        lines.append("activity")
    lines.append("   " + month_line)
    for weekday, label in enumerate(("Mo", "Tu", "We", "Th", "Fr", "Sa", "Su")):
        cells = []
        for column in range(count):
            day = start + 7 * column + weekday
            if day < from_ordinal or day > to_ordinal:
                cells.append(" ")
            else:
                value = counts.get(day, 0)
                cells.append(glyphs[levels[value]] if value else glyphs[0])
        lines.append(f"{label} " + "".join(cells))
        lines.append("")
    lines.append("   less ·░▒▓█ more")
    return "\n".join(lines)


def _options(argv):
    options = {}
    if not isinstance(argv, list):
        return options
    try:
        start = argv.index("stats") + 1
    except ValueError:
        start = 0
    words = argv[start:]
    for key in ("all", "models", "tools", "cost", "full", "json"):
        values = []
        for word in words:
            if word == "--" + key:
                values.append(True)
            elif word == "--no-" + key:
                values.append(False)
            elif word.startswith("--" + key + "="):
                values.append(word.rsplit("=", 1)[1] == "true")
        if values:
            options[key] = values[-1]
    for key in ("days", "year", "project", "limit", "max-count"):
        values = []
        index = 0
        while index < len(words):
            word = words[index]
            if word == "--" + key or key == "max-count" and word == "-n":
                values.append(words[index + 1] if index + 1 < len(words) else None)
                index += 1
            elif word.startswith("--" + key + "="):
                values.append(word.split("=", 1)[1])
            index += 1
        if values:
            if key in ("days", "year", "limit") and values[0] is not None:
                try:
                    options[key] = int(values[0])
                except ValueError:
                    pass
            elif values:
                options[key] = values[0]
    return options


def _message_created(messages, record):
    return messages[record["name"]][1]["time"]["created"]


def _utc_ms(year, month, day):
    return int(datetime.datetime(year, month, day, tzinfo=datetime.timezone.utc).timestamp() * 1000)


def _selection_projection(case_id, slices, projections):
    selection = slices.get(case_id, {}).get("expected_selection")
    return projections.get(selection) if selection else None


def _session_limit(case_id, argv, oracles):
    if not isinstance(argv, list):
        return None
    try:
        start = argv.index("session") + 1
    except ValueError:
        start = 0
    words = argv[start:]
    values = []
    index = 0
    while index < len(words):
        if words[index] in ("--max-count", "-n"):
            values.append(words[index + 1] if index + 1 < len(words) else None)
            index += 1
        elif words[index].startswith("--max-count="):
            values.append(words[index].split("=", 1)[1])
        index += 1
    if not values:
        return 100
    try:
        effective = int(values[0])
    except (TypeError, ValueError):
        return None
    if len(values) == 1:
        return effective
    semantic = next((assertion.get("expected", {}).get("semantic") for assertion in oracles.get("cases", {}).get(case_id, {}).get("assertions", []) if assertion.get("kind") == "semantic"), {})
    row_count = semantic.get("row_count") if isinstance(semantic, dict) else None
    return effective if row_count == effective else None


def _normalized_title(value):
    if value is None:
        return "Untitled session"
    return str(value).replace("\r", " ").replace("\n", " ").replace("\t", " ")


def _format_updated(value):
    if not isinstance(value, int):
        return ""
    date = datetime.datetime.fromtimestamp(value / 1000, datetime.timezone.utc) + datetime.timedelta(hours=3)
    hour = date.hour % 12 or 12
    marker = "AM" if date.hour < 12 else "PM"
    return f"{date.month}/{date.day}/{date.year}, {hour}:{date.minute:02d}:{date.second:02d} {marker}"


def _try_json(text):
    if not isinstance(text, str):
        return None
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return None


def _section(text: str, start: str, end: str | None) -> str | None:
    start_at = text.find(start)
    if start_at < 0:
        return None
    start_at = text.find("\n", start_at)
    if start_at < 0:
        return None
    body = text[start_at + 1 :]
    if end is not None:
        end_at = body.find(end)
        if end_at < 0:
            return None
        body = body[:end_at]
    return body
