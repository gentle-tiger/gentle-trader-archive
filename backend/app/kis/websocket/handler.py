from __future__ import annotations

import json
import logging

from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad

from app.kis.websocket.models import KISRealtimeTick

logger = logging.getLogger(__name__)


def decrypt_aes(key: str, iv: str, data: str) -> str:
    """Decrypt AES-256-CBC encrypted KIS WebSocket data."""
    cipher = AES.new(
        key.encode("utf-8"),
        AES.MODE_CBC,
        iv.encode("utf-8"),
    )
    decrypted = unpad(
        cipher.decrypt(bytes.fromhex(data)),
        AES.block_size,
    )
    return decrypted.decode("utf-8")


def parse_kis_message(raw: str, aes_key: str = "", aes_iv: str = "") -> list[KISRealtimeTick]:
    """Parse a raw KIS WebSocket message into tick objects."""
    ticks: list[KISRealtimeTick] = []

    if raw.startswith("{"):
        try:
            msg = json.loads(raw)
            header = msg.get("header", {})
            body = msg.get("body", {})

            tr_id = header.get("tr_id", "")
            if tr_id == "PINGPONG":
                logger.debug("KIS PINGPONG received")
                return ticks

            rt_cd = body.get("rt_cd", "")
            if rt_cd:
                msg1 = body.get("msg1", "")
                logger.info("KIS subscribe response: %s (rt_cd=%s)", msg1, rt_cd)
                output = body.get("output", {})
                if output.get("key"):
                    logger.info("Received AES key for encrypted data")

            return ticks
        except json.JSONDecodeError:
            pass

    parts = raw.split("|")
    if len(parts) < 4:
        return ticks

    encrypted = parts[0]
    tr_id = parts[1]
    count = int(parts[2])
    body = parts[3]

    if encrypted == "1" and aes_key and aes_iv:
        try:
            body = decrypt_aes(aes_key, aes_iv, body)
        except Exception:
            logger.error("Failed to decrypt KIS message")
            return ticks

    records = body.split("^")
    for record in records:
        # For H0STCNT0 (체결가), fields are pipe-separated
        if tr_id in ("H0STCNT0",):
            field_list = record.split("~") if "~" in record else [record]
            for fl in field_list:
                sub_fields = fl.split("|") if "|" in fl else fl.split("^")
                if len(sub_fields) >= 3:
                    try:
                        ticks.append(KISRealtimeTick.from_raw(sub_fields))
                    except (ValueError, IndexError) as e:
                        logger.warning("Failed to parse tick: %s", e)

    return ticks
