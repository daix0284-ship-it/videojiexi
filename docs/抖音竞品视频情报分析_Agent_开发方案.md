# 抖音竞品视频情报分析 Agent 开发方案

> 版本：v1.0  
> 更新时间：2026-08-26  
> 项目定位：**抖音竞品视频采集 + 视频拆解 + 评论区提取 + 用户需求分析 + AI 竞品情报 Agent**

---

# 1. 项目重新定义

这个项目不再单纯定义为：

> “让 GLM-4.6V-Flash 读懂视频。”

真正要做的是：

> **建立一个能够自动发现抖音竞品内容、获取视频与评论、理解视频内容、提炼用户反馈，并最终生成竞品洞察的 Content Intelligence Agent。**

核心业务链：

```text
抖音
  ↓
搜索 / 竞品账号 / 指定视频
  ↓
Douyin Data MCP
  ↓
视频元数据 + 视频文件 + 评论区 + 作者信息
  ↓
Video Understanding Skill
  ↓
GLM-4.6V-Flash + OCR + ASR + CV
  ↓
Video Structure
  ↓
Comment Intelligence
  ↓
用户需求 / 痛点 / 质疑 / 情绪 / 意图
  ↓
Competitor Intelligence Agent
  ↓
竞品视频拆解报告
```

最终不是单纯告诉用户：

> “这个视频讲了什么。”

而是回答：

> “这个竞品为什么这样拍、用了什么内容结构、用户为什么评论、用户真正想要什么、这个视频哪些地方值得复制、哪些地方可以做差异化。”

---

# 2. 业务目标

## 2.1 第一目标

用户给 Agent：

```text
一个抖音链接
```

系统自动完成：

```text
① 获取视频信息
② 获取视频
③ 获取评论
④ 获取评论回复
⑤ 提取视频字幕/口播
⑥ 视频视觉分析
⑦ 分析评论区
⑧ 生成竞品拆解报告
```

---

# 3. 最核心的用户工作流

## 工作流 A：单视频拆解

用户：

```text
帮我拆一下这个抖音视频：
https://...
```

Agent：

```text
1. 解析链接
2. 获取视频详情
3. 获取评论
4. 下载视频
5. 分析视频
6. 分析评论
7. 输出报告
```

最终：

```text
# 视频竞品拆解

## 一、基础数据

作者：
发布时间：
视频时长：
点赞：
评论：
收藏：
分享：

## 二、内容结构

00:00-00:03 Hook
00:03-00:08 问题提出
00:08-00:20 解决方案
00:20-00:32 产品展示
00:32-00:38 CTA

## 三、视频表达

人物：
场景：
镜头：
动作：
屏幕文字：
口播：
BGM：

## 四、核心卖点

1.
2.
3.

## 五、评论区

主要问题：
主要质疑：
主要需求：
价格敏感：
使用反馈：

## 六、竞品洞察

为什么可能有效：
用户真正关注：
值得复制：
不建议复制：
可做差异化：
```

---

# 4. 工作流 B：竞品批量分析

用户：

```text
分析这个竞品账号最近 30 条视频。
```

系统：

```text
账号
 ↓
作品列表
 ↓
筛选
 ↓
批量获取视频数据
 ↓
批量获取评论
 ↓
批量视频分析
 ↓
横向比较
```

最终得到：

```text
账号内容画像

高频选题
高频 Hook
视频长度
更新频率
高互动内容
低互动内容
用户主要需求
用户主要质疑
爆款共性
```

---

# 5. 工作流 C：关键词竞品情报

用户：

```text
帮我分析抖音上“AI Agent”最近表现比较好的竞品视频。
```

系统：

```text
关键词
 ↓
Douyin MCP 搜索
 ↓
Top N 视频
 ↓
按照互动数据筛选
 ↓
获取视频
 ↓
获取评论
 ↓
Video Understanding
 ↓
Comment Intelligence
 ↓
横向比较
```

最终：

```text
AI Agent 竞品内容趋势

Top 10 视频

共同 Hook：
共同卖点：
高频场景：
用户最关心的问题：
用户最反感的问题：
用户愿意为什么付费：
目前市场内容空白：
```

---

# 6. 工作流 D：评论区专项分析

用户：

```text
帮我分析这个视频评论区，用户到底在关心什么？
```

系统不需要重新分析整个视频：

```text
视频
 ↓
已有评论数据
 ↓
Comment Intelligence
 ↓
评论清洗
 ↓
主题聚类
 ↓
需求提取
 ↓
情绪分析
 ↓
用户意图
```

输出：

