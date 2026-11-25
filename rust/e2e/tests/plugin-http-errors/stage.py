from pathlib import Path
import shutil


def stage(test: Path, root: Path, package: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    owned = root / "tests"
    owned.mkdir(parents=True, exist_ok=True)
    staged_test = owned / test.name
    shutil.copyfile(test, staged_test)

    client_link = root / "node_modules" / "@opencode" / "client"
    client_link.parent.mkdir(parents=True, exist_ok=True)
    client_link.symlink_to(package.resolve(), target_is_directory=True)
    return staged_test
