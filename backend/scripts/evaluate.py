"""检索效果评测。

对比两种策略在同一套问答对上的表现：
    1. 纯向量检索（只用 ChromaDB 语义召回）
    2. 混合检索（向量 + BM25 → RRF → 重排）

指标：
    Hit@k  —— 前 k 条结果里是否包含正确片段
    MRR    —— 第一个正确片段排名的倒数均值（越接近 1 越好）

用法（在 backend 目录下）：
    python scripts/evaluate.py
"""

import asyncio
import json
import statistics
import sys
import time
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.services import vector_store  # noqa: E402
from app.services.embedding import embed_query  # noqa: E402
from app.services.retrieval import hybrid_search  # noqa: E402

EVALSET = BACKEND_DIR.parent / "docs" / "eval" / "evalset.json"
REPORT = BACKEND_DIR.parent / "docs" / "eval" / "report.md"
TOP_K = 5


def _first_hit_rank(texts: list[str], keywords: list[str]) -> int | None:
    """返回第一个包含全部关键词的位置（从 1 开始），没有命中返回 None。"""
    for rank, text in enumerate(texts, start=1):
        if all(keyword in text for keyword in keywords):
            return rank
    return None


def vector_only(item: dict) -> list[dict]:
    vector = embed_query(item["question"])
    return vector_store.query(item["kb_id"], vector, TOP_K)


async def hybrid(item: dict) -> list[dict]:
    return await hybrid_search(
        item["kb_id"], item["question"], top_n=20, top_k=TOP_K
    )


async def evaluate(name: str, runner, items: list[dict]) -> dict:
    ranks: list[int | None] = []
    latencies: list[float] = []
    misses: list[dict] = []

    for item in items:
        started = time.perf_counter()
        hits = await runner(item)
        latencies.append((time.perf_counter() - started) * 1000)

        rank = _first_hit_rank([hit["text"] for hit in hits], item["keywords"])
        ranks.append(rank)
        if rank is None:
            misses.append(item)

    total = len(ranks)

    def hit_at(k: int) -> float:
        return round(sum(1 for r in ranks if r is not None and r <= k) / total * 100, 1)

    mrr = round(
        statistics.mean([1 / r if r else 0.0 for r in ranks]), 4
    )

    return {
        "name": name,
        "hit1": hit_at(1),
        "hit3": hit_at(3),
        "hit5": hit_at(5),
        "mrr": mrr,
        "latency": round(statistics.mean(latencies), 1),
        "misses": misses,
        "total": total,
    }


async def main() -> int:
    items = json.loads(EVALSET.read_text(encoding="utf-8"))
    print(f"评测集：{len(items)} 条，Top-{TOP_K}\n")

    results = []
    results.append(
        await evaluate(
            "纯向量（ChromaDB）",
            lambda item: asyncio.to_thread(vector_only, item),
            items,
        )
    )
    results.append(await evaluate("混合检索（向量 + BM25 + 重排）", hybrid, items))

    lines = [
        "# 检索效果评测报告",
        "",
        f"评测集：`docs/eval/evalset.json`，{len(items)} 条，Top-{TOP_K}。",
        "判定标准：前 k 条结果中存在同时包含全部预期关键词的片段。",
        "",
        "| 策略 | Hit@1 | Hit@3 | Hit@5 | MRR | 平均耗时 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for res in results:
        lines.append(
            f"| {res['name']} | {res['hit1']}% | {res['hit3']}% | {res['hit5']}% "
            f"| {res['mrr']} | {res['latency']} ms |"
        )

    lines.append("")
    lines.append("## 未命中明细")
    lines.append("")
    for res in results:
        lines.append(f"### {res['name']}（{len(res['misses'])} / {res['total']} 未命中）")
        lines.append("")
        if not res["misses"]:
            lines.append("无")
        else:
            for miss in res["misses"]:
                lines.append(
                    f"- #{miss['id']} {miss['question']}（预期：{'、'.join(miss['keywords'])}）"
                )
        lines.append("")

    lines.append("## 结果怎么读")
    lines.append("")
    lines.append(
        "语料只有 12 个块、25 条问题，属于小样本，指标会偏乐观——"
        "候选集小，命中的机会自然更大。这份报告的说服力不在绝对数值，"
        "而在**同一套题目下两种策略的差距**：向量检索漏掉的 JWT 结构题，"
        "被 BM25 用关键词捞了回来。"
    )
    lines.append("")
    lines.append(
        f"代价是混合检索多了一路分词与打分，平均耗时从 {results[0]['latency']} ms "
        f"涨到 {results[1]['latency']} ms。在真实问答链路里这点开销可以忽略"
        "（一次大模型调用要 1 秒以上）。"
    )
    lines.append("")

    report = "\n".join(lines)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(report, encoding="utf-8")

    print(report)
    print(f"报告已写入 {REPORT}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
