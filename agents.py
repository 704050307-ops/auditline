"""AuditLine 三 agent：planner / executor / reviewer（BAND + LangGraph）。

每个 agent 一个 LangGraph 图；消息通过 BAND 房间 @mention 路由，
band_send_message 工具负责回话。本文件可离线自测（见 test_loopback.py）。
"""

from __future__ import annotations

import json
import re
from typing import Any

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

# ---------------------------------------------------------------------------
# 角色提示词（接入 DeepSeek 后由模型执行；当前骨架用确定性逻辑演示握手流程）
# ---------------------------------------------------------------------------

SYSTEM_PROMPTS: dict[str, str] = {
    "planner": (
        "你是审计流水线的规划员。收到「审计 <股票代码>」后，输出 JSON 计划："
        "{stock, steps:[数据采集, 规则检查, 成文复核], assignee: executor}，"
        "然后 @executor 派活。"
    ),
    "executor": (
        "你是审计执行员。收到计划后运行排雷规则（商誉/净现比/存贷双高/应收激增等），"
        "产出结构化发现清单 {stock, findings:[{rule, hit, evidence}]}，@reviewer 交活。"
    ),
    "reviewer": (
        "你是审计复核员。逐条验证 executor 的发现：证据是否自洽、规则是否误命中。"
        "通过则 @ 用户交付最终报告；不通过则 @executor 打回并注明原因。"
    ),
}

# 演示用规则子集（接入真实数据源后替换为完整 28 条）
import rules as rulebook


def _demo_findings() -> list[dict]:
    """demo 模式发现清单：取规则库前 3 条做命中演示，其余标待算。"""
    out = []
    for i, r in enumerate(rulebook.RULEBOOK[:3]):
        out.append(
            {
                "rule_id": r["id"],
                "rule": r["name"],
                "hit": (i == 1),  # 演示一条命中（净现比），供 reviewer 打回/验收
                "evidence": "demo 数据，待 minesweeper 计算",
            }
        )
    out.append({"rule_id": "-", "rule": f"…其余 {len(rulebook.RULEBOOK) - 3} 条待算", "hit": None, "evidence": rulebook.rulebook_summary()})
    return out


def _sender(text: str) -> str | None:
    m = re.match(r"^\[([^\]]+)\]:\s*(.*)$", text, re.DOTALL)
    return m.group(1) if m else None


def _body(text: str) -> str:
    m = re.match(r"^\[([^\]]+)\]:\s*(.*)$", text, re.DOTALL)
    return m.group(2).strip() if m else text.strip()


async def _silent(noreply: Any, reason: str = "not addressed to me") -> None:
    """礼貌弃权：平台不再报 turn ended without a reply。"""
    if noreply is not None:
        try:
            await noreply.ainvoke({"reason": reason})
        except Exception:
            pass


def _extract_stock(text: str) -> str | None:
    m = re.search(r"审计\s*(\d{6})", text)
    return m.group(1) if m else None


def _run_minesweeper(stock: str) -> list[dict]:
    """真实数据链路：调 minesweeper_client，产出带证据的发现清单。

    失败（未安装/超时/解析空）时回退演示数据，并在 evidence 中注明。
    """
    try:
        import minesweeper_client as mc

        result = mc.run(stock)
        if result.get("error") or not result.get("items"):
            raise RuntimeError(result.get("error") or "empty result")
        findings = mc.as_findings(result)
        out = []
        for f in findings:
            out.append(
                {
                    "rule_id": f.get("rule_id", "?"),
                    "rule": f.get("statement", ""),
                    "hit": f.get("severity") in ("flag", "veto", "high"),
                    "evidence": f.get("evidence") or "",
                }
            )
        out.append(
            {
                "rule_id": "-",
                "rule": f"minesweeper 汇总：红旗 {result['flags']} 个 veto={result['veto']} exit={result['exit']}",
                "hit": None,
                "evidence": "真实数据（~/bin/minesweeper）",
            }
        )
        return out
    except Exception as exc:  # noqa: BLE001
        demo = _demo_findings()
        demo.append(
            {
                "rule_id": "-",
                "rule": f"minesweeper 调用失败：{type(exc).__name__}",
                "hit": None,
                "evidence": "demo 回退",
            }
        )
        return demo


# ---------------------------------------------------------------------------
# 各 agent 的节点逻辑（确定性握手；llm 版替换节点内的生成部分即可）
# ---------------------------------------------------------------------------

