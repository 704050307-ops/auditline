"""离线 loopback 测试：不连 BAND，验证三 agent 的 @mention 握手序列。

假设（接入真 BAND 时须核对 band_send_message 工具的真实输入 schema）：
- send.ainvoke({"content": str, "mentions": list[str]}) 为回话接口
- 房间消息文本格式为 "[发送者]: 内容"
"""

from __future__ import annotations

import asyncio
import sys

sys.path.insert(0, ".")

from agents import (
    build_graph,
    executor_node,
    planner_node,
    reviewer_node,
)


class FakeSend:
    """记录调用的假 band_send_message 工具。"""

    def __init__(self) -> None:
        self.calls: list[dict] = []

    async def ainvoke(self, payload: dict) -> None:
        self.calls.append(payload)

    @property
    def name(self) -> str:
        return "band_send_message"


def state(msgs: list[str]) -> dict:
    class M:
        def __init__(self, content: str) -> None:
            self.content = content

    return {"messages": [M(m) for m in msgs]}


async def run_all() -> None:
    # 1. planner：收到用户指令 → @executor
    send = FakeSend()
    await planner_node(send)(state(["[user]: 审计 600519"]))
    assert send.calls, "planner 应回话"
    assert any("c390bdc1" in m for m in send.calls[0]["mentions"]), f"planner 应 @executor，实际 {send.calls[0]}"
    assert "600519" in send.calls[0]["content"], "plan 应带股票代码"
    print("PASS 1: planner 收到指令 -> @executor 派活")

    # 2. executor：收到 plan → @reviewer 交发现清单
    send = FakeSend()
    plan_text = f"[planner]: 计划已拆解 审计 600519"
    await executor_node(send)(state([plan_text]))
    assert send.calls, "executor 应回话"
    assert any("55cfbbef" in m for m in send.calls[0]["mentions"]), f"executor 应 @reviewer，实际 {send.calls[0]}"
    assert '"hit"' in send.calls[0]["content"], "发现清单应含规则命中标记"
    print("PASS 2: executor 执行 -> @reviewer 交发现")

    # 3. reviewer：发现齐全 → 交付用户
    send = FakeSend()
    await reviewer_node(send)(state(["[executor]: 执行完成 审计 600519：[]"]))
    assert send.calls, "reviewer 应回话"
    assert "复核通过" in send.calls[0]["content"], f"reviewer 应放行，实际 {send.calls[0]}"
    print("PASS 3: reviewer 复核通过 -> 交付用户")

    # 4. reviewer：缺发现 → 打回 @executor
    send = FakeSend()
    await reviewer_node(send)(state(["[executor]: 我跑完了"]))
    assert send.calls, "reviewer 应打回"
    assert any("c390bdc1" in m for m in send.calls[0]["mentions"]) and "打回" in send.calls[0]["content"], (
        f"应打回 @executor，实际 {send.calls[0]}"
    )
    print("PASS 4: reviewer 发现缺失 -> 打回 @executor")

    # 5. build_graph 三角色可编译（LangGraph + checkpointer 接口兼容）
    for role in ("planner", "executor", "reviewer"):
        g = build_graph(role, [FakeSend()])
        assert g is not None
    print("PASS 5: build_graph 三角色图可编译")

    print("\nALL 5 TESTS PASSED")


if __name__ == "__main__":
    asyncio.run(run_all())
