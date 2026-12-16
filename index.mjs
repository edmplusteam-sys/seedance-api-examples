// Seedance 视频生成示例（Node 18+，内置 fetch）
// 用法: export AI198_API_KEY=sk-... && node index.mjs "镜头缓缓掠过晨光里的湖面"

const BASE = (process.env.AI198_BASE_URL || "https://198.us.com").replace(/\/+$/, "");
const KEY = process.env.AI198_API_KEY;
const MODEL = process.env.AI198_MODEL || "dreamina-seedance-2-5-260628";

if (!KEY) {
  console.error("缺少环境变量 AI198_API_KEY");
  process.exit(1);
}

const headers = {
  Authorization: `Bearer ${KEY}`,
  "Content-Type": "application/json",
};

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function jsonFetch(url, init) {
  const res = await fetch(url, init);
  const text = await res.text();
  if (!res.ok) {
    const hint =
      res.status === 429
        ? "（触发限流，按服务端返回的等待提示退避）"
        : res.status === 401
          ? "（检查 API Key 是否正确、是否带 Bearer 前缀）"
          : "";
    throw new Error(`HTTP ${res.status} ${res.statusText}${hint}\n${text.slice(0, 800)}`);
  }
  return text ? JSON.parse(text) : {};
}

async function createTask(prompt, opts = {}) {
  const payload = {
    model: opts.model || MODEL,
    content: [{ type: "text", text: prompt }],
    duration: opts.duration ?? 5,
    resolution: opts.resolution || "720p",
  };
  if (opts.firstFrame) {
    payload.content.push({
      type: "image_url",
      image_url: { url: opts.firstFrame },
      role: "first_frame",
    });
  }
  if (opts.lastFrame) {
    payload.content.push({
      type: "image_url",
      image_url: { url: opts.lastFrame },
      role: "last_frame",
    });
  }
  if (opts.ratio) payload.ratio = opts.ratio;
  if (opts.returnLastFrame) payload.return_last_frame = true;
  if (opts.draft) {
    payload.draft = true;
    payload.resolution = "480p";
  }
  return jsonFetch(`${BASE}/api/v3/contents/generations/tasks`, {
    method: "POST",
    headers,
    body: JSON.stringify(payload),
  });
}

async function getTask(id) {
  return jsonFetch(`${BASE}/api/v3/contents/generations/tasks/${encodeURIComponent(id)}`, {
    headers,
  });
}

async function waitForTask(id, timeoutMs = 600000) {
  const deadline = Date.now() + timeoutMs;
  let delay = 5000;
  while (Date.now() < deadline) {
    const task = await getTask(id);
    console.error(`[poll] ${task.status} ${id}`);
    if (task.status === "succeeded") return task;
    if (["failed", "cancelled", "expired"].includes(task.status)) {
      throw new Error(`任务终止: ${task.status} ${JSON.stringify(task.error || {})}`);
    }
    await sleep(delay);
    delay = Math.min(delay * 1.5, 30000);
  }
  throw new Error(`本地等待超时，任务可能仍在运行，继续用同一 ID 查询: ${id}`);
}

async function main() {
  const prompt = process.argv[2] || "镜头缓缓掠过晨光里的湖面";
  const task = await createTask(prompt, { duration: 5, resolution: "720p" });
  console.log("created:", task.id, task.status);

  const done = await waitForTask(task.id);
  const content = done.content || {};
  if (content.video_url) console.log("video_url:", content.video_url);
  if (content.last_frame_url) console.log("last_frame_url:", content.last_frame_url);
}

main().catch((err) => {
  console.error(err.message);
  process.exit(1);
});
