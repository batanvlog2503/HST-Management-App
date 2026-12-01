"""Start the local installation and open its own browser page after readiness."""

import argparse
import json
import os
import sys
import threading
import time
import tomllib
import urllib.request
import webbrowser
from pathlib import Path

import uvicorn

ROOT = Path(__file__).resolve().parents[1]


def load_env_file():
    """Read KEY=VALUE lines from .env without overriding variables already set."""
    path = ROOT / ".env"
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key.strip(), value)


def prepare(args):
    load_env_file()
    path = ROOT / "settings.local.toml"
    if path.is_file():
        with path.open("rb") as stream:
            settings = tomllib.load(stream)
    else:
        settings = {}
    default_port = 8766 if args.demo else 8765
    port = args.port or settings.get("demo_port" if args.demo else "port", default_port)
    if type(port) is not int or not 1024 <= port <= 65535:
        raise ValueError("Cổng phải là số nguyên từ 1024 đến 65535.")
    hours = settings.get("backup_hours", 24)
    if type(hours) is not int or not 0 <= hours <= 720:
        raise ValueError("Chu kỳ sao lưu phải là số giờ từ 0 đến 720.")
    if args.demo:
        folder = (ROOT / settings.get("demo_data_dir", "data/demo")).resolve()
        default_real = (ROOT / settings.get("data_dir", "data/production")).resolve()
        if folder == default_real:
            raise ValueError("DEMO cần dùng thư mục dữ liệu riêng.")
    else:
        folder = (ROOT / settings.get("data_dir", "data/production")).resolve()
    os.environ["NONIMAKE_DEMO"] = "1" if args.demo else "0"
    os.environ["NONIMAKE_DATA_DIR"] = str(folder)
    os.environ["NONIMAKE_BACKUP_HOURS"] = str(hours)
    configured_backup = settings.get("backup_dir")
    if configured_backup:
        os.environ["NONIMAKE_BACKUP_DIR"] = str((ROOT / configured_backup / ("demo" if args.demo else "production")).resolve())
    return port


def healthy(opener, url, demo):
    try:
        with opener.open(url + "/api/health", timeout=1) as response:
            health = json.loads(response.read(1024))
            return health.get("app") == "nonimake-building-os" and health.get("demo") is demo
    except (OSError, ValueError, AttributeError):
        return False


def wait_for_browser(server, url, demo):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    end = time.monotonic() + 45
    while not server.should_exit and time.monotonic() < end:
        if server.started and healthy(opener, url, demo):
            webbrowser.open(url)
            return
        time.sleep(0.2)


def main():
    parser = argparse.ArgumentParser(description="Khởi chạy NONIMAKE BUILDING OS.")
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--port", type=int)
    args = parser.parse_args()
    try:
        port = prepare(args)
        if not (ROOT / "frontend" / "dist" / "index.html").is_file():
            raise ValueError("Chưa có giao diện đã biên dịch. Dùng gói phát hành hoặc chạy npm run build trong frontend.")
    except (OSError, TypeError, ValueError) as error:
        print(f"Không thể đọc cấu hình. {error}", file=sys.stderr)
        return 1

    url = f"http://127.0.0.1:{port}"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    if healthy(opener, url, args.demo):
        print(f"NONIMAKE đang chạy tại {url}")
        if not args.no_browser:
            webbrowser.open(url)
        return 0

    config = uvicorn.Config("nonimake.app:app", host="127.0.0.1", port=port, workers=1,
                            proxy_headers=False, access_log=False)
    server = uvicorn.Server(config)
    print(f"NONIMAKE {'DEMO' if args.demo else 'BUILDING OS'} · {url}", flush=True)
    if not args.no_browser:
        threading.Thread(target=wait_for_browser, args=(server, url, args.demo), daemon=True).start()
    try:
        server.run()
    except KeyboardInterrupt:
        return 0
    return 0 if server.started else 1


if __name__ == "__main__":
    raise SystemExit(main())