```text
用户需求：
35%

功能询问：
24%

价格：
18%

质疑：
12%

体验反馈：
7%

其他：
4%
```

---

# 7. 系统总体架构

```text
                         ┌──────────────────────┐
                         │       User           │
                         └──────────┬───────────┘
                                    │
                                    ▼
                         ┌──────────────────────┐
                         │ Competitor Agent     │
                         │                      │
                         │ Query Planning       │
                         │ Task Routing         │
                         └──────────┬───────────┘
                                    │
             ┌──────────────────────┼──────────────────────┐
             │                      │                      │
             ▼                      ▼                      ▼
      ┌───────────────┐     ┌────────────────┐    ┌────────────────┐
      │ Douyin MCP    │     │ Video Skill    │    │ Comment Skill  │
      │               │     │                │    │                │
      │ Search        │     │ FFmpeg         │    │ Clean          │
      │ Detail        │     │ GLM-4.6V       │    │ Cluster        │
      │ Creator       │     │ OCR            │    │ Sentiment      │
      │ Comments      │     │ ASR            │    │ Intent         │
      │ Replies       │     │ Detection      │    │ Needs          │
      └───────┬───────┘     └───────┬────────┘    └───────┬────────┘
              │                      │                     │
              └──────────────────────┼─────────────────────┘
                                     ▼
                         ┌──────────────────────┐
                         │ Evidence / Event     │
                         │ Fusion Layer         │
                         └──────────┬───────────┘
                                    ▼
                         ┌──────────────────────┐
                         │ Competitor Data      │
                         │ Store                │
                         └──────────┬───────────┘
                                    ▼
                         ┌──────────────────────┐
                         │ Analysis Agent       │
                         └──────────┬───────────┘
                                    ▼
                         ┌──────────────────────┐
                         │ Report / Dashboard   │
                         └──────────────────────┘
```

---

# 8. 为什么必须拆成三个 Skill

不要做成：

```text
douyin_analyze_everything()
```

应该拆成：

```text
Douyin Data Skill
        +
Video Understanding Skill
        +
Comment Intelligence Skill
```

原因：

### Douyin Data Skill

解决：

> “数据从哪里来？”

### Video Understanding Skill

解决：

> “视频里面发生了什么？”

### Comment Intelligence Skill

解决：

> “用户到底在说什么？”

### Competitor Agent

解决：

> “这些信息意味着什么？”

---

# 9. Douyin Data Skill

## 9.1 核心职责

负责：

```text
搜索
视频详情
作者信息
作品列表
评论
评论回复
视频链接解析
视频获取
```

---

# 10. 官方 MCP 路线

抖音开放平台目前提供 MCP 服务广场，官方能力包含抖音视频搜索、图文搜索、获取抖音跳转链接等，并通过统一 MCP 协议提供接入。官方 MCP 地址为：

```text
https://open.douyin.com/sse
```

官方 MCP 的接入需要在抖音开放平台申请/开通相应服务。

因此正式产品应该：

```text
优先使用官方能力
```

而不是一开始就把系统绑定到非官方抓取方案。

---

# 11. 第三方 Douyin MCP

目前社区已经出现多个面向内容情报的 Douyin MCP。

例如 `pazwusimple-netizen/douyin-mcp` 提供：

```text
search_videos
get_video_detail
get_video_comments
download_video
transcribe_video
batch_transcribe
```

并覆盖搜索、详情、评论、下载、转写等工作流。

另一个 SocialDataX 方案覆盖：

```text
热榜
作品搜索
作品详情
评论
评论回复
达人信息
达人作品
视频转写
```

这些项目可以用于：

```text
MVP 验证
架构参考
工具定义参考
```

但生产环境必须单独评估：

```text
稳定性
平台规则
授权范围
Cookie / 登录态
数据来源
项目许可证
风控
长期可维护性
```

---

# 12. Douyin Data Skill Tool 设计

推荐统一成：

```text
search_douyin_videos
get_video_detail
get_creator
get_creator_videos
get_video_comments
get_comment_replies
resolve_douyin_url
download_video
get_transcript
```

---

# 13. search_douyin_videos

输入：

```json
{
  "keyword": "AI Agent",
  "sort": "hot",
  "time_range": "30d",
  "limit": 20
}
```

输出：

```json
{
  "items": [
    {
      "aweme_id": "...",
      "title": "...",
      "author": "...",
      "likes": 120000,
      "comments": 3500,
      "shares": 8000,
      "published_at": "...",
      "url": "..."
    }
  ]
}
```

---

# 14. get_video_detail

统一输出：

