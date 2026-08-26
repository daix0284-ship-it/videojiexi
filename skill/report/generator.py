"""Report Skill - 竞品拆解报告生成（方案第 51 节模板）。

核心原则（方案第 71/72 节）：
- 不凭空推测，重要结论必须引用时间戳 / 互动数据 / 评论证据
- 区分 Observation / Inference / Business Insight
"""
from __future__ import annotations

import json

from skill.video.glm import GLMClient

_REPORT_PROMPT = """你是竞品内容情报分析师。基于以下**结构化证据**生成竞品视频拆解报告。

## 证据 1：视频基础数据
{detail}

## 证据 2：视频结构化分析（来自抽帧视觉分析，时间戳为估算）
{video_analysis}

## 证据 3：评论区智能分析
{comment_analysis}

写作要求：
1. 严格按以下模板输出 Markdown 报告
2. 所有判断必须引用证据：视频结论带 [mm:ss] 时间戳，评论结论带代表性评论原文
3. 区分：观察(Observation) / 推断(Inference) / 商业洞察(Insight)
4. 强调学习结构而非复制内容（方案第 56 节）

模板：
# 竞品视频拆解报告

## 1. 视频概览
作者 / 发布时间 / 时长 / 点赞 / 评论 / 分享 / 收藏

## 2. 一句话判断
这个视频通过 ______，在 ______ 秒内建立 ______，最终利用 ______ 完成转化。

## 3. 视频结构
时间段划分（Hook/Problem/Solution/Demo/Proof/CTA）+ 各段作用

## 4. Hook 分析
类型 / 内容 / 为什么有效

## 5. 视频表达
人物 / 场景 / 镜头语言 / 屏幕文字 / 节奏

## 6. 核心卖点

## 7. 评论区分析
评论总量 / 有效评论 / 主题分布 / 高赞评论代表

## 8. 用户需求

## 9. 用户痛点

## 10. 用户质疑

## 11. 购买意图信号

## 12. 竞品洞察（为什么这个视频有效）

## 13. 可复制点（结构与机制层面）

## 14. 差异化机会
"""


async def generate_report(
    glm: GLMClient,
    model: str,
    detail: dict,
    video_analysis: dict,
    comment_analysis: dict,
) -> str:
    prompt = _REPORT_PROMPT.format(
        detail=json.dumps(detail, ensure_ascii=False, indent=2)[:3000],
        video_analysis=json.dumps(video_analysis, ensure_ascii=False, indent=2)[:6000],
        comment_analysis=json.dumps(comment_analysis, ensure_ascii=False, indent=2)[:6000],
    )
    return await glm.chat(
        [{"role": "user", "content": prompt}],
        model=model,
        temperature=0.4,
        max_tokens=8192,
        thinking=False,  # 避免思维链耗尽 token 导致正文为空
    )
