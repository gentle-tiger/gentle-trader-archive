from __future__ import annotations

import asyncio
import logging
from dataclasses import asdict
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

import pandas as pd

from app.db.base import get_db, async_session_factory
from app.db.crud import backtests as crud
from app.db.crud import candles as candle_crud
from app.db.crud import stocks as stock_crud
from app.db.models.backtest import BacktestStatus
from app.backtest.engine import BacktestEngine
from app.schemas.backtest import BacktestCreate, BacktestResponse

logger = logging.getLogger(__name__)

router = APIRouter()


async def _execute_backtest(backtest_id: int, params: dict) -> None:
    """Run backtest engine in background and persist results to DB."""
    async with async_session_factory() as db:
        try:
            await crud.update_backtest(db, backtest_id, BacktestStatus.RUNNING.value)
            await db.commit()

            ticker = params.get("ticker")
            if not ticker:
                raise ValueError("ticker is required in params")
            stock = await stock_crud.get_stock_by_ticker(db, ticker)
            if not stock:
                raise ValueError(f"Stock {ticker} not found. Collect data first.")

            timeframe = params.get("timeframe", "1d")
            start_dt = datetime.strptime(params["start_date"], "%Y-%m-%d") if params.get("start_date") else None
            end_dt = datetime.strptime(params["end_date"], "%Y-%m-%d") if params.get("end_date") else None

            candles = await candle_crud.get_candles(
                db,
                stock_id=stock.id,
                timeframe=timeframe,
                start=start_dt,
                end=end_dt,
                limit=10000,
            )
            if not candles:
                raise ValueError(
                    f"No candle data for {ticker} ({timeframe}) "
                    f"between {params.get('start_date')} and {params.get('end_date')}"
                )

            df = pd.DataFrame([
                {
                    "open_time": c.open_time,
                    "open": float(c.open),
                    "high": float(c.high),
                    "low": float(c.low),
                    "close": float(c.close),
                    "volume": int(c.volume),
                }
                for c in candles
            ])

            engine = BacktestEngine(
                initial_capital=params.get("initial_capital", 10_000_000),
                ma_short=params.get("ma_short", 5),
                ma_long=params.get("ma_long", 20),
                take_profit_pct=params.get("take_profit_pct", 3.0),
                stop_loss_pct=params.get("stop_loss_pct", -5.0),
                commission_rate=params.get("commission_rate", 0.00015),
                tax_rate=params.get("tax_rate", 0.0018),
            )
            result = engine.run(df)

            result_dict = asdict(result)
            result_dict.pop("equity_curve", None)
            result_dict["trades"] = [asdict(t) for t in result.trades]

            await crud.update_backtest(
                db, backtest_id, BacktestStatus.COMPLETED.value, results=result_dict
            )
            await db.commit()
            logger.info("Backtest %d completed: return=%.2f%%", backtest_id, result.total_return_pct)

        except Exception as exc:
            logger.exception("Backtest %d failed", backtest_id)
            await crud.update_backtest(
                db, backtest_id, BacktestStatus.FAILED.value, error_message=str(exc)[:500]
            )
            await db.commit()


@router.get("", response_model=list[BacktestResponse])
async def list_backtests(db: AsyncSession = Depends(get_db)):
    return await crud.get_backtests(db)


@router.post("", response_model=BacktestResponse, status_code=201)
async def create_backtest(body: BacktestCreate, db: AsyncSession = Depends(get_db)):
    params = body.model_dump()
    bt = await crud.create_backtest(db, name=body.name, params=params)
    await db.flush()

    asyncio.create_task(_execute_backtest(bt.id, params))
    logger.info("Backtest %d created and execution scheduled", bt.id)
    return bt


@router.get("/{backtest_id}", response_model=BacktestResponse)
async def get_backtest(backtest_id: int, db: AsyncSession = Depends(get_db)):
    bt = await crud.get_backtest(db, backtest_id)
    if not bt:
        raise HTTPException(404, "Backtest not found")
    return bt


@router.delete("/{backtest_id}")
async def delete_backtest(backtest_id: int, db: AsyncSession = Depends(get_db)):
    ok = await crud.delete_backtest(db, backtest_id)
    if not ok:
        raise HTTPException(404, "Backtest not found")
    return {"status": "deleted"}