```json
{
  "video_id": "...",
  "url": "...",
  "title": "...",
  "description": "...",
  "author": {
    "id": "...",
    "name": "...",
    "followers": 123456
  },
  "stats": {
    "likes": 123000,
    "comments": 3200,
    "shares": 12000,
    "favorites": 5000
  },
  "duration": 38.2,
  "published_at": "..."
}
```

---

# 15. get_video_comments

输入：

```json
{
  "video_id": "...",
  "page_token": "...",
  "limit": 20
}
```

输出：

```json
{
  "comments": [
    {
      "comment_id": "...",
      "text": "这个能不能接公众号？",
      "likes": 230,
      "replies": 18,
      "created_at": "..."
    }
  ],
  "next_page_token": "..."
}
```

---

# 16. 评论不要只抓一级

真正有价值的评论数据：

```text
一级评论
  ↓
高赞评论
  ↓
评论回复
```

例如：

```text
评论：
“这个多少钱？”

回复：
“目前还没开放收费。”

回复：
“我也想知道。”

回复：
“感觉以后会收费。”
```

单看第一条：

```text
价格问题
```

看完整回复：

```text
用户对产品商业模式产生了明显兴趣。
```

因此：

```text
Comment
+
Replies
```

应该作为一个完整讨论 Thread。

---

# 17. Video Understanding Skill

负责：

```text
视频下载后
 ↓
FFmpeg
 ↓
抽帧
 ↓
GLM-4.6V-Flash
 ↓
OCR
 ↓
ASR
 ↓
可选 Object Detection
 ↓
Event JSON
```

---

# 18. 视频拆解维度

第一版建议固定成 10 个维度：

```text
1. Hook
2. 主题
3. 场景
4. 人物
5. 镜头
6. 动作
7. 屏幕文字
8. 口播
9. BGM / 音效
10. CTA
```

---

# 19. Hook 分析

重点分析：

```text
前 1 秒
前 3 秒
前 5 秒
```

输出：

```json
{
  "hook": {
    "start": 0,
    "end": 3.2,
    "type": "problem_statement",
    "content": "你是不是也遇到过..."
  }
}
```

Hook 类型：

```text
问题
冲突
结果展示
悬念
利益
反常识
身份
案例
```

---

# 20. 内容结构分析

例如：

```text
00:00-00:03 Hook
00:03-00:08 Problem
00:08-00:18 Solution
00:18-00:30 Demonstration
00:30-00:36 Proof
00:36-00:40 CTA
```

统一结构：

```json
{
  "segment_type": "demonstration",
  "start": 18.2,
  "end": 30.4,
  "summary": "展示产品自动生成内容"
}
```

---

# 21. 人物分析

记录：

```text
person_id
appearance
position
role
action
```

例如：

```json
{
  "person_id": "person_01",
  "role": "presenter",
  "actions": [
    "talking",
    "pointing_to_screen"
  ]
}
```

---

# 22. 场景分析

```text
office
home
studio
street
store
screen_recording
game
conference
```

如果场景变化：

```text
Scene 01
00:00-00:12

Scene 02
00:12-00:25
```

---

# 23. 屏幕文字 OCR

建议：

```text
OCR
 ↓
文字
 ↓
bbox
 ↓
timestamp
```

输出：

```json
{
  "text": "自动生成公众号文章",
  "timestamp": 12.4,
  "bbox": [100, 200, 800, 350],
  "confidence": 0.95
}
```

然后由 GLM 解释：

```text
这是产品的主要功能卖点。
```

---

# 24. ASR / 口播

输出：

```json
{
  "start": 0,
  "end": 3.5,
  "text": "如果你每天都要写公众号..."
}
```

最终与画面同步：

```text
Visual
+
OCR
+
Speech
```

---

# 25. 视频事件模型

```json
{
  "event_id": "evt_001",
  "start": 12.4,
  "end": 18.2,
  "type": "product_demo",
  "subject": "person_01",
  "action": "show_screen",
  "screen_text": [
    "自动生成文章"
  ],
  "speech": "它可以自动帮你生成...",
  "observation": "人物展示产品界面",
  "interpretation": "该片段用于证明产品功能",
  "evidence": {
    "frames": [
      12.4,
      15.1,
      18.2
    ]
  }
}
```

---

# 26. Comment Intelligence Skill

这是本项目和普通视频分析最大的区别。

评论分析不是简单：

```text
正面 / 负面
```

而应该分析：

```text
Topic
Intent
Need
Pain Point
Question
Objection
Emotion
Purchase Intent
Usage Scenario
Feature Request
```

---

# 27. 评论清洗

原始评论：

