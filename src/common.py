"""Shared I/O and strict validation for the integration module."""
from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
YEARS = tuple(range(2019, 2025))
INCOME_YEARS = (2019, 2021, 2022, 2023, 2024)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_csv(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def write_csv(path, rows, fields):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)


def write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')


def number(value, name, *, nullable=False, allow_zero=False):
    if value is None or str(value).strip() in ('', '.'):
        require(nullable, f'{name}: missing value')
        return None
    try:
        result = float(value)
    except (ValueError, TypeError) as exc:
        raise ValueError(f'{name}: invalid numeric value {value!r}') from exc
    require(math.isfinite(result), f'{name}: non-finite value')
    require(result >= 0 if allow_zero else result > 0, f'{name}: invalid sign')
    return result


def integer(value, name):
    try:
        return int(str(value))
    except (ValueError, TypeError) as exc:
        raise ValueError(f'{name}: expected integer') from exc


def boolean(value, name):
    require(value in ('True', 'False', 0, 1), f'{name}: expected boolean')
    return int(value in ('True', 1))


def cbsa(value):
    value = str(value)
    require(len(value) == 5 and value.isdigit(), f'Invalid CBSA code: {value!r}')
    return value


def unique(rows, fields, label):
    keys = [tuple(row[field] for field in fields) for row in rows]
    require(len(keys) == len(set(keys)), f'{label}: duplicate key {fields}')


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
