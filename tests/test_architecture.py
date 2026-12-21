"""Guard the layering rule: ``omniaudio.core`` must never depend on an interface."""

import ast
from pathlib import Path

import omniaudio.core

FORBIDDEN_PREFIXES = ("omniaudio.cli", "omniaudio.gui", "typer", "rich", "PySide6")


def _imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
    return modules


def test_core_does_not_import_interfaces() -> None:
    core_dir = Path(omniaudio.core.__file__).parent
    offenders = {
        f"{path.relative_to(core_dir)} imports {module}"
        for path in core_dir.rglob("*.py")
        for module in _imported_modules(path)
        if module.startswith(FORBIDDEN_PREFIXES)
    }
    assert not offenders, sorted(offenders)
