"""Comment Intelligence Skill - 评论分类与需求洞察。

方案第 26-32 节：不是简单的正负面，而是 Topic/Intent/Need/Pain Point/
Question/Objection/Purchase Intent 的结构化抽取。
两段式：① 批量分类（方案第 69 节）→ ② 聚合洞察（方案第 70 节）。
"""
from __future__ import annotations

import json
from collections import Counter

from skill.video.glm import GLMClient

# 方案第 28 节的 11 类
_CATEGORIES = "question|praise|criticism|skepticism|feature_request|price|purchase_intent|usage_problem|comparison|experience|other"

_CLASSIFY_PROMPT = """你是评论分析师。对下面的抖音视频评论逐条分类。

视频标题：{title}

分类规则：
- topic 从这些类别中选择：{_categories}
- sentiment: positive|neutral|negative
- purchase_intent: high|medium|low|none

评论列表（JSON 数组，含 reply_to 表示是某条评论的回复）：
{comments}

严格输出 JSON 数组（与输入顺序一致，不要输出其他文字）：
[{{"i": 0, "topic": "...", "sentiment": "...", "purchase_intent": "..."}}]"""

_INSIGHT_PROMPT = """你是用户需求分析师。以下是竞品视频评论区的分类统计与代表性评论。

视频标题：{title}
评论总数：{total}

主题分布：{topics}

代表性评论（含分类）：
{examples}

请严格输出 JSON（不要输出其他文字）：
{{
  "top_needs": [{{"need": "用户核心需求", "evidence": "证据概述", "comment_ids": ["引用的评论序号"]}}],
  "top_pain_points": [{{"pain_point": "", "evidence": "", "comment_ids": []}}],
  "top_objections": [{{"objection": "", "evidence": "", "comment_ids": []}}],
  "feature_requests": [""],
  "purchase_signals": [""],
  "content_opportunities": ["基于评论区反馈，这个赛道还存在的内容机会"]
}}"""


def _flatten_comments(threads: list[dict]) -> list[dict]:
    """一级评论 + 回复 → 扁平列表（保留 reply_to 关系）。"""
    flat: list[dict] = []
    for c in threads:
        flat.append(
            {"i": len(flat), "text": c.get("text", ""), "likes": c.get("likes", 0),
             "user": c.get("user_nickname", ""), "reply_to": None}
        )
        for r in c.get("replies", []):
            flat.append(
                {"i": len(flat), "text": r.get("text", ""), "likes": r.get("likes", 0),
                 "user": r.get("user_nickname", ""), "reply_to": c.get("comment_id", "")}
            )
    return flat


def _clean_for_llm(flat: list[dict], max_chars: int = 40) -> list[dict]:
    """清洗：去纯表情/超长截断（方案第 27 节：短评论如'真的假的'有价值，不过滤）。"""
    cleaned = []
    for c in flat:
        text = (c.get("text") or "").strip()
        if not text:
            continue
        cleaned.append({**c, "text": text[: 2 * max_chars]})
    return cleaned


async def classify_comments(
    glm: GLMClient, model: str, threads: list[dict], title: str, batch_size: int = 50
) -> list[dict]:
    """批量分类全部评论（含回复），返回带 topic/sentiment/purchase_intent 的扁平列表。"""
    flat = _clean_for_llm(_flatten_comments(threads))
    results: list[dict] = []
    for start in range(0, len(flat), batch_size):
        batch = flat[start : start + batch_size]
        comments_text = "\n".join(
            json.dumps({"i": c["i"], "text": c["text"], "likes": c["likes"]},
                       ensure_ascii=False)
            for c in batch
        )
        out = await glm.chat_json(
            [{
                "role": "user",
                "content": _CLASSIFY_PROMPT.format(
                    title=title, _categories=_CATEGORIES, comments=comments_text
                ),
            }],
            model=model,
            thinking=False,  # 推理模型关思维链，否则 token 全耗在 reasoning 上
        )
        # 合并结果，容错：模型漏分类的条目补 other
        by_index = {item.get("i"): item for item in out if isinstance(item, dict)}
        for c in batch:
            r = by_index.get(c["i"]) or {}
            results.append({
                **c,
                "topic": r.get("topic") or "other",
                "sentiment": r.get("sentiment") or "neutral",
                "purchase_intent": r.get("purchase_intent") or "none",
            })
    return results


def aggregate(classified: list[dict]) -> dict:
    """分类结果 → 主题分布 + 代表性样本（方案第 31 节输出）。"""
    counter = Counter(c["topic"] for c in classified)
    total = len(classified) or 1
    topics = [
        {"topic": t, "count": n, "ratio": round(n / total, 3)}
        for t, n in counter.most_common()
    ]
    examples: dict[str, list[dict]] = {}
    for c in sorted(classified, key=lambda x: x.get("likes", 0), reverse=True):
        examples.setdefault(c["topic"], [])
        if len(examples[c["topic"]]) < 5:
            examples[c["topic"]].append(c)
    return {"total": len(classified), "topics": topics, "examples": examples}


async def extract_insights(
    glm: GLMClient, model: str, title: str, classified: list[dict]
) -> dict:
    """聚合后的数据 → 用户需求/痛点/质疑/机会（方案第 70 节）。"""
    agg = aggregate(classified)
    examples_text = []
    for topic, items in agg["examples"].items():
        for c in items[:3]:
            examples_text.append(f"[{topic}] {c['text']} (赞{c['likes']})")
    result = await glm.chat_json(
        [{
            "role": "user",
            "content": _INSIGHT_PROMPT.format(
                title=title,
                total=agg["total"],
                topics=json.dumps(agg["topics"], ensure_ascii=False),
                examples="\n".join(examples_text[:40]),
            ),
        }],
        model=model,
        thinking=False,
    )
    return result if isinstance(result, dict) else {"raw": result}
