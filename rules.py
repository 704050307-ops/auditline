"""AuditLine 排雷规则库。

规则清单对齐 stock-analysis skill 的 minesweeper 体系：
- 6 条已代码化的财务质量 verdict（minesweeper 纯函数）
- 2 条制度红线一票否决（R01/R02，命中 exit 42）
- 其余规则依赖 audit/segment/supply-chain 等工具，demo 中标注数据源

⚠️ 阈值以 minesweeper 实际实现为准（12-14 接入数据源时校准）；
   本文件是规则清单 + 结构化发现 schema，不替代 minesweeper 的计算。
"""

from __future__ import annotations

from typing import Any, TypedDict


class Rule(TypedDict):
    id: str
    name: str
    tier: str  # "verdict" 代码化 | "redline" 制度红线 | "tool" 依赖工具
    criterion: str
    datasource: str
    threshold_note: str


RULEBOOK: list[Rule] = [
    # ---- 代码化 verdict（minesweeper 纯函数，6 条）----
    {
        "id": "M01",
        "name": "商誉占净资产比",
        "tier": "verdict",
        "criterion": "商誉 / 净资产 > 30% 判雷",
        "datasource": "financial_abstract（资产负债表）",
        "threshold_note": "阈值以 minesweeper 实际实现为准",
    },
    {
        "id": "M02",
        "name": "净现比",
        "tier": "verdict",
        "criterion": "净现比 < 0.7 判雷（利润含金量不足）",
        "datasource": "现金流量表 + 利润表",
        "threshold_note": "阈值以 minesweeper 实际实现为准",
    },
    {
        "id": "M03",
        "name": "高负债",
        "tier": "verdict",
        "criterion": "资产负债率超阈值判雷",
        "datasource": "financial_abstract",
        "threshold_note": "阈值以 minesweeper 实际实现为准",
    },
    {
        "id": "M04",
        "name": "扣非质量",
        "tier": "verdict",
        "criterion": "扣非净利润显著低于净利润 + 非经常损益额异常",
        "datasource": "利润表（扣非/非经常损益）",
        "threshold_note": "阈值以 minesweeper 实际实现为准",
    },
    {
        "id": "M05",
        "name": "应收激增",
        "tier": "verdict",
        "criterion": "应收账款增速显著高于营收增速",
        "datasource": "资产负债表 + 利润表",
        "threshold_note": "阈值以 minesweeper 实际实现为准",
    },
    {
        "id": "M06",
        "name": "存贷双高",
        "tier": "verdict",
        "criterion": "货币资金高 + 短期借款高（大存大贷）",
        "datasource": "资产负债表",
        "threshold_note": "阈值以 minesweeper 实际实现为准",
    },
    # ---- 制度红线一票否决（minesweeper 否决层，2 条）----
    {
        "id": "R01",
        "name": "退市孰低红线",
        "tier": "redline",
        "criterion": "营收孰低 < 3 亿 且 利润孰低为负 → 一票否决",
        "datasource": "financial_abstract（孰低口径）",
        "threshold_note": "命中 exit 42，禁止建仓",
    },
    {
        "id": "R02",
        "name": "净资产为负",
        "tier": "redline",
        "criterion": "归母净资产 < 0 → 一票否决",
        "datasource": "financial_abstract",
        "threshold_note": "命中 exit 42，禁止建仓",
    },
    # ---- 依赖工具的规则（audit/segment/supply-chain/qcc，demo 演示清单）----
    {
        "id": "A01",
        "name": "审计意见",
        "tier": "tool",
        "criterion": "非标准无保留意见 → 制度红线（R03）",
        "datasource": "audit（westock 年报原文）",
        "threshold_note": "子串匹配须防「无保留意见」误判",
    },
    {
        "id": "A02",
        "name": "监管处罚/问询",
        "tier": "tool",
        "criterion": "审计/监管处罚/问询计数 → 风险降权",
        "datasource": "audit（westock risk + events）",
        "threshold_note": "",
    },
    {
        "id": "A03",
        "name": "质押风险",
        "tier": "tool",
        "criterion": "股权质押率异常高 → 风险降权",
        "datasource": "pledge / audit risk",
        "threshold_note": "",
    },
    {
        "id": "A04",
        "name": "供应链集中度",
        "tier": "tool",
        "criterion": "客户/供应商 CR5 过高 + 关联方占比高",
        "datasource": "supply-chain",
        "threshold_note": "",
    },
    {
        "id": "A05",
        "name": "现金流背离",
        "tier": "tool",
        "criterion": "净利增长与经营现金流背离（Sloan 应计 >5%）",
        "datasource": "accruals（现金流+利润）",
        "threshold_note": "Sloan 应计项目因子",
    },
    {
        "id": "A06",
        "name": "商誉减值风险",
        "tier": "tool",
        "criterion": "高商誉 + 业绩下滑 → 减值风险",
        "datasource": "segment / financial_abstract",
        "threshold_note": "",
    },
]


class Finding(TypedDict):
    rule_id: str
    rule_name: str
    tier: str
    hit: bool
    evidence: str
    datasource: str


def find_by_id(rule_id: str) -> Rule | None:
    for r in RULEBOOK:
        if r["id"] == rule_id:
            return r
    return None


def rulebook_summary() -> str:
    by_tier: dict[str, int] = {}
    for r in RULEBOOK:
        by_tier[r["tier"]] = by_tier.get(r["tier"], 0) + 1
    return f"规则库 {len(RULEBOOK)} 条：verdict {by_tier.get('verdict', 0)} / redline {by_tier.get('redline', 0)} / tool {by_tier.get('tool', 0)}"


def empty_findings() -> list[Finding]:
    """demo 模式：全部规则未命中（接入 minesweeper 后由真实计算填充）。"""
    return [
        Finding(
            rule_id=r["id"],
            rule_name=r["name"],
            tier=r["tier"],
            hit=False,
            evidence="待 minesweeper 计算（demo 数据）",
            datasource=r["datasource"],
        )
        for r in RULEBOOK
    ]
