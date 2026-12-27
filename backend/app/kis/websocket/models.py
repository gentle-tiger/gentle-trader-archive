from __future__ import annotations

from dataclasses import dataclass


@dataclass
class KISRealtimeTick:
    """Parsed real-time stock tick from KIS WebSocket."""

    ticker: str
    price: int
    change: int
    change_pct: float
    volume: int
    ask_price: int
    bid_price: int
    timestamp: str  # KIS는 "HHMMSS" 또는 "YYYY-MM-DD HH:MM" 형식으로 준다

    @classmethod
    def from_raw(cls, fields: list[str]) -> KISRealtimeTick:
        """Parse pipe-delimited fields from KIS WebSocket message."""
        return cls(
            ticker=fields[0] if len(fields) > 0 else "",
            timestamp=fields[1] if len(fields) > 1 else "",
            price=int(fields[2]) if len(fields) > 2 else 0,
            change=int(fields[4]) if len(fields) > 4 else 0,
            change_pct=float(fields[5]) if len(fields) > 5 else 0.0,
            volume=int(fields[12]) if len(fields) > 12 else 0,
            ask_price=int(fields[6]) if len(fields) > 6 else 0,
            bid_price=int(fields[7]) if len(fields) > 7 else 0,
        )