```text
哈哈哈哈
666
真的假的
我也想要
多少钱
怎么下载
这个有官网吗
```

先进行：

```text
去重
垃圾过滤
纯表情过滤
广告过滤
无意义评论过滤
```

但不要全部删除。

例如：

```text
“真的假的？”
```

虽然短，但它属于：

```text
Trust / Skepticism
```

是有价值的信息。

---

# 28. 评论分类

建议第一版：

```text
question
praise
criticism
skepticism
feature_request
price
purchase_intent
usage_problem
comparison
experience
other
```

---

# 29. 用户需求抽取

例如：

```text
“能不能支持公众号？”

→ feature_request

“多少钱？”

→ price

“有没有免费版？”

→ price

“这个真的能自动写吗？”

→ skepticism

“我现在每天都要写这个，太需要了。”

→ pain_point + purchase_intent
```

---

# 30. 评论聚类

3000 条评论：

```text
        Comments
            ↓
       Embedding
            ↓
       Clustering
            ↓
 ┌──────────┼──────────┐
 ▼          ▼          ▼
功能需求   价格问题    真实性质疑
```

推荐：

```text
pgvector
```

第一版也可以直接使用 LLM 批量分类，不需要一开始就上复杂向量系统。

---

# 31. 评论分析输出

```json
{
  "summary": {
    "total": 3200,
    "valid": 2740
  },

  "topics": [
    {
      "topic": "price",
      "count": 520,
      "ratio": 0.19
    },
    {
      "topic": "feature_request",
      "count": 680,
      "ratio": 0.25
    }
  ],

  "pain_points": [],
  "questions": [],
  "objections": [],
  "feature_requests": [],
  "purchase_intents": []
}
```

---

# 32. 评论 → 用户需求，这是核心价值

例如：

```text
评论：

“有没有自动找素材的功能？”
“我最缺的就是素材。”
“如果能自己搜素材就好了。”
```

不要输出：

```text
3 条用户问了素材。
```

应该归纳成：

```text
用户核心需求：

“自动素材发现”

证据：
3 条直接评论
12 条相关回复

推断：
用户对“内容生成”本身已经不满足，
下一阶段需求正在向“素材发现”迁移。
```

---

# 33. 视频数据与评论数据必须融合

这是整个系统最重要的地方。

视频说：

```text
卖点：
AI 自动写文章
```

评论说：

```text
用户：
能不能自动找素材？
```

那么最终洞察：

```text
竞品当前主打“生成”，
但用户正在关注“素材获取”。

→ 这可能是一个差异化机会。
```

所以：

```text
Video Understanding
        +
Comment Intelligence
        ↓
Business Insight
```

---

# 34. Competitor Intelligence Agent

Agent 不负责自己抓所有数据。

Agent 负责：

```text
理解用户任务
 ↓
规划工具
 ↓
调用 Douyin MCP
 ↓
调用 Video Skill
 ↓
调用 Comment Skill
 ↓
整合证据
 ↓
形成结论
```

---

# 35. Agent Tool Routing

例如：

```text
用户：
分析这个视频为什么火。
```

Agent：

```text
① get_video_detail
② get_video_comments
③ get_comment_replies
④ download_video
⑤ analyze_video
⑥ analyze_comments
⑦ compare_metrics
⑧ generate_insight
```

---

# 36. Agent 不应该重复工作

例如已经分析：

```text
video_001
```

用户再问：

```text
这个视频用户为什么觉得贵？
```

不应该：

```text
重新下载
重新抽帧
重新 OCR
重新分析视频
```

而应该：

```text
Event Store
+
Comment Store
 ↓
直接查询
```

---

# 37. 数据库设计

建议：

```text
PostgreSQL
```

表：

```text
videos
creators
video_stats
scenes
events
ocr_results
transcripts
comments
comment_replies
comment_topics
comment_insights
analysis_jobs
reports
```

---

# 38. videos

```sql
videos

id
aweme_id
url
title
description
creator_id
duration
published_at
storage_path
created_at
```

---

# 39. video_stats

```sql
video_stats

id
video_id
likes
comments
shares
favorites
collected_at
```

注意：

> 数据指标会变化。

因此不要只保存：

```text
likes = 120000
```

应该保留：

```text
时间
+
数值
```

这样以后可以分析：

```text
增长速度
```

---

# 40. comments

```sql
comments

id
video_id
comment_id
parent_id
text
likes
created_at
author_id
raw_data
```

---

# 41. comment_insights

```sql
comment_insights

id
video_id
topic
intent
sentiment
need
pain_point
purchase_intent
evidence_comment_ids
```

---

# 42. reports

