import asyncio
from types import SimpleNamespace

from goldbot.bot import App
from goldbot.health import market_stalled, stall_reason


def test_short_idle_is_fine():
    assert not market_stalled(20, 15, "", 0)


def test_long_broadcast_is_not_a_failure():
    assert not market_stalled(400, 15, "рассылка сигнала #5", 380)


def test_broadcast_stuck_too_long_is_a_failure():
    assert market_stalled(1500, 15, "рассылка сигнала #5", 1300)


def test_hang_elsewhere_is_a_failure():
    assert market_stalled(400, 15, "запрос цены", 380)


def test_reason_shows_error_or_stage():
    assert stall_reason("TimeoutError: x", "запрос цены", 60) == "Последняя ошибка: TimeoutError: x"
    assert "«запрос свечей 5min» уже 6 мин" in stall_reason("", "запрос свечей 5min", 360)
    assert stall_reason("", "", 0).startswith("Ошибок нет")


def test_photo_uploaded_once_then_sent_by_file_id():
    calls = []

    async def send_photo(uid, photo, **kw):
        calls.append(photo)
        return SimpleNamespace(photo=[SimpleNamespace(file_id="small"), SimpleNamespace(file_id="FID")])

    bot = SimpleNamespace(bot=SimpleNamespace(send_photo=send_photo))
    img, ids = b"png", {}

    async def run():
        for u in (1, 2, 3):
            await App.send_photo_cached(bot, ids, u, img, "s.png", caption="c")
    asyncio.run(run())
    assert not isinstance(calls[0], str) and calls[1:] == ["FID", "FID"]
