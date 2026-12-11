#!/bin/bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

if [[ "$(uname -s)" != Darwin ]]; then
    echo "Этот файл предназначен для macOS." >&2
    exit 1
fi

macos_version="$(sw_vers -productVersion)"
if [[ "${macos_version%%.*}" -lt 14 ]]; then
    echo "Нужна macOS 14 или новее." >&2
    exit 1
fi

python=".runtime/venv/bin/python"
if [[ ! -x "$python" ]]; then
    echo "Устанавливаю Python 3.13…"
    uv="$PWD/.runtime/tools/uv"
    if [[ ! -x "$uv" ]]; then
        installer="$(mktemp -t codenames-uv)"
        trap 'rm -f -- "$installer"' EXIT
        curl --fail --show-error --location --retry 2 --connect-timeout 15 \
            --proto '=https' --proto-redir '=https' \
            --output "$installer" "https://astral.sh/uv/install.sh"
        UV_UNMANAGED_INSTALL="$PWD/.runtime/tools" /bin/sh "$installer"
    fi
    UV_PYTHON_INSTALL_DIR="$PWD/.runtime/python" \
        "$uv" venv --python 3.13 --managed-python --seed ".runtime/venv"
fi

"$python" support/install_and_start.py "$@"
