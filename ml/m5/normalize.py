"""Exact source validation and bounded calendar/price lookup for M5 research."""

import re
import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Self

from ml.m5.dataset import (
    CALENDAR_COLUMNS, PRICE_COLUMNS, SALES_IDS, DatasetError, SeriesKey,
    csv_records, read_header, require_columns, sales_days, valid_identifier,
)
from ml.m5.inspect import MAX_EXACT_INTEGER, iso_date


PRICE_SCALE = 4
PRICE_BATCH_ROWS = 10_000
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def integer(value: str, minimum: int, maximum: int, context: str) -> int:
    if not value.isascii() or not value.isdecimal() or len(value) > 19:
        raise DatasetError(f"Invalid whole integer in {context}.")
    result = int(value)
    if not minimum <= result <= maximum:
        raise DatasetError(f"Integer outside supported range in {context}.")
    return result


def identifier(value: str, context: str) -> str:
    if not valid_identifier(value) or not value.isprintable() or any(character.isspace() for character in value):
        raise DatasetError(f"Invalid or missing identifier in {context}.")
    return value


@dataclass(frozen=True)
class Series:
    source_id: str
    item_id: str
    department_id: str
    category_id: str
    store_id: str
    state_id: str

    @property
    def key(self) -> SeriesKey:
        return self.store_id, self.item_id

    @property
    def series_id(self) -> str:
        return f"{self.item_id}_{self.store_id}"

    @property
    def identity(self) -> tuple[str, ...]:
        return self.item_id, self.department_id, self.category_id, self.store_id, self.state_id

    def fields(self) -> dict[str, str]:
        return {"series_id": self.series_id, "source_id": self.source_id, "item_id": self.item_id,
                "store_id": self.store_id, "category_id": self.category_id,
                "department_id": self.department_id, "state_id": self.state_id}


@dataclass(frozen=True)
class SalesFile:
    path: Path
    split: str
    columns: tuple[str, ...]
    days: tuple[str, ...]
    id_positions: tuple[int, ...]
    day_positions: tuple[int, ...]

    @classmethod
    def open(cls, path: Path, split: str) -> Self:
        columns = read_header(path)
        days = sales_days(path, columns)
        return cls(path, split, columns, days, tuple(columns.index(name) for name in SALES_IDS),
                   tuple(columns.index(day) for day in days))

    def records(self) -> Iterator[tuple[Series, list[str]]]:
        for line, row in csv_records(self.path, self.columns):
            context = f"{self.path.name}, record {line}"
            meta = Series(*(identifier(row[pos], context) for pos in self.id_positions))
            if meta.source_id != f"{meta.series_id}_{self.split}":
                raise DatasetError(f"Source ID/pair mismatch in {context}.")
            yield meta, row

    def quantities(self, row: list[str]) -> list[int]:
        source_id = row[self.id_positions[0]]
        return [integer(row[pos], 0, MAX_EXACT_INTEGER, f"{self.path.name} {source_id} {self.columns[pos]}")
                for pos in self.day_positions]


def series_catalog(sales: SalesFile) -> dict[SeriesKey, Series]:
    catalog = {}
    ids = set()
    hierarchy = {"item": {}, "department": {}, "store": {}}
    for meta, _ in sales.records():
        if meta.key in catalog or meta.source_id in ids:
            raise DatasetError(f"Duplicate sales series in {sales.path.name}: {meta.source_id}.")
        relationships = (
            ("item", meta.item_id, (meta.category_id, meta.department_id)),
            ("department", meta.department_id, meta.category_id),
            ("store", meta.store_id, meta.state_id),
        )
        for level, key, value in relationships:
            if hierarchy[level].setdefault(key, value) != value:
                raise DatasetError(f"Inconsistent {level} hierarchy in {sales.path.name}: {key}.")
        catalog[meta.key] = meta
        ids.add(meta.source_id)
    if not catalog:
        raise DatasetError(f"No sales rows in {sales.path.name}.")
    return catalog


def event_fields(row: dict[str, str], slot: int) -> dict:
    name, kind = row[f"event_name_{slot}"], row[f"event_type_{slot}"]
    for value in (name, kind):
        if value and (not valid_identifier(value) or not value.isprintable()):
            raise DatasetError(f"Malformed calendar event at {row['d']}.")
    status = "present" if name and kind else "unknown" if name or kind else "absent"
    return {f"event_name_{slot}": name or None, f"event_type_{slot}": kind or None,
            f"event_status_{slot}": status}


