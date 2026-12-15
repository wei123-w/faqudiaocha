# -*- coding: utf-8 -*-
"""系统版本信息与 GitHub Releases 在线更新检查。

更新源固定为 https://github.com/wei123-w/faqudiaocha 的 Releases：
只要在仓库里发布一个 Release 并上传 .exe 安装包，客户端即可检测到新版本。
"""

import json
import os
import re
import tempfile
import urllib.error
import urllib.parse
import urllib.request

APP_NAME = "伐区调查管理系统"
APP_VERSION = "3.0.0"

GITHUB_OWNER = "wei123-w"
GITHUB_REPO = "faqudiaocha"
PROJECT_URL = f"https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}"
RELEASE_API = f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"
REQUEST_TIMEOUT = 12


class UpdateError(RuntimeError):
    """检查或下载更新失败，消息可直接展示给用户。"""


def version_tuple(text):
    """把 v3.1.0 / 3.1 之类的版本号转换成可比较的整数元组。"""
    if not text:
        return ()
    numbers = re.findall(r"\d+", str(text).strip().lstrip("vV"))
    return tuple(int(item) for item in numbers[:4])


def is_newer(latest, current=APP_VERSION):
    """latest 是否比当前版本更新。"""
    return version_tuple(latest) > version_tuple(current)


def format_size(num_bytes):
    try:
        size = float(num_bytes)
    except (TypeError, ValueError):
        return "-"
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return "-"


def _open(url, timeout, accept="application/vnd.github+json"):
    # User-Agent 必须是 ASCII，否则 urllib 会因 latin-1 编码失败
    request = urllib.request.Request(url, headers={
        "User-Agent": f"FellingSurveySystem/{APP_VERSION}",
        "Accept": accept,
    })
    return urllib.request.urlopen(request, timeout=timeout)


def check_for_update(current=APP_VERSION, timeout=REQUEST_TIMEOUT):
    """查询 GitHub 最新 Release。

    返回字典：has_update / latest / tag / name / notes / published_at /
    html_url / exe（name、url、size，可能为 None）。
    """
    try:
        with _open(RELEASE_API, timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise UpdateError("仓库还没有发布任何版本") from exc
        if exc.code in (403, 429):
            raise UpdateError("访问 GitHub 过于频繁，请稍后再试") from exc
        raise UpdateError(f"GitHub 返回错误（HTTP {exc.code}）") from exc
    except urllib.error.URLError:
        raise UpdateError("无法连接 GitHub，请检查网络后重试")
    except (ValueError, OSError):
        raise UpdateError("读取更新信息失败，请稍后重试")

    tag = str(payload.get("tag_name") or "").strip()
    exe_asset = None
    for asset in payload.get("assets") or []:
        name = str(asset.get("name") or "")
        if name.lower().endswith(".exe"):
            exe_asset = {
                "name": name,
                "url": asset.get("browser_download_url") or "",
                "size": int(asset.get("size") or 0),
            }
            break

    return {
        "has_update": bool(tag) and is_newer(tag, current),
        "current": current,
        "latest": tag.lstrip("vV") or current,
        "tag": tag,
        "name": str(payload.get("name") or tag),
        "notes": str(payload.get("body") or ""),
        "published_at": str(payload.get("published_at") or ""),
        "html_url": str(payload.get("html_url") or PROJECT_URL),
        "exe": exe_asset,
    }


def download_update(url, dest_dir=None, progress=None, timeout=60):
    """下载安装包到本地临时目录，返回文件路径。progress(已下载, 总大小)。"""
    if not url:
        raise UpdateError("该版本没有提供可下载的安装包")

    dest_dir = dest_dir or os.path.join(tempfile.gettempdir(), "XiaoyuFellingUpdate")
    filename = os.path.basename(urllib.parse.urlparse(url).path) or "update.exe"
    dest_path = os.path.join(dest_dir, filename)

    try:
        os.makedirs(dest_dir, exist_ok=True)
        with _open(url, timeout, accept="application/octet-stream") as response, \
                open(dest_path, "wb") as target:
            total = int(response.headers.get("Content-Length") or 0)
            downloaded = 0
            while True:
                chunk = response.read(64 * 1024)
                if not chunk:
                    break
                target.write(chunk)
                downloaded += len(chunk)
                if progress:
                    progress(downloaded, total)
    except urllib.error.URLError:
        raise UpdateError("下载更新包失败，请检查网络后重试")
    except OSError:
        raise UpdateError(f"无法写入更新包：{dest_path}")

    return dest_path
