"""Iteration 29 regression: Indian wedding create via the maker with NO request rewrite, place typed right after the time.
Run: cd /app/backend && set -a && . ./.env && set +a && python3 /app/tests/e2e/iw_regress_iter29.py
"""
import asyncio
import sys
from pathlib import Path

sys.argv = ["x", "iw-palace-scroll", "390", "en", "--no-workaround"]
sys.path.insert(0, str(Path(__file__).parent))
import test_indian_wedding_contrast as iw  # noqa: E402

iw.OUT = Path("/app/test_reports/shots/iter29/iw_regress_390")
iw.OUT.mkdir(parents=True, exist_ok=True)


async def fill_event_fast(pg, k):
    exact, area, dress, day, hour = iw.EV[k]
    sec = pg.locator(f"[data-testid=field-event-{k}]")
    await sec.locator(f"[data-testid=when-quick-{day}]").click()
    if await sec.locator(f"[data-testid=when-quick-time-{hour}]").count():
        await sec.locator(f"[data-testid=when-quick-time-{hour}]").click()
    await pg.wait_for_timeout(150)  # type the place right after picking a time
    await sec.locator("[data-testid=field-where]").fill(exact)
    await pg.wait_for_timeout(1500)
    v = await sec.locator("[data-testid=field-where]").input_value()
    iw.step(f"place_kept_after_time_{k}", v == exact, v)
    await pg.keyboard.press("Tab")
    await pg.wait_for_timeout(800)
    if await sec.locator("[data-testid=field-where-area]").count():
        await sec.locator("[data-testid=field-where-area]").fill(area)
    await sec.locator(f"[data-testid=field-event-dress-{k}]").fill(dress)


iw.fill_event = fill_event_fast
asyncio.run(iw.main())
