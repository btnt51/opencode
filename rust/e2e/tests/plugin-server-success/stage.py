from pathlib import Path
import shutil


def stage(test: Path, root: Path, package: Path) -> Path:
    source = Path(test).resolve()
    destination_root = Path(root).resolve()
    core = Path(package).resolve()
    tests = destination_root / "rust" / "e2e" / "tests" / "plugin-server-success"
    tests.mkdir(parents=True, exist_ok=True)

    staged_test = tests / source.name
    if staged_test.exists() or staged_test.is_symlink():
        raise FileExistsError(staged_test)
    shutil.copy2(source, staged_test)

    links = {
        destination_root / "rust" / "packages" / "core": core,
        destination_root / "node_modules" / "@opencode" / "core": core,
        destination_root / "node_modules" / "effect": core / "node_modules" / "effect",
    }
    for name in ("plugin", "schema"):
        target = core / "node_modules" / "@opencode" / name
        if target.exists():
            links[destination_root / "node_modules" / "@opencode" / name] = target.resolve()

    for link, target in links.items():
        link.parent.mkdir(parents=True, exist_ok=True)
        if link.exists() or link.is_symlink():
            raise FileExistsError(link)
        link.symlink_to(target, target_is_directory=True)

    return staged_test
