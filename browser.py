"""Запуск браузера и связь кнопки TypeOwl со стратегией Python."""

import asyncio
from collections.abc import Callable
from pathlib import Path
from urllib.parse import urlsplit

from playwright.async_api import Page, async_playwright

from student.board import Board, board_key
from student.clue_rules import validate_clue
from student.russian import normalize
from student.vocabulary import CARD_KEYS

GAME = "https://codenames.typeowl.ru"
CLUE_TIMEOUT = 55
Strategy = Callable[[Board], str]


async def attach_button(page: Page, get_clue: Strategy) -> None:
    """Добавить на страницу кнопку, которая получает шифр из Python."""
    lock = asyncio.Lock()
    # Для прежней доски возвращаем сохранённый результат без нового запроса.
    cache = {}

    async def suggest(source: dict[str, object], board: Board) -> dict[str, str]:
        """Вызвать стратегию для текущей доски и проверить ответ перед показом капитану."""
        url = urlsplit(page.url)
        origin = f"{url.scheme}://{url.netloc}"
        if source["frame"] != page.main_frame or origin != GAME:
            return {"error": "Откройте игровую комнату."}
        try:
            key = page.url, board_key(board, CARD_KEYS, normalize)
        except ValueError as error:
            return {"error": str(error)}
        if key in cache:
            return cache[key]
        if lock.locked():
            return {"error": "Дождитесь предыдущей подсказки."}
        async with lock:
            try:
                task = asyncio.to_thread(get_clue, board)
                clue = await asyncio.wait_for(task, timeout=CLUE_TIMEOUT)
                result = {"clue": validate_clue(clue, board)}
            except asyncio.TimeoutError:
                result = {"error": "Истекло время подбора подсказки."}
            except Exception as error:
                print(f"Ошибка get_clue: {error}", flush=True)
                result = {"error": str(error) or "Не удалось получить шифр."}
            cache[key] = result
            return result

    await page.expose_binding("suggestCaptainClue", suggest)
    await page.add_init_script(path=Path(__file__).with_name("button.js"))


async def run(get_clue: Strategy) -> None:
    """Открыть игру в Chromium и обслуживать кнопку до закрытия вкладки."""
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=False)
        page = await browser.new_page(no_viewport=True)
        await attach_button(page, get_clue)
        async with page.expect_event("close", timeout=0):
            await page.goto(GAME, wait_until="domcontentloaded")


def play(get_clue: Strategy) -> None:
    """Запустить браузер из обычного Python-скрипта, передав ему функцию стратегии."""
    asyncio.run(run(get_clue))
