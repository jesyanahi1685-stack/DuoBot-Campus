"""Lee el panel sintético de Administrativo y comprueba los artefactos JSON."""

import argparse
import csv
import io
import json
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from importlib.metadata import version
from math import isfinite
from pathlib import Path
from platform import python_version


ROOT = Path(__file__).resolve().parents[1]
SEED = 43
YEARS = range(2014, 2026)
CAREERS = tuple(f"{number:02d}" for number in range(1, 11))
MONTHS = range(1, 13)
COUNTS = (
    "applications", "admitted", "new_enrollments", "total_enrollment", "dropouts",
    "graduates", "capacity", "scholarships", "teachers",
)
MONEY = ("budget_mxn", "expenses_mxn")
COLUMNS = ("record_id", "career_id", "career", "year", "month", "period", *COUNTS, *MONEY)
SCIENTIFIC_PACKAGES = (
    "scikit-learn", "numpy", "scipy", "joblib", "threadpoolctl", "narwhals", "cloudpickle",
)
CENT = Decimal("0.01")


@dataclass(frozen=True)
class Indicator:
    record_id: int
    career_id: str
    year: int
    month: int
    applications: int
    budget_mxn: Decimal
    expenses_mxn: Decimal


def read_panel(source: Path, catalog: Path) -> tuple[list[Indicator], dict]:
    """Comprueba identificadores, tipos, catálogo y cobertura mensual completa."""
    careers = json.loads(catalog.read_text(encoding="utf-8"))
    names = {entry["career_id"]: entry["career"] for entry in careers}
    if tuple(sorted(names)) != CAREERS or len(careers) != len(CAREERS):
        raise ValueError("El catálogo debe incluir exactamente las diez carreras administrativas.")

    content = source.read_bytes()
    reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig")))
    if tuple(reader.fieldnames or ()) != COLUMNS:
        raise ValueError("El CSV no tiene el esquema administrativo esperado.")

    records = {}
    ids = set()
    for row in reader:
        try:
            if None in row or any(value is None or not value.strip() for value in row.values()):
                raise ValueError("campos ausentes o extra")
            record_id, year, month = (int(row[key]) for key in ("record_id", "year", "month"))
            career_id = row["career_id"]
            key = (year, month, career_id)
            if year not in YEARS or month not in MONTHS or names.get(career_id) != row["career"]:
                raise ValueError("periodo o carrera inválidos")
            if row["period"] != f"{year}-{1 if month <= 6 else 2}":
                raise ValueError("semestre inconsistente")
            if key in records or record_id in ids:
                raise ValueError("clave duplicada")
            counts = [int(row[name]) for name in COUNTS]
            amounts = [Decimal(row[name]) for name in MONEY]
            if any(value < 0 for value in counts):
                raise ValueError("conteo negativo")
            if any(
                not value.is_finite() or value < 0 or value.quantize(CENT) != value
                for value in amounts
            ):
                raise ValueError("importe no válido")
        except (ValueError, InvalidOperation) as exc:
            raise ValueError(f"Fila {reader.line_num}: datos administrativos inválidos.") from exc
        ids.add(record_id)
        records[key] = (
            Indicator(record_id, career_id, year, month, counts[0], *amounts),
            [record_id, career_id, names[career_id], year, month, row["period"],
             *counts, *(format(abs(value).quantize(CENT), "f") for value in amounts)],
        )

    expected_size = len(YEARS) * len(MONTHS) * len(CAREERS)
    if len(records) != expected_size or ids != set(range(1, expected_size + 1)):
        raise ValueError("El panel debe contener las 1,440 filas mensuales sin huecos.")
    ordered = [records[key] for key in sorted(records)]
    return [record for record, _ in ordered], {
        "rows": len(ordered),
        "raw_sha256": sha256(content).hexdigest(),
        "normalized_sha256": sha256(json_bytes([list(COLUMNS), *[row for _, row in ordered]])).hexdigest(),
    }


def training_arguments(description: str) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--csv", type=Path, default=ROOT / "data/raw/administrativo.csv")
    parser.add_argument("--catalog", type=Path, default=ROOT / "data/seed/shared/carreras.json")
    parser.add_argument("--output-dir", type=Path, required=True, help="Directorio para el resultado del entrenamiento.")
    return parser.parse_args()


def training_versions() -> dict:
    return {"python": python_version(), **{name: version(name) for name in SCIENTIFIC_PACKAGES}}


def json_bytes(value) -> bytes:
    return (json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def write_json(path: Path, value, *, pretty: bool = False) -> dict:
    content = (
        (json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
        if pretty else json_bytes(value)
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_bytes(content)
    temporary.replace(path)
    return {"file": path.name, "bytes": len(content), "sha256": sha256(content).hexdigest()}


def read_verified_json(payload: bytes, expected_sha256: str) -> dict:
    if sha256(payload).hexdigest() != expected_sha256:
        raise ValueError("La huella del artefacto no coincide.")
    result = json.loads(payload)
    if not isinstance(result, dict):
        raise ValueError("El artefacto debe ser un objeto JSON.")
    return result


def verify_written_json(path: Path, expected_sha256: str) -> dict:
    payload = path.read_bytes()
    result = read_verified_json(payload, expected_sha256)
    try:
        read_verified_json(payload + b" ", expected_sha256)
    except ValueError:
        return result
    raise ValueError("La comprobación aceptó un artefacto alterado.")


def finite_number(value) -> bool:
    return type(value) in (int, float) and isfinite(value)


def valid_sha256(value) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None
