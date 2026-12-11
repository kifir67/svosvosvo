"""Установка библиотек проекта и браузера Chromium."""

import subprocess
import sys

if __name__ == "__main__":
    dependencies = ["playwright==1.65.2", "httpx==0.28.1"]
    subprocess.run([sys.executable, "-m", "pip", "install", *dependencies], check=True)
    subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], check=True)
