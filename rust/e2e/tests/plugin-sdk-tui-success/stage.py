from pathlib import Path
import shutil


def stage(test: Path, root: Path, package: Path) -> Path:
    test = test.resolve()
    root = root.resolve()
    package = package.resolve()

    staged_test = root / "rust/e2e/tests/plugin-sdk-tui-success" / test.name
    staged_test.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(test, staged_test)
    staged_plugin = staged_test.parent / "plugin"
    shutil.copytree(test.parent / "plugin", staged_plugin, dirs_exist_ok=True)

    staged_package = root / "rust/target/v2-base-upgrade/packages/tui"
    staged_package.parent.mkdir(parents=True, exist_ok=True)
    if staged_package.exists() or staged_package.is_symlink():
        raise FileExistsError(staged_package)
    staged_package.symlink_to(package, target_is_directory=True)

    dependencies = root / "node_modules"
    if not dependencies.exists() and not dependencies.is_symlink():
        dependencies.symlink_to(package / "node_modules", target_is_directory=True)

    plugin_dependencies = staged_plugin / "node_modules"
    plugin_dependencies.mkdir(exist_ok=True)
    zod = plugin_dependencies / "zod"
    if not zod.exists() and not zod.is_symlink():
        zod.symlink_to(
            package.parent.parent / "node_modules/.bun/zod@4.6.7/node_modules/zod",
            target_is_directory=True,
        )

    return staged_test