```sql
reports

id
video_id
report_type
content
model
prompt_version
created_at
```

一定保存：

```text
model
prompt_version
```

否则以后无法解释：

> “为什么这次 AI 的结论和上次不一样？”

---

# 43. 视频存储

不要把视频直接塞 PostgreSQL。

使用：

```text
本地开发：
/data/videos

生产：
MinIO / S3
```

数据库只存：

```text
storage_key
```

---

# 44. Job 架构

视频分析属于异步任务。

```text
API
 ↓
Redis
 ↓
Worker
 ↓
Download
 ↓
Preprocess
 ↓
OCR
 ↓
ASR
 ↓
VLM
 ↓
Comment Analysis
 ↓
Fusion
 ↓
DB
```

推荐：

```text
FastAPI
+
Redis
+
Celery
```

---

# 45. Job 状态

```text
created
↓
fetching
↓
downloaded
↓
preprocessing
↓
ocr
↓
asr
↓
vision_analysis
↓
comment_analysis
↓
fusion
↓
reporting
↓
completed
```

---

# 46. 失败恢复

例如：

```text
视频已经下载
OCR 已完成
ASR 已完成
VLM 失败
```

不能从头开始。

应该：

```text
Job State
 ↓
vision_analysis
 ↓
继续
```

所以每个 Pipeline Stage 都必须幂等。

---

# 47. 缓存

Key：

```text
video_hash
+
pipeline_version
+
model
+
prompt_version
```

例如：

```text
sha256(video)
+
pipeline_v1
+
glm-4.6v-flash
+
prompt_v3
```

重复分析：

```text
命中缓存
```

---

# 48. 任务优先级

建议：

```text
P0
用户指定视频

P1
指定竞品账号

P2
关键词搜索

P3
自动监控
```

这样服务器资源优先服务用户明确要求。

---

# 49. 前端产品设计

第一版不需要复杂 Dashboard。

做一个：

```text
竞品视频分析页
```

结构：

```text
┌───────────────────────────────────────────┐
│                 Video                     │
│                                           │
│                 Player                    │
│                                           │
└───────────────────────────────────────────┘

Timeline
━━━━━━━━━━━━━━●━━━━━━━━━━━━━━━━━━━━

视频结构
00:00 Hook
00:03 Problem
00:08 Demo
00:30 CTA

口播
00:00 ...
00:04 ...

OCR
00:08 “自动生成”

评论区
──────────────────────────

用户需求
████████████████ 35%

价格
██████████ 21%

功能
████████ 17%

质疑
██████ 13%
```

---

# 50. 报告页面

推荐：

```text
基础数据
↓
一句话总结
↓
视频结构
↓
Hook 分析
↓
内容卖点
↓
画面拆解
↓
口播拆解
↓
评论区
↓
用户需求
↓
用户痛点
↓
竞品策略
↓
可复制点
↓
差异化机会
```

---

# 51. 最终报告模板

```text
# 竞品视频拆解报告

## 1. 视频概览

作者：
发布时间：
时长：
点赞：
评论：
分享：

## 2. 一句话判断

这个视频通过 ______，
在 ______ 秒内建立 ______，
最终利用 ______ 完成转化。

## 3. 视频结构

00:00-00:03 Hook
00:03-00:08 Problem
00:08-00:20 Solution
00:20-00:32 Demo
00:32-00:38 CTA

## 4. Hook

类型：
内容：
为什么有效：

## 5. 视频内容

人物：
场景：
镜头：
动作：
屏幕文字：
口播：

## 6. 核心卖点

1.
2.
3.

## 7. 评论区分析

评论总量：
有效评论：
高赞评论：

## 8. 用户需求

1.
2.
3.

## 9. 用户痛点

1.
2.
3.

## 10. 用户质疑

1.
2.
3.

## 11. 购买意图

高：
中：
低：

## 12. 竞品洞察

为什么这个视频有效：

## 13. 可复制点

1.
2.
3.

## 14. 差异化机会

1.
2.
3.
```

---

# 52. 关键指标

不要只看：

```text
点赞
```

至少计算：

```text
点赞率
评论率
分享率
收藏率
互动率
```

如果播放量不可得，可以使用：

```text
likes / comments / shares / favorites
```

进行相对比较。

如果有播放量：

```text
like_rate
comment_rate
share_rate
favorite_rate
engagement_rate
```

---

# 53. 爆款视频筛选

不要简单：

```text
点赞最高
```

推荐：

```text
热度分数
=
互动指标
+
发布时间衰减
+
账号基准
```

特别重要的是：

