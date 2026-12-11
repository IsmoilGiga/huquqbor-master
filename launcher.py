"""Windows bootstrap for a local HuquqBor checkout. Uses only the standard library."""
import hashlib
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import webbrowser
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "templates"
ENV = ROOT / ".venv"
NODE = "v24.24.0"
# Checksums published in https://nodejs.org/dist/v24.24.0/SHASUMS256.txt
SHA256 = {
    "x64": "97cde0e6f2bfc44422cdb37ea507ca06f257b8bd70852ee532d44684e46561fc",
    "arm64": "e182bd1026a6811c5ef22d8380dcc0bbb78006f752ee911f830f9b418e0da22f",
}


def node_tools():
    arch = "arm64" if platform.machine().lower() == "arm64" else "x64"
    folder = f"node-{NODE}-win-{arch}"
    local = ENV / folder
    system = shutil.which("node.exe")
    for directory in [local] + ([Path(system).parent] if system else []):
        node = directory / "node.exe"
        npm = directory / "node_modules/npm/bin/npm-cli.js"
        if node.is_file() and npm.is_file():
            version = subprocess.check_output([node, "-v"], text=True).strip().lstrip("v")
            major, minor, *_ = map(int, version.split("."))
            if (major == 20 and minor >= 19) or (major, minor) >= (22, 12):
                return directory

    print("Скачиваем Node.js и npm с nodejs.org в .venv. Системные программы не изменяются.")
    with tempfile.TemporaryDirectory(dir=ENV) as tmp:
        archive = Path(tmp) / "node.zip"
        with urllib.request.urlopen(f"https://nodejs.org/dist/{NODE}/{folder}.zip", timeout=90) as source:
            with archive.open("wb") as output:
                shutil.copyfileobj(source, output)
        with archive.open("rb") as file:
            if hashlib.file_digest(file, "sha256").hexdigest() != SHA256[arch]:
                raise RuntimeError("Контрольная сумма Node.js не совпала. Установка отменена.")
        with zipfile.ZipFile(archive) as package:
            package.extractall(tmp)
        shutil.copytree(Path(tmp) / folder, local, dirs_exist_ok=True)
    return local


def fingerprint(files):
    digest = hashlib.sha256()
    for file in sorted(files):
        digest.update(file.relative_to(WEB).as_posix().encode())
        digest.update(hashlib.sha256(file.read_bytes()).digest())
    return digest.hexdigest()


def current(marker, value):
    return marker.is_file() and marker.read_bytes() == value.encode()


def frontend():
    manifest = [WEB / "package.json", WEB / "package-lock.json"]
    inputs = manifest + [WEB / "index.html", WEB / "vite.config.js"]
    for directory in ("src", "public"):
        inputs.extend(p for p in (WEB / directory).rglob("*") if p.is_file())
    version = fingerprint(inputs)
    built = WEB / "dist/.huquqbor-build"
    index = WEB / "dist/index.html"
    if current(built, version) and index.is_file():
        assets = re.findall(r'["\x27]/(assets/[^"\x27]+)["\x27]', index.read_text(encoding="utf-8"))
        if assets and all((WEB / "dist" / asset).is_file() for asset in assets):
            print("Интерфейс уже собран.")
            return

    directory = node_tools()
    os.environ["PATH"] = str(directory) + os.pathsep + os.environ.get("PATH", "")
    npm = [directory / "node.exe", directory / "node_modules/npm/bin/npm-cli.js"]
    packages = fingerprint(manifest) + subprocess.check_output([npm[0], "-v"], text=True).strip()
    installed = WEB / "node_modules/.huquqbor-install"
    if not current(installed, packages) or not (WEB / "node_modules/.bin/vite.cmd").is_file():
        print("Устанавливаем зависимости интерфейса по package-lock.json...")
        subprocess.run([*npm, "ci", "--include=dev", "--no-audit", "--no-fund"], cwd=WEB, check=True)
        installed.write_bytes(packages.encode())
    print("Собираем интерфейс...")
    subprocess.run([*npm, "run", "build"], cwd=WEB, check=True)
    if not index.is_file():
        raise RuntimeError("Не создан templates/dist/index.html. Проверьте файлы интерфейса.")
    built.write_bytes(version.encode())


def free_port():
    for port in range(8000, 8100):
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", port))
            except OSError:
                continue
            return port
    raise RuntimeError("Нет свободного порта в диапазоне 8000–8099.")


def open_when_ready(url):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(300):
        try:
            with opener.open(url + "health/", timeout=2) as reply:
                if json.load(reply).get("status") != "ok":
                    continue
            with opener.open(url, timeout=2) as reply:
                if reply.status == 200:
                    print(f"Сайт готов: {url}")
                    if not os.environ.get("HUQUQBOR_NO_BROWSER"):
                        webbrowser.open(url)
                    return
        except (OSError, ValueError):
            pass
        time.sleep(1)
    print(f"Сайт не ответил вовремя. Проверьте журнал сервера и откройте {url} вручную.")


def main():
    os.chdir(ROOT)
    if Path(sys.prefix).resolve() != ENV.resolve():
        raise RuntimeError("Запустите проект через run.bat из папки проекта.")
    for name in ("manage.py", "requirements.txt", "templates/package-lock.json",
                 "templates/package.json", "templates/src/main.jsx"):
        if not (ROOT / name).is_file():
            raise RuntimeError(f"В проекте отсутствует {name}. Распакуйте полный архив из GitHub.")
    print("[2/4] Проверка библиотек Python. Первая установка может занять несколько минут.")
    from manage import sync_requirements
    # Offset the quiet flag in manage.py so a slow first installation shows progress.
    os.environ.setdefault("PIP_VERBOSE", "1")
    sync_requirements()
    if not (ROOT / ".env").exists():
        if not (ROOT / ".env.example").is_file():
            raise RuntimeError("Для первого запуска нужен файл .env.example из репозитория.")
        shutil.copyfile(ROOT / ".env.example", ROOT / ".env")
        print("Создан локальный .env. Для Gemini понадобится собственный ключ.")
    print("[3/4] Подготовка интерфейса...")
    frontend()
    port = free_port()
    url = f"http://127.0.0.1:{port}/"
    print(f"[4/4] Подготовка базы данных и запуск {url} Для остановки нажмите Ctrl+C.")
    threading.Thread(target=open_when_ready, args=(url,), daemon=True).start()
    subprocess.run([sys.executable, "-u", "manage.py", "run", f"127.0.0.1:{port}"], check=True)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nСервер остановлен.")
    except subprocess.CalledProcessError as exc:
        if "pip" in exc.cmd:
            print("Ошибка установки библиотек Python. Проверьте интернет и версию Python.")
        elif "ci" in exc.cmd:
            print("Не удалось установить зависимости npm. Проверьте интернет и package-lock.json.")
        elif "build" in exc.cmd:
            print("Сборка не удалась. Проверьте, что все импортируемые файлы из templates/src добавлены в Git.")
        else:
            print("Не удалось запустить программу. Подробности в сообщении выше.")
        sys.exit(1)
    except (OSError, RuntimeError, zipfile.BadZipFile) as exc:
        print(f"Ошибка подготовки проекта: {exc}")
        sys.exit(1)
