// Seedance 视频生成示例（Go，仅标准库）
// 用法: export AI198_API_KEY=sk-... && go run main.go -prompt "镜头缓缓掠过晨光里的湖面"
package main

import (
	"bytes"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"net/http"
	"os"
	"time"
)

const defaultBase = "https://198.us.com"

type kv map[string]any

type taskResp struct {
	ID      string `json:"id"`
	Status  string `json:"status"`
	Content struct {
		VideoURL     string `json:"video_url"`
		LastFrameURL string `json:"last_frame_url"`
	} `json:"content"`
	Error *struct {
		Code    string `json:"code"`
		Message string `json:"message"`
	} `json:"error"`
}

func api(method, url string, body any) ([]byte, error) {
	key := os.Getenv("AI198_API_KEY")
	if key == "" {
		return nil, fmt.Errorf("缺少环境变量 AI198_API_KEY")
	}
	var buf io.Reader
	if body != nil {
		b, err := json.Marshal(body)
		if err != nil {
			return nil, err
		}
		buf = bytes.NewReader(b)
	}
	req, err := http.NewRequest(method, url, buf)
	if err != nil {
		return nil, err
	}
	req.Header.Set("Authorization", "Bearer "+key)
	req.Header.Set("Content-Type", "application/json")

	client := &http.Client{Timeout: 120 * time.Second}
	resp, err := client.Do(req)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()
	data, _ := io.ReadAll(resp.Body)
	if resp.StatusCode < 200 || resp.StatusCode >= 300 {
		return nil, fmt.Errorf("HTTP %d: %s", resp.StatusCode, string(data))
	}
	return data, nil
}

func main() {
	prompt := flag.String("prompt", "镜头缓缓掠过晨光里的湖面", "提示词")
	model := flag.String("model", "dreamina-seedance-2-5-260628", "模型 ID")
	duration := flag.Int("duration", 5, "时长（秒），-1 表示自动")
	resolution := flag.String("resolution", "720p", "480p/720p/1080p/4k")
	base := flag.String("base", defaultBase, "API 基址")
	timeoutSec := flag.Int("timeout", 600, "最长等待秒数")
	flag.Parse()

	createURL := *base + "/api/v3/contents/generations/tasks"
	payload := kv{
		"model":      *model,
		"content":    []kv{{"type": "text", "text": *prompt}},
		"duration":   *duration,
		"resolution": *resolution,
	}

	data, err := api("POST", createURL, payload)
	if err != nil {
		fmt.Fprintln(os.Stderr, "创建失败:", err)
		os.Exit(1)
	}
	var created struct {
		ID     string `json:"id"`
		Status string `json:"status"`
	}
	if err := json.Unmarshal(data, &created); err != nil || created.ID == "" {
		fmt.Fprintf(os.Stderr, "响应异常: %s\n", string(data))
		os.Exit(1)
	}
	fmt.Printf("created: %s %s\n", created.ID, created.Status)

	deadline := time.Now().Add(time.Duration(*timeoutSec) * time.Second)
	delay := 5 * time.Second
	for time.Now().Before(deadline) {
		raw, err := api("GET", createURL+"/"+created.ID, nil)
		if err != nil {
			fmt.Fprintln(os.Stderr, "查询失败:", err)
			time.Sleep(delay)
			continue
		}
		var t taskResp
		if err := json.Unmarshal(raw, &t); err != nil {
			fmt.Fprintln(os.Stderr, "解析失败:", err)
			break
		}
		fmt.Fprintf(os.Stderr, "[poll] %s %s\n", t.Status, created.ID)
		switch t.Status {
		case "succeeded":
			fmt.Println("video_url:", t.Content.VideoURL)
			if t.Content.LastFrameURL != "" {
				fmt.Println("last_frame_url:", t.Content.LastFrameURL)
			}
			return
		case "failed", "cancelled", "expired":
			fmt.Fprintf(os.Stderr, "任务终止: %s %+v\n", t.Status, t.Error)
			os.Exit(1)
		}
		time.Sleep(delay)
		if delay < 30*time.Second {
			delay = time.Duration(float64(delay) * 1.5)
		}
	}
	fmt.Fprintf(os.Stderr, "本地等待超时，继续用同一 ID 查询: %s\n", created.ID)
	os.Exit(2)
}
