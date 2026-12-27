#!/usr/bin/env python3
"""Проверка целостности и структуры сохранённых материалов OCN-05."""

import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sys


ROOT = Path(__file__).resolve().parent
CLIENT = "5eea4fc5a5172a15e5a4863ec2d9895ddbcb7d683563a209c991f19c50e35441"
ARCHIVE = "af911f10ea5e97fcba0e6a3eea1730b824cffdfc82c368387e2ea67daa17356d"
SETS = {
    "native": 11, "cap": 5, "public": 17, "jobs-api": 2,
    "stats-api": 9, "jobs": 5, "tui": 4, "tui-reopen": 1,
    "read-permission": 1, "bridge": 15, "placement": 1, "m3": 2,
    "compact": 12,
}
OBSERVATIONS = {
    "models", "text", "ptyread", "cli", "pty", "esc", "reject",
    "jobs-pty", "stats-cli", "prices", "prices-repeat", "charge",
    "upgrade", "cp", "live",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def object_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "Повторяющийся ключ JSON")
        result[key] = value
    return result


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=object_pairs)


def digest(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def nonempty(value):
    return (
        isinstance(value, str) and bool(value.strip())
        or isinstance(value, (dict, list)) and bool(value)
    )


def verify():
    manifest = read_json(ROOT / "manifest.json")
    require(isinstance(manifest, dict), "Манифест должен быть объектом")
    require(type(manifest.get("schema_version")) is int and manifest["schema_version"] == 1,
            "Неверная версия схемы")
    require(digest(manifest.get("server_sha256")), "Неверный SHA-256 сервера")
    require(manifest.get("client_sha256") == CLIENT, "Не совпадает закреплённый клиент")
    files = manifest.get("files")
    require(isinstance(files, dict), "Не задан список файлов")
    required = {"identity.json", "matrix.json", "stats.json"} | {
        f"runs/{name}.json" for name in SETS.keys() | OBSERVATIONS
    }
    require(required <= files.keys(), "Не хватает обязательных материалов")
    paths = {}
    for name, checksum in files.items():
        relative = PurePosixPath(name)
        require(name and not relative.is_absolute() and ".." not in relative.parts
                and str(relative) == name and "\\" not in name,
                "Недопустимый относительный путь")
        path = (ROOT / name).resolve()
        require(path.is_relative_to(ROOT) and path != ROOT / "manifest.json",
                "Путь выходит за каталог или ссылается на манифест")
        require(digest(checksum), "Неверный SHA-256 в списке файлов")
        require(path.is_file(), "Отсутствует записанный файл")
        require(hashlib.sha256(path.read_bytes()).hexdigest() == checksum,
                "Контрольная сумма файла не совпадает")
        paths[name] = path

    identity = read_json(paths["identity.json"])
    require(isinstance(identity, dict), "Идентификация должна быть объектом")
    require(identity.get("server_sha256") == manifest["server_sha256"]
            and identity.get("client_sha256") == CLIENT
            and identity.get("archive_sha256") == ARCHIVE,
            "Не совпадает идентификация файлов")
    matrix = read_json(paths["matrix.json"])
    require(isinstance(matrix, dict) and all(
        isinstance(matrix.get(f"OQ-{number:02}"), str)
        and matrix[f"OQ-{number:02}"].strip() for number in range(1, 9)
    ), "Матрица критериев неполна")
    stats = read_json(paths["stats.json"])
    require(isinstance(stats, dict) and isinstance(stats.get("cli"), list)
            and len(stats["cli"]) == 8, "Нужно восемь записей CLI stats")
    for item in stats["cli"]:
        require(isinstance(item, dict) and isinstance(item.get("args"), list)
                and all(isinstance(arg, str) for arg in item["args"])
                and isinstance(item.get("output"), (dict, str))
                and type(item.get("exit")) is int and item["exit"] == 0,
                "Неверная запись CLI stats")

    runs = {name for name in files if name.startswith("runs/") and name.endswith(".json")}
    require(all(path.relative_to(ROOT).as_posix() in runs for path in (ROOT / "runs").rglob("*.json")),
            "Есть записи запусков вне манифеста")
    for name in sorted(runs):
        run = read_json(paths[name])
        require(isinstance(run, dict), "Запись запуска должна быть объектом")
        identifier = PurePosixPath(name).stem
        require(name == f"runs/{identifier}.json" and run.get("id") == identifier,
                "Идентификатор запуска не совпадает с путём")
        require(run.get("server_sha256") == manifest["server_sha256"]
                and run.get("client_sha256") == CLIENT, "Запуск относится к другой паре файлов")
        require(type(run.get("exit")) is int and run["exit"] == 0,
                "Запуск не завершился успешно")
        cleanup = run.get("cleanup")
        require(isinstance(cleanup, dict) and cleanup.get("remaining") == []
                and cleanup.get("removed") is True, "Не подтверждена очистка запуска")
        require(run.get("interfaces") == ["lo"] and run.get("default_routes") == [],
                "Неверная запись сетевой изоляции")
        require(nonempty(run.get("observations")), "Нет наблюдений запуска")
        if identifier in SETS:
            require(type(run.get("passed")) is int and run["passed"] == SETS[identifier],
                    "Не совпадает число пройденных проверок набора")
    print(f"Целостность и структура подтверждены: файлов {len(files)}, запусков {len(runs)}.")
    print("Смысл результатов и подлинность релиза не проверялись.")


if __name__ == "__main__":
    try:
        verify()
    except (OSError, ValueError, TypeError, RecursionError):
        print("Проверка не пройдена: материалы отсутствуют, повреждены или не соответствуют схеме.",
              file=sys.stderr)
        sys.exit(1)
