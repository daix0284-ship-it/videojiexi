# 竞品视频情报分析（Competitor Video Intelligence）

抖音竞品视频采集 → 视频拆解 → 评论区提取 → 用户需求分析 → AI 竞品情报。

完整设计见 [docs/抖音竞品视频情报分析_Agent_开发方案.md](docs/抖音竞品视频情报分析_Agent_开发方案.md)。

## 架构（MVP-1）

```
抖音 URL
  │
  ▼
skill/douyin/            Douyin Data Skill（数据源可替换层）
  │  HTTP → 自部署 Douyin_TikTok_Download_API (Docker)
  │
  ▼
skill/video/             Video Understanding Skill
  │  FFmpeg 抽帧 + GLM-4.6V-Flash（视觉分析 + OCR）
  │
  ▼
skill/comments/          Comment Intelligence Skill
  │  LLM 评论分类 / 需求抽取
  │
  ▼
skill/report/            报告生成（Markdown）
  │
  ▼
agent/pipeline.py        MVP-1 固定管线（幂等，断点续跑）
```

- 每个分析任务落盘到 `data/jobs/{video_id}/`：`detail.json` / `comments.json` / `video.mp4` / `frames/` / `analysis.json` / `report.md`
- 各步骤文件已存在则跳过 → 失败后重跑不重复消耗（方案第 46 节）

## 本地开发

```bash
# 1. 启动数据源（Douyin_TikTok_Download_API，需在 crawlers/douyin/web/config.yaml 配置 Cookie）
docker run -d --name douyin_api -p 8080:80 evil0ctal/douyin_tiktok_download_api

# 2. 安装依赖（需要 Python 3.10+、系统安装 FFmpeg）
pip install -r requirements.txt

# 3. 配置环境变量
cp app.env.example app.env   # 填入 ZHIPU_API_KEY 等

# 4. 运行测试
pytest

# 5. 启动服务
uvicorn api.main:app --reload --port 8000
```

## 分支与部署约定

- `dev`：日常开发（本地）
- `main`：稳定版本，服务器 `git pull` 后 Docker Compose / systemd 运行
- `.env`、`data/` 只存在于各环境本地，不入库
