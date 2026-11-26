from pathlib import Path
import shutil


def stage(test: Path, root: Path, package: Path) -> Path:
    test = test.resolve()
    root = root.resolve()
    package = package.resolve()
    owned = root / "rust/e2e/tests/plugin-tui-controls"
    owned.mkdir(parents=True, exist_ok=True)

    shutil.copy2(test, owned / test.name)
    sibling = test.parent / "plugin"
    shutil.copytree(sibling, owned / "plugin", dirs_exist_ok=True)

    def link(target: Path, destination: Path) -> None:
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.is_symlink():
            if destination.resolve() == target.resolve():
                return
            destination.unlink()
        elif destination.exists():
            raise FileExistsError(destination)
        destination.symlink_to(target, target_is_directory=True)

    link(package, root / "rust/target/v2-base-upgrade/packages/tui")
    link(package / "node_modules", root / "node_modules")
    return owned / test.name
