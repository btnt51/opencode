from pathlib import Path
import shutil


def stage(test: str, root: str, package: str) -> Path:
    test_path = Path(test).resolve()
    source = test_path.parent
    repo = source.parents[3]
    destination = Path(root) / "rust/e2e/tests/plugin-tui-http-complete"
    (destination / "plugin").mkdir(parents=True, exist_ok=True)
    shutil.copy2(test_path, destination / "complete.test.ts")
    shutil.copy2(source / "plugin/tui.tsx", destination / "plugin/tui.tsx")
    fixture = destination / "plugin/public-cases.json"
    fixture.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(
        repo / "specs/evidence/rust-m0r2-plugin-success/http-complete-v232/public-cases.json",
        fixture,
    )
    shutil.copy2(
        repo / "specs/evidence/rust-m0r2-plugin-success/http-complete-v232/sdk-projections.json",
        destination / "plugin/sdk-projections.json",
    )

    target = Path(root) / "rust/target/v2-base-upgrade/packages/tui"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.symlink_to(Path(package).resolve(), target_is_directory=True)
    modules = Path(root) / "node_modules"
    if not modules.exists():
        modules.symlink_to(Path(package).resolve() / "node_modules", target_is_directory=True)
    return destination / "complete.test.ts"
