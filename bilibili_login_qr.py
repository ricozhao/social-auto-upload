"""复刻 biliup 的 TV 端二维码登录，绕过 dialoguer TTY 限制。
生成二维码 PNG -> 用户用 B 站 APP 扫码 -> 轮询 auth_code -> 按 biliup LoginInfo 格式落盘 cookies.json。
用法: python bilibili_login_qr.py <output_cookie_json> [--qrcode <png_path>]
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
import urllib.parse
from pathlib import Path

import requests

APPKEY = "4409e2ce8ffd12b8"
APPSEC = "59b43e04ad6965f34319062b478f83dd"
AUTH_URL = "https://passport.bilibili.com/x/passport-tv-login/qrcode/auth_code"
POLL_URL = "https://passport.bilibili.com/x/passport-tv-login/qrcode/poll"
HEADERS = {"Referer": "https://www.bilibili.com/", "User-Agent": "Mozilla/5.0"}


def sign(form: dict) -> str:
    encoded = urllib.parse.urlencode(form)
    return hashlib.md5(f"{encoded}{APPSEC}".encode()).hexdigest()


def main() -> None:
    out = Path(sys.argv[1]).resolve()
    qr_path = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else out.parent / "bilibili_login_qrcode.png"

    form = {"appkey": APPKEY, "local_id": "0", "ts": int(time.time())}
    form["sign"] = sign(form)
    resp = requests.post(AUTH_URL, data=form, headers=HEADERS, timeout=30).json()
    if resp.get("code") != 0:
        print(f"AUTH_FAILED: {resp}", flush=True)
        sys.exit(1)

    data = resp["data"]
    auth_code = data["auth_code"]
    url = data["url"]
    print(f"QR_URL: {url}", flush=True)

    # 生成二维码图片
    try:
        import qrcode as qr_lib
        img = qr_lib.make(url)
        img.save(str(qr_path))
        print(f"QR_SAVED: {qr_path}", flush=True)
    except ImportError:
        # 无 qrcode 库时用在线 API（仅图片，不传 cookie）
        content = requests.get(
            "https://api.qrserver.com/v1/create-qr-code/",
            params={"size": "400x400", "data": url},
            timeout=30,
        ).content
        qr_path.write_bytes(content)
        print(f"QR_SAVED_ONLINE: {qr_path}", flush=True)

    print("WAIT_SCAN: 请用 B 站 APP 扫码确认（最多 300 秒）", flush=True)

    deadline = time.time() + 300
    while time.time() < deadline:
        time.sleep(2)
        p = {
            "appkey": APPKEY,
            "auth_code": auth_code,
            "local_id": "0",
            "ts": int(time.time()),
        }
        p["sign"] = sign(p)
        result = requests.post(POLL_URL, data=p, headers=HEADERS, timeout=30).json()
        code = result.get("code")
        if code == 0:
            data = result["data"]
            login_info = {
                "cookie_info": data["cookie_info"],
                "sso": data.get("sso", []),
                "token_info": data["token_info"],
                "platform": "BiliTV",
            }
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(
                json.dumps(login_info, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            print(f"LOGIN_SUCCESS: {out}", flush=True)
            print(f"MID: {data['token_info'].get('mid')}", flush=True)
            return
        if code in (86039, 86090):  # 未扫描/未确认
            print(f"WAITING: code={code}", flush=True)
            continue
        print(f"POLL_FAILED: {result}", flush=True)
        sys.exit(1)

    print("LOGIN_TIMEOUT: 300s 内未扫码确认", flush=True)
    sys.exit(1)


if __name__ == "__main__":
    main()
