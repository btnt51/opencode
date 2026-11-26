"""Stage the public-contract fixture in an isolated test root."""

import shutil
from pathlib import Path


def stage(test: Path, root: Path, package: Path) -> Path:
    test = test.resolve()
    root = root.resolve()
    package = package.resolve()
    staged = root / "rust/e2e/tests/plugin-domain-success/domain.test.ts"
    staged.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(test, staged)

    (root / "rust/packages").mkdir(parents=True, exist_ok=True)
    (root / "rust/packages/core").symlink_to(package, target_is_directory=True)
    (root / "node_modules/@opencode").mkdir(parents=True, exist_ok=True)
    (root / "node_modules/@opencode/core").symlink_to(package, target_is_directory=True)
    (root / "node_modules/effect").symlink_to(package / "node_modules/effect", target_is_directory=True)
    return staged