> 同一个账号 100 万粉丝的视频获得 10 万赞，与 1 万粉丝的视频获得 10 万赞，不应该被认为具有相同的“内容爆发力”。

因此未来应该加入：

```text
creator_baseline
```

---

# 54. 竞品账号基准

例如：

```text
账号 A

平均点赞：10,000

某视频：
100,000

→ 10x baseline
```

这比：

```text
“这个视频有十万点赞”
```

更有价值。

---

# 55. 爆款结构挖掘

分析 Top N：

```text
Top 20 视频
 ↓
Hook 聚类
 ↓
主题聚类
 ↓
结构聚类
 ↓
CTA 聚类
 ↓
评论需求聚类
```

最终：

```text
这个账号爆款主要集中：

Hook：
反常识 + 结果展示

时长：
25~40 秒

主题：
AI 工具实操

CTA：
评论区领取

用户：
高频询问工具链接
```

---

# 56. “复制”与“抄袭”必须区分

Agent 的输出应该强调：

```text
学习结构
而非复制内容。
```

推荐：

```text
Hook 机制
内容结构
用户需求
镜头语言
表达方式
转化逻辑
```

不要输出：

```text
逐字复刻竞品口播
```

---

# 57. 版权与平台合规

这个项目涉及第三方平台内容，因此生产化前必须明确：

```text
数据获取权限
平台规则
内容使用范围
视频存储周期
用户数据处理
评论数据隐私
账号登录态
第三方 MCP 许可证
```

尤其是非官方 MCP。

社区项目自身也可能明确声明其并非抖音官方工具，并提示 Playwright / Cookie 等方式可能触发平台风控或与平台条款发生冲突。

因此：

```text
MVP：
用于内部研究和技术验证

生产：
优先官方开放能力 / 合法授权数据源
```

---

# 58. 第一阶段不要做的东西

不要一开始做：

```text
❌ 实时监控全抖音
❌ 几十万视频批量抓取
❌ 自动评论
❌ 自动点赞
❌ 自动关注
❌ 账号运营自动化
❌ 复杂推荐系统
❌ Kubernetes
❌ Kafka
❌ 大规模向量数据库
```

你的第一阶段目标只有：

```text
一个视频
 ↓
完整拆解
 ↓
完整评论分析
 ↓
生成竞品报告
```

---

# 59. MVP-1

目标：

```text
输入抖音 URL
```

输出：

```text
视频详情
+
视频下载
+
视频转写
+
评论
+
评论分析
+
视频分析
+
报告
```

技术：

```text
Douyin MCP
FastAPI
FFmpeg
GLM-4.6V-Flash
OCR
ASR
PostgreSQL
```

---

# 60. MVP-1 的最小工具集合

```text
resolve_douyin_url
get_video_detail
get_video_comments
get_comment_replies
download_video
transcribe_video
analyze_video
analyze_comments
generate_report
```

这 9 个工具已经足够跑通核心业务。

---

# 61. MVP-2

加入：

```text
账号分析
```

输入：

```text
竞品账号
```

输出：

```text
作品列表
 ↓
数据筛选
 ↓
Top 视频
 ↓
批量分析
 ↓
账号内容画像
```

---

# 62. MVP-3

加入：

```text
关键词竞品分析
```

例如：

```text
“AI Agent”
```

自动：

```text
搜索
 ↓
筛选 Top 20
 ↓
分析
 ↓
评论聚类
 ↓
寻找爆款共性
```

---

# 63. MVP-4

加入：

```text
历史数据
```

开始保存：

```text
每天
每周
每月
```

这样可以看到：

```text
竞品什么时候开始改变内容策略？
某个选题什么时候开始爆？
用户需求什么时候发生变化？
```

---

# 64. MVP-5

加入：

```text
自动监控
```

例如：

```text
每天 09:00

扫描：
竞品 A
竞品 B
竞品 C

发现新视频
 ↓
自动分析
 ↓
评论分析
 ↓
生成日报
```

最终：

```text
每日竞品情报

新增视频：17
重点视频：4
爆款：2
新需求：3
竞品策略变化：1
```

---

# 65. 推荐技术栈

| 模块 | 推荐 |
|---|---|
| Agent | Python Agent |
| MCP | MCP |
| Douyin 数据 | 官方 Douyin MCP 优先 |
| MVP 数据 | 合规的第三方 Douyin MCP 可选 |
| API | FastAPI |
| VLM | GLM-4.6V-Flash |
| OCR | PaddleOCR / RapidOCR |
| ASR | Whisper / SenseVoice |
| Video | FFmpeg |
| Detection | YOLO |
| Tracking | ByteTrack |
| DB | PostgreSQL |
| Vector | pgvector |
| Queue | Redis + Celery |
| Storage | MinIO / S3 |
| Frontend | Vue 3 |
| Deployment | Docker Compose |

