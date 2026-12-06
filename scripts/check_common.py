"""Comprueba el código común y las copias del catálogo de carreras."""

import argparse
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SERVICES = ("mcp-estudiantes", "mcp-admin")
CAREER_CATALOG = ROOT / "data" / "seed" / "shared" / "carreras.json"
PACKAGED_CATALOG = Path("app/carreras.json")
COMMON_FILES = (
    "app/auth.py",
    "app/chat.py",
    "app/chat_documents.py",
    "app/document_charts.py",
    "app/charts.py",
    "app/conversations.py",
    "app/guards.py",
    "app/log_redaction.py",
    "app/quota.py",
    "app/billing.py",
    "app/career_catalog.py",
    "app/stripe_client.py",
    "app/db.py",
    "app/tool_meta.py",
    "app/tools/account.py",
    "app/models/base.py",
    "requirements.txt",
    "requirements-dev.txt",
    "Dockerfile",
    "pytest.ini",
    "alembic.ini",
    "alembic/env.py",
)
COMMON_GLOBS = ("alembic/versions/*", "requirements*.txt", "tests/*.py")
# Cada herramienta de datos tiene un contrato y pruebas propios de su servicio.
PROJECT_TESTS = {
    "mcp-estudiantes": (
        Path("tests/test_dataset_summary.py"),
        Path("tests/test_analytics_tools.py"),
        Path("tests/test_ml_training.py"),
    ),
    "mcp-admin": (Path("tests/test_admin_indicators.py"),),
}
PROJECT_ASSIGNMENT = re.compile(r"^PROJECT\s*=.*$")
PROJECT_NAME = re.compile(r"\bDuoBot (?:Estudiantes|Administrativo)\b")


def normalized_content(path: Path) -> list[str]:
    return [
        PROJECT_NAME.sub("DuoBot <proyecto>", line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if not PROJECT_ASSIGNMENT.fullmatch(line)
    ]


def check_career_catalogs(services: tuple[Path, ...], sync: bool) -> bool:
    if not CAREER_CATALOG.is_file():
        print(f"Falta el catálogo canónico {CAREER_CATALOG.relative_to(ROOT).as_posix()}.")
        return False

    canonical = CAREER_CATALOG.read_bytes()
    matches = True
    for service in services:
        packaged = service / PACKAGED_CATALOG
        if packaged.is_file() and packaged.read_bytes() == canonical:
            continue
        relative_path = packaged.relative_to(ROOT).as_posix()
        if sync:
            packaged.write_bytes(canonical)
            print(f"Catálogo actualizado en {relative_path}.")
        else:
            print(f"{relative_path}: falta o difiere del catálogo canónico. Usa --sync-career-catalog.")
            matches = False
    return matches


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sync-career-catalog", action="store_true", help="Regenera las dos copias del catálogo.")
    args = parser.parse_args()
    estudiantes, admin = (ROOT / "services" / service for service in SERVICES)
    common_paths = {Path(name) for name in COMMON_FILES}
    for service in (estudiantes, admin):
        for pattern in COMMON_GLOBS:
            common_paths.update(
                path.relative_to(service)
                for path in service.glob(pattern)
                if path.is_file() and path.relative_to(service) not in PROJECT_TESTS[service.name]
            )

    has_drift = not check_career_catalogs((estudiantes, admin), args.sync_career_catalog)
    for relative_path in sorted(common_paths):
        left = estudiantes / relative_path
        right = admin / relative_path
        if not left.is_file() or not right.is_file():
            missing_services = ", ".join(
                path.relative_to(ROOT).as_posix()
                for path in (left, right)
                if not path.is_file()
            )
            print(f"{relative_path.as_posix()}: falta {missing_services}")
            has_drift = True
        elif normalized_content(left) != normalized_content(right):
            print(f"{relative_path.as_posix()}: difiere entre Estudiantes y Administrativo")
            has_drift = True

    if has_drift:
        return 1
    print("El código común coincide entre Estudiantes y Administrativo.")
    print("Las copias de carreras.json coinciden con el catálogo canónico.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
