#!/usr/bin/env python3
"""Seedance 视频生成示例（零依赖，仅标准库）。

用法:
  export AI198_API_KEY="sk-..."
  python3 generate_video.py --prompt "镜头缓缓掠过晨光里的湖面"
  python3 generate_video.py --prompt "..." --resolution 1080p --out out.mp4
  python3 generate_video.py --prompt "..." --draft              # 2.5 预览，只打印预览任务 ID
  python3 generate_video.py --from-draft <task_id> --resolution 1080p --out out.mp4
"""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request

BASE = os.environ.get("AI198_BASE_URL", "https://198.us.com").rstrip("/")
TASKS = BASE + "/api/v3/contents/generations/tasks"
DEFAULT_MODEL = "dreamina-seedance-2-5-260628"
TERMINAL = {"succeeded", "failed", "cancelled", "expired"}


def request_json(method, url, payload=None, timeout=60):
    key = os.environ.get("AI198_API_KEY")
    if not key:
        sys.exit("缺少环境变量 AI198_API_KEY")
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "Authorization": "Bearer " + key,
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", "replace")
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")
        hint = ""
        if exc.code == 429:
            hint = "（触发限流，按服务端返回的等待提示退避后再试）"
        elif exc.code == 401:
            hint = "（检查 AI198_API_KEY 是否正确、是否带 Bearer 前缀）"
        sys.exit("HTTP {} {}{}\n{}".format(exc.code, exc.reason, hint, body[:800]))
    except urllib.error.URLError as exc:
        # 网络层错误：不要自动重发创建请求
        sys.exit("网络错误: {}\n创建任务前先确认服务端是否已接单，避免重复计费".format(exc.reason))


def build_payload(args):
    if args.from_draft:
        # 用预览任务 ID 转正式视频：content 只传一项 draft_task
        return {
            "model": args.model,
            "content": [{"type": "draft_task", "draft_task": {"id": args.from_draft}}],
            "resolution": args.resolution,
        }

    content = [{"type": "text", "text": args.prompt}]
    if args.first_frame:
        content.append(
            {
                "type": "image_url",
                "image_url": {"url": args.first_frame},
                "role": "first_frame",
            }
        )
    if args.last_frame:
        content.append(
            {
                "type": "image_url",
                "image_url": {"url": args.last_frame},
                "role": "last_frame",
            }
        )

    payload = {
        "model": args.model,
        "content": content,
        "duration": args.duration,
        "resolution": args.resolution,
    }
    if args.ratio:
        payload["ratio"] = args.ratio
    if args.return_last_frame:
        payload["return_last_frame"] = True
    if args.draft:
        payload["draft"] = True
        payload["resolution"] = "480p"
    return payload


def poll(task_id, timeout, interval):
    deadline = time.time() + timeout
    delay = interval
    while time.time() < deadline:
        task = request_json("GET", TASKS + "/" + task_id)
        status = task.get("status")
        print("[poll] {}  {}".format(status, task_id), file=sys.stderr)
        if status == "succeeded":
            return task
        if status in ("failed", "cancelled", "expired"):
            err = task.get("error") or {}
            sys.exit(
                "任务终止: {}\ncode={} message={}".format(
                    status, err.get("code"), err.get("message")
                )
            )
        time.sleep(delay)
        delay = min(delay * 1.5, 30)
    sys.exit(
        "本地等待超时，但任务可能仍在运行。稍后用同一 ID 继续查询: {}".format(task_id)
    )


def download(url, path):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=120) as resp, open(path, "wb") as fh:
        while True:
            chunk = resp.read(1 << 16)
            if not chunk:
                break
            fh.write(chunk)
    print("saved:", path)


def main():
    ap = argparse.ArgumentParser(description="Seedance 视频生成示例")
    ap.add_argument("--prompt", default="镜头缓缓掠过晨光里的湖面")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--duration", type=int, default=5, help="秒，-1 表示自动")
    ap.add_argument("--resolution", default="720p", choices=["480p", "720p", "1080p", "4k"])
    ap.add_argument("--ratio", default=None, help="2.5 首尾帧模式需填 adaptive")
    ap.add_argument("--first-frame", dest="first_frame", default=None, help="asset:// 或图片 URL")
    ap.add_argument("--last-frame", dest="last_frame", default=None)
    ap.add_argument("--return-last-frame", dest="return_last_frame", action="store_true")
    ap.add_argument("--draft", action="store_true", help="仅 2.5：生成 480p 预览")
    ap.add_argument("--from-draft", dest="from_draft", default=None, help="预览任务 ID")
    ap.add_argument("--out", default=None, help="下载保存路径")
    ap.add_argument("--timeout", type=int, default=600, help="最长等待秒数")
    ap.add_argument("--interval", type=float, default=5.0)
    args = ap.parse_args()

    payload = build_payload(args)
    task = request_json("POST", TASKS, payload)
    task_id = task.get("id")
    if not task_id:
        sys.exit("创建失败，响应里没有 id: {}".format(json.dumps(task, ensure_ascii=False)[:500]))
    print("created:", task_id, task.get("status"))

    if args.draft:
        print("预览任务已创建，用 --from-draft {} 转正式视频".format(task_id))
        return

    done = poll(task_id, args.timeout, args.interval)
    content = done.get("content") or {}
    video_url = content.get("video_url")
    last_frame_url = content.get("last_frame_url")

    if video_url:
        print("video_url:", video_url)
        if args.out:
            download(video_url, args.out)
    if last_frame_url:
        print("last_frame_url:", last_frame_url)


if __name__ == "__main__":
    main()