---

# 66. 推荐代码结构

```text
douyin-competitor-intelligence/
│
├── skill/
│   ├── douyin/
│   │   ├── client.py
│   │   ├── search.py
│   │   ├── video.py
│   │   ├── comments.py
│   │   └── creator.py
│   │
│   ├── video/
│   │   ├── ffmpeg.py
│   │   ├── frames.py
│   │   ├── scenes.py
│   │   ├── glm.py
│   │   ├── ocr.py
│   │   ├── asr.py
│   │   └── detection.py
│   │
│   ├── comments/
│   │   ├── cleaner.py
│   │   ├── classifier.py
│   │   ├── cluster.py
│   │   └── insights.py
│   │
│   └── report/
│       ├── generator.py
│       └── templates.py
│
├── agent/
│   ├── planner.py
│   ├── router.py
│   └── prompts.py
│
├── database/
│   ├── models.py
│   └── repositories.py
│
├── jobs/
│   ├── queue.py
│   └── workers.py
│
├── api/
│   ├── videos.py
│   ├── competitors.py
│   └── reports.py
│
├── mcp/
│   └── server.py
│
└── tests/
```

---

# 67. Prompt 分层

不要只有一个超级 Prompt。

推荐：

```text
video_scene_prompt
video_hook_prompt
video_structure_prompt
video_visual_prompt
video_action_prompt
video_ocr_prompt
comment_classification_prompt
comment_insight_prompt
competitor_report_prompt
```

每个 Prompt 只负责一个任务。

---

# 68. Video Analysis Prompt

输出必须强制 JSON：

```json
{
  "hook": {},
  "scenes": [],
  "people": [],
  "objects": [],
  "actions": [],
  "screen_text": [],
  "speech_summary": [],
  "cta": {},
  "insights": []
}
```

不要让模型自由发挥 Markdown。

---

# 69. Comment Classification Prompt

输入：

```json
{
  "comment_id": "123",
  "text": "多少钱？"
}
```

输出：

```json
{
  "topic": "price",
  "intent": "question",
  "sentiment": "neutral",
  "purchase_intent": "medium",
  "need": "pricing_information"
}
```

---

# 70. Comment Insight Prompt

输入：

```text
1000 条已经分类的评论
```

输出：

```json
{
  "top_needs": [],
  "top_pain_points": [],
  "top_objections": [],
  "feature_requests": [],
  "purchase_signals": [],
  "content_opportunities": []
}
```

---

# 71. 最终 Agent Prompt

Agent 的职责：

```text
你是竞品内容分析 Agent。

你不能凭空推测。

所有重要结论必须引用：
1. 视频时间戳
2. 视频数据
3. 评论证据

你需要区分：
Observation
Inference
Business Insight
```

例如：

```text
Observation:
32 秒出现“自动生成文章”。

Inference:
该片段承担产品功能展示作用。

Business Insight:
竞品通过“结果展示”降低用户对 AI 能力的理解成本。
```

---

# 72. Evidence 机制

所有关键结论必须能回溯：

```text
结论
 ↓
event_id
 ↓
timestamp
 ↓
frame
```

评论结论：

```text
结论
 ↓
comment_insight
 ↓
comment_ids
 ↓
原始评论
```

最终报告里可以：

```text
[00:32]
“自动生成文章”

[评论 #123]
“能不能自动找素材？”
```

---

# 73. 这会让报告从“AI 总结”变成“情报报告”

普通 AI：

```text
这个视频很有吸引力。
```

你的系统：

```text
视频在 0~3 秒使用结果前置 Hook。

依据：
00:00-00:03 直接展示最终生成结果。

同时，评论区 3200 条评论中，
“怎么做/怎么用/在哪里使用”类问题占比较高。

因此：
该视频不仅依靠内容本身吸引用户，
还成功制造了较强的工具使用意愿。
```

这才是产品的核心竞争力。

---

# 74. 第一阶段开发顺序

严格按：

```text
01
接入 Douyin MCP
```

↓

```text
02
实现 URL → 视频详情
```

↓

```text
03
实现 URL → 评论
```

↓

```text
04
实现视频下载
```

↓

```text
05
接入 GLM-4.6V-Flash
```

↓

```text
06
完成视频结构化分析
```

↓

```text
07
完成评论分类
```

↓

```text
08
完成评论洞察
```

↓

```text
09
视频 + 评论融合
```

↓

```text
10
生成竞品报告
```

---

