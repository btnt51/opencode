"""Stage the public editor-catalog test in an isolated Rust test root."""

from pathlib import Path
import shutil


def stage(test_file: Path, root: Path, package: Path) -> Path:
    test_file = test_file.resolve()
    root = root.resolve()
    package = package.resolve()

    destination = root / "rust/e2e/tests/plugin-editor-catalog/catalog.test.ts"
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"staging file already exists: {destination}")
    shutil.copy2(test_file, destination)

    links = {
        root / "rust/packages/core": package,
        root / "node_modules/@opencode/core": package,
        root / "node_modules/effect": package / "node_modules/effect",
        root / "node_modules/@opencode/schema": package / "node_modules/@opencode/schema",
        root / "node_modules/@opencode/plugin": package / "node_modules/@opencode/plugin",
    }
    for link, target in links.items():
        link.parent.mkdir(parents=True, exist_ok=True)
        if link.is_symlink() and link.resolve() == target.resolve():
            continue
        if link.exists() or link.is_symlink():
            raise FileExistsError(f"staging link already exists: {link}")
        link.symlink_to(target, target_is_directory=True)

    return destination.resolve()
