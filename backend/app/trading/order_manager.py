from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timedelta

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.crud import orders as order_crud
from app.db.models.order import OrderStatus
from app.kis.error_codes import KISAPIError, KISRateLimitError, KISTimeoutError
from app.kis.rest.order import KISOrder

logger = logging.getLogger(__name__)

# 시장가 체결 확인: 3초 대기 후 조회, 최대 2회 재시도
_FILL_CHECK_DELAY = 3.0
_FILL_CHECK_RETRIES = 2

_SUBMIT_MAX_RETRIES = 3
_SUBMIT_BASE_DELAY = 1.0

_STALE_TIMEOUT_MINUTES = 5


class OrderManager:
    """Manages order lifecycle: submit, confirm fill, cancel unfilled."""

    def __init__(self, kis_order: KISOrder, mode: str = "MOCK"):
        self._kis = kis_order
        self._mode = mode


    async def _submit_with_retry(
        self,
        coro_factory,
        max_retries: int = _SUBMIT_MAX_RETRIES,
        base_delay: float = _SUBMIT_BASE_DELAY,
    ) -> dict:
        """Call coro_factory() with exponential backoff retry on transient errors."""
        last_exc: Exception | None = None
        for attempt in range(max_retries):
            try:
                return await coro_factory()
            except (httpx.TimeoutException, httpx.ConnectError) as e:
                last_exc = e
                delay = base_delay * (2 ** attempt)
                logger.warning(
                    "Order submit attempt %d/%d failed (network): %s, retry in %.1fs",
                    attempt + 1, max_retries, e, delay,
                )
                await asyncio.sleep(delay)
            except (KISRateLimitError, KISTimeoutError) as e:
                last_exc = e
                delay = base_delay * (2 ** attempt)
                logger.warning(
                    "Order submit attempt %d/%d failed (KIS %s): %s, retry in %.1fs",
                    attempt + 1, max_retries, e.code, e.message, delay,
                )
                await asyncio.sleep(delay)
            except KISAPIError:
                raise
        raise last_exc  # type: ignore[misc]

    async def submit_buy(
        self, db: AsyncSession, stock_id: int, ticker: str, price: int, quantity: int
    ) -> int | None:
        """Submit a buy order. Returns order_id (PENDING). Fill confirmed separately."""
        idempotency_key = f"BUY-{ticker}-{price}-{quantity}-{uuid.uuid4().hex[:8]}"

        order = await order_crud.create_order(
            db,
            stock_id=stock_id,
            mode=self._mode,
            order_type="BUY",
            price=float(price),
            quantity=quantity,
            idempotency_key=idempotency_key,
        )

        try:
            result = await self._submit_with_retry(
                lambda: self._kis.buy_market(ticker, quantity)
            )
            kis_order_no = result.get("order_no", "")
            await order_crud.update_order_status(
                db, order.id, OrderStatus.PENDING.value, kis_order_no=kis_order_no
            )
            return order.id
        except Exception as e:
            logger.error("Buy order failed after retries: %s", e)
            await order_crud.update_order_status(
                db, order.id, OrderStatus.CANCELLED.value
            )
            return None

    async def submit_sell(
        self, db: AsyncSession, stock_id: int, ticker: str, price: int, quantity: int
    ) -> int | None:
        """Submit a sell order. Returns order_id (PENDING). Fill confirmed separately."""
        idempotency_key = f"SELL-{ticker}-{price}-{quantity}-{uuid.uuid4().hex[:8]}"

        order = await order_crud.create_order(
            db,
            stock_id=stock_id,
            mode=self._mode,
            order_type="SELL",
            price=float(price),
            quantity=quantity,
            idempotency_key=idempotency_key,
        )

        try:
            result = await self._submit_with_retry(
                lambda: self._kis.sell_market(ticker, quantity)
            )
            kis_order_no = result.get("order_no", "")
            await order_crud.update_order_status(
                db, order.id, OrderStatus.PENDING.value, kis_order_no=kis_order_no
            )
            return order.id
        except Exception as e:
            logger.error("Sell order failed after retries: %s", e)
            await order_crud.update_order_status(
                db, order.id, OrderStatus.CANCELLED.value
            )
            return None


    async def confirm_fill(self, db: AsyncSession, order_id: int) -> dict | None:
        """Check if a PENDING/PARTIAL order has been filled via KIS 체결조회."""
        order = await order_crud.get_order_by_id(db, order_id)
        if not order or order.status not in (
            OrderStatus.PENDING.value, OrderStatus.PARTIAL.value
        ):
            return None
        if not order.kis_order_no:
            return None

        for attempt in range(_FILL_CHECK_RETRIES):
            await asyncio.sleep(_FILL_CHECK_DELAY)
            try:
                fill = await self._kis.check_order_filled(order.kis_order_no)
                if fill:
                    filled_qty = fill["filled_qty"]
                    filled_price = fill["filled_price"]

                    if filled_qty < order.quantity:
                        new_status = OrderStatus.PARTIAL.value
                    else:
                        new_status = OrderStatus.FILLED.value

                    await order_crud.update_order_status(
                        db, order_id, new_status,
                        filled_quantity=filled_qty,
                    )
                    logger.info(
                        "Order %d confirmed %s: %d/%d주 @ %s원",
                        order_id, new_status, filled_qty, order.quantity,
                        f"{filled_price:,.0f}",
                    )
                    return {
                        "order_id": order_id,
                        "filled_qty": filled_qty,
                        "filled_price": filled_price,
                        "order_type": order.order_type,
                    }
            except Exception as e:
                logger.warning("Fill check attempt %d failed: %s", attempt + 1, e)

        logger.warning("Order %d not yet filled after %d checks", order_id, _FILL_CHECK_RETRIES)
        return None


    async def check_pending_orders(self, db: AsyncSession) -> list[dict]:
        """Check all PENDING + PARTIAL orders for fills. Returns list of confirmed fills."""
        open_orders = await order_crud.get_open_orders(db, self._mode)
        fills = []
        for order in open_orders:
            if not order.kis_order_no:
                continue
            try:
                fill = await self._kis.check_order_filled(order.kis_order_no)
                if fill:
                    filled_qty = fill["filled_qty"]
                    if filled_qty < order.quantity:
                        new_status = OrderStatus.PARTIAL.value
                    else:
                        new_status = OrderStatus.FILLED.value

                    await order_crud.update_order_status(
                        db, order.id, new_status,
                        filled_quantity=filled_qty,
                    )
                    fills.append({
                        "order_id": order.id,
                        "order_type": order.order_type,
                        "filled_qty": filled_qty,
                        "filled_price": fill["filled_price"],
                        "stock_id": order.stock_id,
                    })
                    logger.info("Open order %d confirmed %s", order.id, new_status)
            except Exception as e:
                logger.warning("Failed to check fill for order %d: %s", order.id, e)
        return fills


    async def cancel_stale_pending(
        self, db: AsyncSession, timeout_minutes: int = _STALE_TIMEOUT_MINUTES
    ) -> int:
        """Cancel PENDING/PARTIAL orders older than timeout_minutes."""
        open_orders = await order_crud.get_open_orders(db, self._mode)
        cutoff = datetime.now() - timedelta(minutes=timeout_minutes)
        cancelled = 0
        for order in open_orders:
            if order.created_at and order.created_at.replace(tzinfo=None) < cutoff:
                try:
                    if order.kis_order_no:
                        remaining = order.quantity - order.filled_quantity
                        if remaining > 0:
                            await self._kis.cancel_order(
                                order.kis_order_no, "", remaining,
                            )
                    await order_crud.cancel_order(db, order.id)
                    cancelled += 1
                    logger.info(
                        "Cancelled stale order %d (age > %d min)", order.id, timeout_minutes,
                    )
                except Exception as e:
                    logger.error("Failed to cancel stale order %d: %s", order.id, e)
        if cancelled:
            logger.info("Cancelled %d stale orders (timeout=%d min)", cancelled, timeout_minutes)
        return cancelled

    async def cancel_all_pending(self, db: AsyncSession) -> int:
        """Cancel all open orders (PENDING + PARTIAL): end-of-day cleanup."""
        open_orders = await order_crud.get_open_orders(db, self._mode)
        cancelled = 0
        for order in open_orders:
            try:
                if order.kis_order_no:
                    remaining = order.quantity - order.filled_quantity
                    if remaining > 0:
                        await self._kis.cancel_order(
                            order.kis_order_no, "", remaining,
                        )
                await order_crud.cancel_order(db, order.id)
                cancelled += 1
            except Exception as e:
                logger.error("Failed to cancel order %d: %s", order.id, e)
        logger.info("Cancelled %d open orders", cancelled)
        return cancelled