# 75. 第一阶段验收

输入：

```text
一个抖音 URL
```

必须自动完成：

```text
✓ 解析 URL
✓ 获取标题
✓ 获取作者
✓ 获取互动数据
✓ 获取评论
✓ 下载视频
✓ 获取口播
✓ 视频结构分析
✓ Hook 分析
✓ OCR
✓ 评论分类
✓ 用户需求提取
✓ 竞品洞察
✓ 输出报告
```

---

# 76. 第二阶段验收

输入：

```text
一个竞品账号
```

能够：

```text
✓ 获取作品
✓ 按互动率排序
✓ 找爆款
✓ 批量分析
✓ 找共同 Hook
✓ 找共同选题
✓ 找用户需求
✓ 找爆款结构
✓ 生成账号画像
```

---

# 77. 第三阶段验收

输入：

```text
一个关键词
```

能够：

```text
✓ 搜索竞品
✓ 获取 Top 视频
✓ 分析视频
✓ 分析评论
✓ 聚类用户需求
✓ 找市场趋势
✓ 找内容空白
✓ 生成竞品情报报告
```

---

# 78. 最终产品

最终不是：

```text
抖音 MCP
```

也不是：

```text
视频 AI
```

而是：

```text
             Content Intelligence Agent
                       │
        ┌──────────────┼──────────────┐
        ▼              ▼              ▼
      Search          Analyze        Monitor
        │              │              │
      抖音数据        视频理解        竞品追踪
        │              │              │
        └──────────────┼──────────────┘
                       ▼
                User Intelligence
                       │
          ┌────────────┼────────────┐
          ▼            ▼            ▼
        需求          痛点         意图
          │            │            │
          └────────────┼────────────┘
                       ▼
                Business Insight
                       │
                       ▼
                 Decision Support
```

---

# 79. 最终产品价值

最终用户不需要自己：

```text
刷抖音
截图
复制评论
下载视频
看几十遍
整理表格
统计评论
分析竞品
```

只需要：

```text
“分析这个竞品。”
```

系统完成：

```text
发现
 ↓
采集
 ↓
理解
 ↓
提取
 ↓
归纳
 ↓
比较
 ↓
推理
 ↓
输出
```

这才是 Agent 的价值。

---

# 80. 最推荐的 MVP

不要先做一个“大而全”的平台。

先完成：

```text
                一个抖音链接
                      ↓
                Douyin MCP
                      ↓
              ┌───────┴────────┐
              ▼                ▼
            视频              评论
              │                │
              ▼                ▼
       GLM-4.6V-Flash      Comment LLM
              │                │
              └───────┬────────┘
                      ▼
               Evidence Fusion
                      ↓
               Competitor Report
```

只要这个闭环跑通，就已经验证了：

```text
数据获取
+
视频理解
+
评论理解
+
竞品分析
```

四个核心环节。

之后再扩展：

```text
单视频
 ↓
竞品账号
 ↓
关键词
 ↓
竞品库
 ↓
每日监控
 ↓
趋势分析
```

---

# 81. 本项目最重要的三个数据资产

随着系统运行，真正有价值的不是 MCP 本身，而是积累下来的：

## 资产一：Video Event

```text
视频到底发生了什么
```

## 资产二：Comment Intelligence

```text
用户到底想要什么
```

## 资产三：Competitor Knowledge

```text
哪个竞品在什么时候用了什么内容策略，
产生了什么用户反馈。
```

最终形成：

```text
Video
+
Audience
+
Competitor
+
Time
```

这四维数据才是未来真正可以产生壁垒的部分。

---

# 82. 最终开发路线图

```text
                Phase 1
             单视频分析 MVP
                    │
                    ▼
        Douyin URL → Report
                    │
                    ▼
                Phase 2
              评论智能分析
                    │
                    ▼
             Video + Audience
                    │
                    ▼
                Phase 3
              竞品账号分析
                    │
                    ▼
             Competitor Profile
                    │
                    ▼
                Phase 4
             关键词竞品分析
                    │
                    ▼
              Market Intelligence
                    │
                    ▼
                Phase 5
               自动监控
                    │
                    ▼
              Daily Intelligence
                    │
                    ▼
                Phase 6
              趋势 / 预测 / 决策
```

---

# 83. 一句话总结整个项目

> **Douyin MCP 负责把“抖音世界”接进 Agent；Video Understanding Skill 负责把“视频”变成结构化事实；Comment Intelligence Skill 负责把“评论”变成用户需求；Competitor Agent 负责把这些事实变成真正可以指导内容和产品决策的竞品情报。**

这就是本项目的最终架构。
