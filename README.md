# Seedance & Seedream API Examples

Minimal, dependency-free examples for calling the [198 AI](https://198.us.com) video and image generation APIs — Seedance (video) and Seedream (image).

No SDK. Standard library only. Copy, set one env var, run.

```bash
export AI198_API_KEY="sk-..."   # 从 https://198.us.com 控制台获取
python3 python/generate_video.py --prompt "镜头缓缓掠过晨光里的湖面"
```

---

## 什么是 198 AI

198 AI 提供一个统一的 API 入口，把 Seedance 系列视频模型和 Seedream 系列图像模型封装成同一套请求格式。接口路径与官方一致，鉴权用站点自己的 API Key。

| 资源 | 地址 |
|---|---|
| 官网 | https://198.us.com |
| API 文档 | https://198.us.com/docs |
| 定价 | https://198.us.com/pricing |
| 模型实时状态 | https://198.us.com/model-status |
| 开发者指南 | https://198.us.com/guides |

---

## 可用模型

| 模型 ID | 类型 | 固定时长 | 分辨率 |
|---|---|---|---|
| `dreamina-seedance-2-0-260128` | 视频 | 4–15 秒 | 480p / 720p / 1080p / 4K |
| `dreamina-seedance-2-0-fast-260128` | 视频 | 4–15 秒 | 480p / 720p |
| `dreamina-seedance-2-0-mini-260615` | 视频 | 短镜头 | 见文档 |
| `dreamina-seedance-2-5-260628` | 视频 | 4–30 秒 | 480p–4K，支持 Draft |
| `dreamina-seedance-2-5-flash-261115` | 视频 | 见文档 | 最高 720p |
| `dola-seedream-5-5-261028` | 图像 | — | 1K / 1.5K / 2K 或自定义 |
| `dola-seedream-5-0-flash-260915` | 图像 | — | 见文档 |

---

## 接口一览

```
POST https://198.us.com/api/v3/contents/generations/tasks        创建视频任务
GET  https://198.us.com/api/v3/contents/generations/tasks/{id}   查询视频任务
POST https://198.us.com/api/v3/images/generations                创建图像任务
POST https://198.us.com/api/v3/assets                            上传素材（异步审核）
GET  https://198.us.com/api/v3/assets/{id}                       查询素材状态
```

鉴权头：

```
Authorization: Bearer $AI198_API_KEY
```

---

## 目录

```
.
├── python/
│   ├── generate_video.py    # 创建 → 轮询 → 下载，零依赖
│   └── generate_image.py    # Seedream 文生图
├── node/
│   └── index.mjs            # Node 18+，内置 fetch
├── go/
│   └── main.go              # 只用标准库
├── curl.sh                  # 纯 curl 版，适合快速验证
└── .env.example
```

---

## 快速开始

### Python

```bash
export AI198_API_KEY="sk-..."
python3 python/generate_video.py --prompt "镜头缓缓掠过晨光里的湖面" --duration 5 --out out.mp4
```

参数：

```
--prompt       提示词（必填）
--model        模型 ID，默认 dreamina-seedance-2-5-260628
--duration     秒数，默认 5；2.5 可填 -1 自动
--resolution   480p / 720p / 1080p / 4k，默认 720p
--draft        仅 2.5：生成 480p 预览
--out          下载保存路径，不填只打印链接
--timeout      最长等待秒数，默认 600
```

### Node

```bash
export AI198_API_KEY="sk-..."
node node/index.mjs "镜头缓缓掠过晨光里的湖面"
```

### Go

```bash
export AI198_API_KEY="sk-..."
cd go && go run main.go -prompt "镜头缓缓掠过晨光里的湖面"
```

### curl

```bash
export AI198_API_KEY="sk-..."
bash curl.sh "镜头缓缓掠过晨光里的湖面"
```

---

## 任务状态机

创建任务后返回 `id` 和 `status`。查询永远用这个 `id`。

| 状态 | 含义 | 该做什么 |
|---|---|---|
| `queued` | 排队中 | 保留 ID，稍后继续查询 |
| `running` | 生成中 | 继续查询，**不要**重新提交 |
| `succeeded` | 成功 | 读 `content.video_url` |
| `failed` | 失败 | 读 `error.code` / `error.message` |
| `cancelled` | 已取消 | 停止轮询 |
| `expired` | 已过期 | 停止轮询 |

三个容易踩的点：

1. **`cgt_task_id` 不是查询参数。** 它为 `null` 是正常的，查询路径只用 `id`。
2. **HTTP 200 不代表生成完成。** 它只代表这次查询成功，要看响应体里的 `status`。
3. **创建超时不要自动重发 POST。** 服务端可能已经接单，重发会产生重复任务和重复费用。

---

## 常见错误

| 现象 | 常见原因 |
|---|---|
| 401 | API Key 缺失或格式不对，注意 `Bearer ` 前缀 |
| 400 | 字段名拼错、`duration` 超范围、`resolution` 该型号不支持 |
| 429 | 触发限流，按服务端返回的等待提示退避 |
| `failed` | 参数、素材未审核、或内容不合规，看 `error.code` |
| 视频链接下载失败 | `video_url` 是签名地址有有效期，保留完整查询参数 |

---

## 首尾帧

`content` 数组里用 `role` 区分图片用途：

```json
{
  "model": "dreamina-seedance-2-5-260628",
  "content": [
    {"type": "text", "text": "固定机位，盒盖缓慢打开"},
    {"type": "image_url", "image_url": {"url": "asset://asset-start"}, "role": "first_frame"},
    {"type": "image_url", "image_url": {"url": "asset://asset-end"}, "role": "last_frame"}
  ],
  "duration": 6,
  "resolution": "720p",
  "ratio": "adaptive"
}
```

- `first_frame` 指定开场画面
- `last_frame` 指定结束画面
- `reference_image` 只参考外观，不指定首尾
- `return_last_frame: true` 是**输出开关**，不是图片角色
- 2.5 的首尾帧模式要求 `ratio` 为 `adaptive`

---

## Draft 预览（仅 2.5）

```bash
# 1. 生成 480p 预览
python3 python/generate_video.py --prompt "..." --draft

# 2. 用预览任务 ID 提交正式视频
python3 python/generate_video.py --from-draft <preview_task_id> --resolution 1080p
```

预览请求需要 `draft: true` 且 `resolution: 480p`。转正式视频时 `content` 只传一项 `draft_task`，值是预览任务的 `id`。

---

## 安全

- API Key 只放服务端环境变量，不要提交进仓库、不要写进前端
- `.env` 已在 `.gitignore` 中
- 生成的 `video_url` 是签名链接，不要写进公开日志

---

## License

MIT
