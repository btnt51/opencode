from pathlib import Path
import shutil


def stage(test: Path, root: Path, package: Path) -> Path:
    destination = root / "package"
    fixture = destination / "test" / "plugin" / "callbacks.test.ts"
    fixture.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(test, fixture)

    for name, target in (
        ("src", package / "src"),
        ("node_modules", package / "node_modules"),
        ("test/fake", package / "test" / "fake"),
        ("test/fixture", package / "test" / "fixture"),
        ("test/lib", package / "test" / "lib"),
        ("tsconfig.json", package / "tsconfig.json"),
    ):
        link = destination / name
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(target, target_is_directory=target.is_dir())

    (root / "node_modules").symlink_to(package / "node_modules", target_is_directory=True)
    return fixture
