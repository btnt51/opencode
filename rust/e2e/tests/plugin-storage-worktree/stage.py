from __future__ import annotations

import os
import shutil
from pathlib import Path


def stage(test: Path, root: Path, package: Path) -> Path:
    """Stage one test file in an isolated package mirror without modifying the source package."""
    test = Path(test)
    root = Path(root)
    package = Path(package)
    if not test.is_absolute() or not root.is_absolute() or not package.is_absolute():
        raise ValueError("test, root, and package must be absolute paths")
    if not test.is_file():
        raise ValueError("test must be an existing file")
    if not root.is_dir() or root.is_symlink() or root.resolve() != root:
        raise ValueError("root must be an existing, owned directory without symlink components")
    if any(root.iterdir()):
        raise ValueError("root must be fresh and empty")
    if not package.is_dir():
        raise ValueError("package must be an existing read-only package directory")
    effect = package / "node_modules" / "effect"
    if not os.path.lexists(effect):
        raise ValueError("package/node_modules/effect must exist")

    test_file = root / "rust" / "e2e" / "tests" / "plugin-storage-worktree" / "state.test.ts"
    core_mirror = root / "rust" / "packages" / "core"
    core_module = root / "node_modules" / "@opencode" / "core"
    effect_module = root / "node_modules" / "effect"
    destinations = (test_file, core_mirror, core_module, effect_module)
    if any(os.path.lexists(destination) for destination in destinations):
        raise FileExistsError("staging destination already exists under the owned root")

    test_file.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(test, test_file)
    core_mirror.parent.mkdir(parents=True, exist_ok=True)
    core_mirror.symlink_to(package, target_is_directory=True)
    core_module.parent.mkdir(parents=True, exist_ok=True)
    core_module.symlink_to(package, target_is_directory=True)
    effect_module.parent.mkdir(parents=True, exist_ok=True)
    effect_module.symlink_to(effect, target_is_directory=True)
    return test_file
