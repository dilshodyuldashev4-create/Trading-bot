"""Оповещения о цене: подписчик задаёт цену золота, бот пишет, когда цена до неё дойдёт.

Идея — из открытого Telegram-Crypto-Alerts (MIT); код свой. Направление определяется при создании:
цель выше текущей цены — ждём рост до неё, ниже — падение. Срабатывает один раз и удаляется.
"""
from __future__ import annotations

from .lots import parse_capital

MAX_ALERTS = 5          # активных оповещений на подписчика
MAX_DIST = 0.25         # цель не дальше 25 % от текущей цены (защита от опечаток вроде 43000)


def parse_target(text: str | None, price: float | None) -> float | None:
    """Цена из текста подписчика ('4300', '4 300', '4300,5', '$4300.50'). None — не число или слишком далеко
    от текущей цены (если она известна)."""
    v = parse_capital(text)
    if v is None or v <= 0:
        return None
    if price and abs(v - price) > MAX_DIST * price:
        return None
    return round(v, 2)


def is_above(target: float, price: float) -> bool:
    """True — ждём рост до цели, False — падение."""
    return target >= price


def hit(alert: dict, price: float) -> bool:
    return price >= alert["price"] if alert["above"] else price <= alert["price"]


def due(alerts: list[dict], price: float | None) -> list[dict]:
    """Оповещения, цена которых достигнута."""
    if not price:
        return []
    return [a for a in alerts if hit(a, price)]
