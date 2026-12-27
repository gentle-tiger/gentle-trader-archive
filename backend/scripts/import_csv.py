"""Import CSV candle data into the PostgreSQL candles table."""

from __future__ import annotations

import asyncio
import csv
import sys
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.base import async_session_factory, engine
from app.db.models.candle import Candle
from app.db.models.stock import Stock


CSV_DIR = Path(__file__).resolve().parents[2] / "CSV"

FILES = [
    ("SK하이닉스_일봉_전체.csv", "D"),
    ("SK하이닉스_주봉_전체.csv", "W"),
    ("SK하이닉스_월봉_전체.csv", "M"),
    ("SK하이닉스_000660_5분봉_20240307_20260220.csv", "5m"),
    ("SK하이닉스_000660_10분봉_20240307_20260220.csv", "10m"),
    ("SK하이닉스_000660_30분봉_20240307_20260220.csv", "30m"),
    ("SK하이닉스_000660_60분봉_20240307_20260220.csv", "60m"),
]

TICKER = "000660"
STOCK_NAME = "SK하이닉스"
MARKET = "KRX"
BATCH_SIZE = 1000


async def get_or_create_stock(session: AsyncSession) -> int:
    """Return stock_id for the given ticker, creating the row if needed."""
    result = await session.execute(
        select(Stock.id).where(Stock.ticker == TICKER)
    )
    stock_id = result.scalar_one_or_none()

    if stock_id is not None:
        print(f"[INFO] Found existing stock: ticker={TICKER}, id={stock_id}")
        return stock_id

    stock = Stock(ticker=TICKER, name=STOCK_NAME, market=MARKET, is_active=True)
    session.add(stock)
    await session.flush()
    print(f"[INFO] Created new stock: ticker={TICKER}, id={stock.id}")
    return stock.id


def parse_csv(filepath: Path) -> list[dict]:
    """Read a CSV file and return a list of row dicts."""
    rows: list[dict] = []
    with open(filepath, encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    return rows


def build_record(row: dict, stock_id: int, timeframe: str) -> dict:
    """Convert a CSV row dict into a candle insert dict."""
    open_time_str = row["candleTime"].strip()
    # Parse the datetime; CSV has format "YYYY-MM-DD HH:MM:SS"
    open_time = datetime.strptime(open_time_str, "%Y-%m-%d %H:%M:%S").replace(
        tzinfo=timezone.utc
    )

    return {
        "stock_id": stock_id,
        "timeframe": timeframe,
        "open_time": open_time,
        "open": float(row["openingPrice"]),
        "high": float(row["highPrice"]),
        "low": float(row["lowPrice"]),
        "close": float(row["tradePrice"]),
        "volume": int(float(row["candleAccTradeVolume"])),
    }


async def import_file(
    session: AsyncSession, filepath: Path, timeframe: str, stock_id: int
) -> int:
    """Import a single CSV file. Returns number of rows inserted."""
    print(f"\n[IMPORT] {filepath.name}  (timeframe={timeframe})")

    rows = parse_csv(filepath)
    print(f"  CSV rows read: {len(rows)}")

    total_imported = 0

    for batch_start in range(0, len(rows), BATCH_SIZE):
        batch = rows[batch_start : batch_start + BATCH_SIZE]
        records = [build_record(r, stock_id, timeframe) for r in batch]

        stmt = pg_insert(Candle).values(records)
        stmt = stmt.on_conflict_do_nothing(
            constraint="uq_candle"
        )
        result = await session.execute(stmt)
        inserted = result.rowcount if result.rowcount else 0
        total_imported += inserted

        batch_end = min(batch_start + BATCH_SIZE, len(rows))
        print(f"  Batch {batch_start+1}-{batch_end}: {inserted} rows inserted")

    await session.commit()
    print(f"  Total imported for {timeframe}: {total_imported}")
    return total_imported


async def main() -> None:
    print("=" * 60)
    print("CSV Candle Data Importer")
    print("=" * 60)

    async with async_session_factory() as session:
        stock_id = await get_or_create_stock(session)
        await session.commit()

    grand_total = 0

    for filename, timeframe in FILES:
        filepath = CSV_DIR / filename
        if not filepath.exists():
            print(f"[ERROR] File not found: {filepath}")
            continue

        async with async_session_factory() as session:
            count = await import_file(session, filepath, timeframe, stock_id)
            grand_total += count

    print("\n" + "=" * 60)
    print("Verification: row counts in candles table")
    print("=" * 60)

    async with async_session_factory() as session:
        for _, timeframe in FILES:
            result = await session.execute(
                select(text("count(*)"))
                .select_from(Candle.__table__)
                .where(Candle.stock_id == stock_id, Candle.timeframe == timeframe)
            )
            count = result.scalar_one()
            print(f"  timeframe={timeframe}: {count} rows")

        result = await session.execute(
            select(text("count(*)"))
            .select_from(Candle.__table__)
            .where(Candle.stock_id == stock_id)
        )
        total = result.scalar_one()
        print(f"  TOTAL: {total} rows")

    await engine.dispose()
    print(f"\nDone. Grand total inserted this run: {grand_total}")


if __name__ == "__main__":
    asyncio.run(main())
