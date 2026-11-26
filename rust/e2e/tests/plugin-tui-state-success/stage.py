from pathlib import Path
import shutil


def stage(test: Path, root: Path, package: Path) -> Path:
    target = root / "rust/e2e/tests/plugin-tui-state-success"
    target.mkdir(parents=True, exist_ok=True)
    shutil.copy2(test, target / test.name)
    shutil.copytree(test.parent / "plugin", target / "plugin", dirs_exist_ok=True)

    tui_link = root / "rust/target/v2-base-upgrade/packages/tui"
    tui_link.parent.mkdir(parents=True, exist_ok=True)
    tui_link.symlink_to(package, target_is_directory=True)

    (root / "node_modules").symlink_to(package / "node_modules", target_is_directory=True)
    return target / test.name