def normalize_calendar(path: Path) -> dict[str, dict]:
    columns = read_header(path)
    require_columns(path, columns, CALENDAR_COLUMNS)
    result, dates = {}, set()
    for _, values in csv_records(path, columns):
        row = dict(zip(columns, values, strict=True))
        day = row["d"]
        parsed_date = iso_date(row["date"])
        if not re.fullmatch(r"d_[1-9][0-9]*", day) or parsed_date is None:
            raise DatasetError(f"Invalid day identifier or date in {path.name}: {day}.")
        when = date.fromisoformat(parsed_date)
        if day in result or when in dates:
            raise DatasetError(f"Duplicate calendar day or date: {day}.")
        week = integer(row["wm_yr_wk"], 1, 2**31 - 1, day)
        weekday = WEEKDAYS[when.weekday()]
        wday = integer(row["wday"], 1, 7, day)
        month = integer(row["month"], 1, 12, day)
        year = integer(row["year"], 1, 9999, day)
        if (row["weekday"], wday, month, year) != (weekday, (when.weekday() + 2) % 7 + 1, when.month, when.year):
            raise DatasetError(f"Calendar fields disagree with the date at {day}.")
        result[day] = {"day_id": day, "date": when, "wm_yr_wk": week, "weekday": weekday,
                       "wday": wday, "month": month, "year": year,
                       **event_fields(row, 1), **event_fields(row, 2),
                       **{name: bool(integer(row[name], 0, 1, f"{day} {name}"))
                          for name in ("snap_CA", "snap_TX", "snap_WI")}}
        dates.add(when)
    if not result:
        raise DatasetError("Calendar has no data rows.")
    first = result.get("d_1")
    if first is None:
        raise DatasetError("Calendar must contain d_1.")
    week_counts = {}
    previous_week = None
    for index in range(1, len(result) + 1):
        day = f"d_{index}"
        record = result.get(day)
        if record is None or record["date"] != first["date"] + timedelta(days=index - 1):
            raise DatasetError(f"Calendar dates and day IDs are not consecutive at {day}.")
        week = record["wm_yr_wk"]
        if week != previous_week and week in week_counts:
            raise DatasetError(f"Calendar week {week} is not contiguous.")
        week_counts[week] = week_counts.get(week, 0) + 1
        if week_counts[week] > 7:
            raise DatasetError(f"Calendar week {week} contains more than seven dates.")
        previous_week = week
    return result


def price_units(value: str, context: str) -> int | None:
    if value == "":
        return None
    if not re.fullmatch(r"[0-9]{1,14}(?:\.[0-9]{1,4})?", value):
        raise DatasetError(f"Invalid nonnegative decimal price in {context}.")
    return int(Decimal(value).scaleb(PRICE_SCALE))


def index_prices(connection: sqlite3.Connection, path: Path, selected: set[SeriesKey],
                 weeks: set[int], expected_rows: int) -> dict:
    """Disk-backed unique index for selected historical weekly prices."""
    columns = read_header(path)
    require_columns(path, columns, PRICE_COLUMNS)
    positions = [columns.index(name) for name in PRICE_COLUMNS]
    connection.execute("PRAGMA cache_size = -8192")
    connection.execute("CREATE TABLE prices (store TEXT, item TEXT, week INTEGER, price INTEGER, "
                       "PRIMARY KEY (store, item, week)) WITHOUT ROWID")
    batch = []
    scanned = matched = 0
    with connection:
        try:
            for line, row in csv_records(path, columns):
                scanned += 1
                store, item, raw_week, raw_price = (row[pos] for pos in positions)
                if (store, item) not in selected:
                    continue
                context = f"{path.name}, record {line}"
                week = integer(raw_week, 1, 2**31 - 1, context)
                if week not in weeks:
                    continue
                batch.append((store, item, week, price_units(raw_price, context)))
                matched += 1
                if len(batch) == PRICE_BATCH_ROWS:
                    connection.executemany("INSERT INTO prices VALUES (?, ?, ?, ?)", batch)
                    batch.clear()
            connection.executemany("INSERT INTO prices VALUES (?, ?, ?, ?)", batch)
        except sqlite3.IntegrityError as exc:
            raise DatasetError("Duplicate selected product/store/week price key.") from exc
    if scanned != expected_rows:
        raise DatasetError("Price source row count differs from the verified inspection.")
    return {"scanned_rows": scanned, "selected_relevant_rows": matched}


def series_prices(connection: sqlite3.Connection, key: SeriesKey) -> dict[int, Decimal | None]:
    rows = connection.execute("SELECT week, price FROM prices WHERE store = ? AND item = ?", key)
    return {week: Decimal(price).scaleb(-PRICE_SCALE) if price is not None else None for week, price in rows}
