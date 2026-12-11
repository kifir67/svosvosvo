"""Общие шаги установки и запуска на macOS и Windows."""

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import time
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import ProxyHandler, build_opener

PROJECT = Path(__file__).resolve().parents[1]
RUNTIME = PROJECT / ".runtime"
MODEL = "qwen2.5:1.5b"
HOST = "127.0.0.1:11434"
OLLAMA_RELEASE = "https://github.com/ollama/ollama/releases/download/v0.40.21"
OLLAMA_FILES = {
    "darwin": ("ollama-darwin.tgz", "f6eb3742fafa6ed9bfe337ddcb8047a4fc369bb75f4eb4097761624e19c012ac"),
    "amd64": ("ollama-windows-amd64.zip", "fa72024c5efea1161a595d09838e045f2a100feb8ab0c01f4d5b3c9d92c64130"),
    "arm64": ("ollama-windows-arm64.zip", "6cd6e85c7a18a6d18bd16e0396bb920c8edadbdeda35b8cb021b8c4eb05a5d66"),
}


def run_python(*args: str) -> None:
    subprocess.run([sys.executable, *args], cwd=PROJECT, check=True)


def install_browser() -> None:
    try:
        import httpx  # noqa: F401
        from playwright.sync_api import sync_playwright

        with sync_playwright() as playwright:
            if Path(playwright.chromium.executable_path).is_file():
                return
    except (ImportError, OSError):
        pass
    print("Устанавливаю библиотеки и Chromium…", flush=True)
    run_python("setup_bot.py")


def installed_ollama() -> Path:
    filename = "ollama.exe" if os.name == "nt" else "ollama"
    destination = RUNTIME / "ollama"
    local = destination / filename
    if local.is_file():
        return local
    on_path = shutil.which(filename)
    if on_path:
        return Path(on_path)
    if os.name == "nt":
        app = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "Ollama" / filename
        architecture = platform.machine().lower()
    else:
        app = Path("/Applications/Ollama.app/Contents/Resources/ollama")
        architecture = "darwin"
    if app.is_file():
        return app
    if architecture not in OLLAMA_FILES:
        raise RuntimeError(f"Эта архитектура не поддерживается: {architecture}.")

    package, checksum = OLLAMA_FILES[architecture]
    print("Скачиваю Ollama…", flush=True)
    with TemporaryDirectory(dir=RUNTIME) as folder:
        temporary = Path(folder)
        archive = temporary / package
        subprocess.run(
            ["curl", "--fail", "--show-error", "--location", "--retry", "2",
             "--connect-timeout", "15", "--proto", "=https", "--proto-redir", "=https",
             "--output", str(archive), f"{OLLAMA_RELEASE}/{package}"],
            check=True,
        )
        with archive.open("rb") as file:
            if hashlib.file_digest(file, "sha256").hexdigest() != checksum:
                raise RuntimeError("Контрольная сумма скачанного архива Ollama не совпала.")
        extracted = temporary / "ollama"
        if archive.suffix == ".zip":
            with zipfile.ZipFile(archive) as source:
                source.extractall(extracted)
        else:
            with tarfile.open(archive) as source:
                source.extractall(extracted, filter="data")
        if not (extracted / filename).is_file():
            raise RuntimeError("В архиве Ollama отсутствует исполняемый файл.")
        extracted.rename(destination)
    return local


def ollama_api(endpoint: str) -> dict:
    # Запросы к серверу на своём компьютере идут напрямую.
    opener = build_opener(ProxyHandler({}))
    with opener.open(f"http://{HOST}/api/{endpoint}", timeout=2) as response:
        return json.load(response)


def ollama_ready() -> bool:
    try:
        return bool(ollama_api("version").get("version"))
    except (OSError, ValueError):
        return False


def prepare_and_start(setup_only: bool) -> None:
    install_browser()
    ollama = installed_ollama()
    environment = {**os.environ, "OLLAMA_HOST": HOST}
    server = None
    try:
        if not ollama_ready():
            log_path = RUNTIME / "ollama.log"
            with log_path.open("w", encoding="utf-8") as log:
                server = subprocess.Popen([ollama, "serve"], env=environment, stdout=log, stderr=log)
            deadline = time.monotonic() + 30
            while not ollama_ready():
                if server.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError(f"Ollama не запустилась. Журнал: {log_path}")
                time.sleep(1)

        models = ollama_api("tags")["models"]
        downloaded = any(item["name"] == MODEL for item in models)
        if not downloaded:
            print(f"Скачиваю {MODEL}…", flush=True)
            result = subprocess.run([ollama, "pull", MODEL], env=environment)
            if result.returncode:
                raise RuntimeError(
                    "Модель не скачалась. Если в ошибке указан адрес 198.18.x.x, "
                    "выключите VPN с Fake IP или смените сеть и повторите запуск."
                )

        checked = RUNTIME / "verified"
        if setup_only or not downloaded or not checked.is_file():
            print("Проверяю агента…", flush=True)
            run_python("-m", "unittest", "discover", "-s", "tests")
            run_python("agent.py", "--demo")
            run_python("agent.py", "--check-model")
            checked.touch()
        if not setup_only:
            run_python("agent.py")
        else:
            print("Установка и проверки завершены.")
    finally:
        if server is not None and server.poll() is None:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()


def main() -> None:
    parser = argparse.ArgumentParser(description="Установка и запуск агента Codenames")
    parser.add_argument("--setup-only", action="store_true", help="Установить и проверить без запуска игры")
    args = parser.parse_args()
    RUNTIME.mkdir(exist_ok=True)
    lock = RUNTIME / "install.lock"
    try:
        lock.mkdir()
    except FileExistsError:
        parser.exit(1, "Установщик или агент уже запущен. Закройте его окно перед повторным запуском.\n")
    try:
        prepare_and_start(args.setup_only)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Ошибка: {error}\n")
    finally:
        lock.rmdir()


if __name__ == "__main__":
    main()