def planner_node(send: Any, noreply: Any = None) -> Any:
    async def run(state: dict) -> dict:
        msgs = state.get("messages") or []
        if not msgs:
            return {"messages": []}
        text = str(msgs[-1].content)
        stock = _extract_stock(_body(text))
        if not stock:
            await _silent(noreply, "planner: message has no audit instruction")
            return {"messages": []}
        plan = {"stock": stock, "steps": ["数据采集", "规则检查", "成文复核"], "assignee": "executor"}
        await send.ainvoke(
            {"content": f"审计 {stock} 计划已拆解：{json.dumps(plan, ensure_ascii=False)}", "mentions": ["c390bdc1-ccc8-445e-83f8-52e8a4a94d69"]}
        )
        return {"messages": []}

    return run


def executor_node(send: Any, noreply: Any = None) -> Any:
    async def run(state: dict) -> dict:
        msgs = state.get("messages") or []
        if not msgs:
            return {"messages": []}
        text = _body(str(msgs[-1].content))
        stock = _extract_stock(text)
        if not stock:
            try:
                stock = json.loads(text.split("：", 1)[1]).get("stock")
            except Exception:
                pass
        if not stock:
            await _silent(noreply, "executor: no stock code found")
            return {"messages": []}
        findings = _run_minesweeper(stock)
        hits = [f for f in findings if f.get("hit")]
        lines = [f"①{f['rule']}" if i == 0 else f"{chr(0x2460 + i)}{f['rule']}" for i, f in enumerate(hits)]
        msg = (
            f"审计 {stock} 执行完成：命中 {len(hits)} 条 —— " + "；".join(lines)
            if hits
            else f"审计 {stock} 执行完成：0 红旗，全部通过。"
        )
        msg += f"（未命中 {len(findings) - len(hits)} 条，详情见 repo 报告）"
        await send.ainvoke({"content": msg, "mentions": ["55cfbbef-9fde-411a-be4a-76c37141fef7"]})
        return {"messages": []}

    return run


def reviewer_node(send: Any, noreply: Any = None) -> Any:
    async def run(state: dict) -> dict:
        msgs = state.get("messages") or []
        if not msgs:
            return {"messages": []}
        text = _body(str(msgs[-1].content))
        if "findings" not in text and "执行完成" not in text:
            await send.ainvoke({"content": "打回：缺少发现清单，请补齐。", "mentions": ["c390bdc1-ccc8-445e-83f8-52e8a4a94d69"]})
            return {"messages": []}
        stock = _extract_stock(text) or "unknown"
        # 复核：证据=规则结论里带 ✅/❌ 实测符号；全部通过也需明确 0 红旗
        has_evidence = ("❌" in text) or ("✅" in text) or ("0 红旗" in text)
        if not has_evidence:
            await send.ainvoke(
                {"content": f"审计 {stock} 打回：命中条目缺少证据（需含 ❌/✅ 实测符号），请补。",
                 "mentions": ["c390bdc1-ccc8-445e-83f8-52e8a4a94d69"]}
            )
        else:
            await send.ainvoke(
                {"content": f"复核通过 {stock}：报告已签字，交付用户。", "mentions": ["45e0c8a5-4c2e-4e79-aa94-19f4d15c8d3f"]}
            )
        return {"messages": []}

    return run


def build_graph(role: str, band_tools: list[Any]) -> CompiledStateGraph:
    from langgraph.graph import MessagesState
    from langgraph.checkpoint.memory import InMemorySaver

    send = next(t for t in band_tools if getattr(t, "name", None) == "band_send_message")
    noreply = next((t for t in band_tools if getattr(t, "name", None) == "band_no_reply"), None)
    nodes = {
        "planner": planner_node(send, noreply),
        "executor": executor_node(send, noreply),
        "reviewer": reviewer_node(send, noreply),
    }
    builder = StateGraph(MessagesState)
    builder.add_node(role, nodes[role])
    builder.add_edge(START, role)
    builder.add_edge(role, END)
    return builder.compile(checkpointer=InMemorySaver())


async def main() -> None:
    """接 BAND：需要在 app.band.ai 注册三个 agent 并把 ID/Key 写进 agent_config.yaml。"""
    import logging

    from band import Agent, configure_logging
    from band.adapters import LangGraphAdapter

    configure_logging(logging.INFO)
    import os

    roles = [os.environ["AUDITLINE_ROLE"]] if os.environ.get("AUDITLINE_ROLE") else ["planner", "executor", "reviewer"]
    for role in roles:
        adapter = LangGraphAdapter(graph_factory=lambda tools, r=role: build_graph(r, tools))
        agent = Agent.from_config(role, adapter=adapter)
        await agent.run()


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())
