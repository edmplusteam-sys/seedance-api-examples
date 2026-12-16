#!/usr/bin/env python3
"""Seedream 图像生成示例（零依赖，仅标准库）。

用法:
  export AI198_API_KEY="sk-..."
  python3 generate_image.py --prompt "晨光里的湖面" --size 2K
  python3 generate_image.py --prompt "..." --size 1024x1024 --out out.png
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

BASE = os.environ.get("AI198_BASE_URL", "https://198.us.com").rstrip("/")
IMAGES = BASE + "/api/v3/images/generations"
DEFAULT_MODEL = "dola-seedream-5-5-261028"


def call(payload):
    key = os.environ.get("AI198_API_KEY")
    if not key:
        sys.exit("缺少环境变量 AI198_API_KEY")
    req = urllib.request.Request(
        IMAGES,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            return json.loads(resp.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")
        sys.exit("HTTP {} {}\n{}".format(exc.code, exc.reason, body[:800]))


def main():
    ap = argparse.ArgumentParser(description="Seedream 图像生成示例")
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--size", default="2K", help="1K / 1.5K / 2K 或 WxH，总像素 921600–8294400")
    ap.add_argument("--image", action="append", default=[], help="参考图 URL / data: / asset://，最多 10 张")
    ap.add_argument("--layers", action="store_true", help="开启图层拆分")
    ap.add_argument("--max-images", type=int, default=None, help="2–100，默认 30")
    ap.add_argument("--text-recognition", dest="text_recognition", action="store_true")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    payload = {"model": args.model, "prompt": args.prompt, "size": args.size}
    if args.image:
        if len(args.image) > 10:
            sys.exit("参考图最多 10 张")
        payload["image"] = args.image if len(args.image) > 1 else args.image[0]
    if args.layers:
        payload["layer_decomposition"] = True
        opts = {}
        if args.max_images is not None:
            opts["max_images"] = args.max_images
        if args.text_recognition:
            opts["text_recognition"] = True
        if opts:
            payload["layer_decomposition_options"] = opts

    result = call(payload)
    data = result.get("data") or []
    if not data:
        print(json.dumps(result, ensure_ascii=False, indent=2)[:1000])
        return
    for i, item in enumerate(data):
        url = item.get("url") or item.get("image_url")
        print("[{}] {}".format(i, url or "(base64)"))
        if url and args.out:
            path = args.out if len(data) == 1 else "{}-{}.png".format(os.path.splitext(args.out)[0], i)
            with urllib.request.urlopen(url, timeout=120) as r, open(path, "wb") as fh:
                fh.write(r.read())
            print("saved:", path)


if __name__ == "__main__":
    main()
