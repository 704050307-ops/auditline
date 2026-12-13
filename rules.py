"""AuditLine 排雷规则库 v2 — 28 条财报排雷规则 + 2 条制度红线。

来源：唐朝《手把手教你读财报》28 条清单（stock-analysis skill references/minesweeper-rules.md）
+ 制度红线层（退市孰低 / 净资产为负）。
每条规则标注执行方式：
  automated = minesweeper 直接量化判定（代码化）
  tool      = 通过 audit/pledge/event-monitor/dividend/peer-compare 等工具辅助
  manual    = 需财报原文/公告人工核验
"""
from typing import Literal, TypedDict


class Rule(TypedDict):
    id: str
    no: int          # 28 条清单中的编号；0 = 制度红线
    name: str
    category: str
    threshold: str
    kind: Literal["verdict", "redline", "tool"]
    status: Literal["automated", "tool", "manual"]
    tool: str        # 执行工具或数据源


class Finding(TypedDict):
    rule_id: str
    hit: bool
    evidence: str


RULES: list[Rule] = [
    # ── A. 现金流质量 ────────────────────────────────
    {"id": "C1", "no": 1, "name": "净现比", "category": "现金流质量",
     "threshold": "OCF/归母净利 连续3年 < 1", "kind": "verdict", "status": "automated", "tool": "minesweeper[1]"},
    {"id": "C2", "no": 2, "name": "应收增速 vs 营收增速", "category": "现金流质量",
     "threshold": "应收账款增速 显著高于 营收增速", "kind": "tool", "status": "tool", "tool": "财报原文"},
    {"id": "C3", "no": 3, "name": "存货增速 vs 营收增速", "category": "现金流质量",
     "threshold": "存货增速 远高于 营收增速", "kind": "tool", "status": "tool", "tool": "财报原文"},
    {"id": "C4", "no": 4, "name": "扣非质量", "category": "现金流质量",
     "threshold": "非经常性损益占归母净利 比例高", "kind": "verdict", "status": "automated", "tool": "minesweeper[4]"},
    # ── B. 资产负债表 ────────────────────────────────
    {"id": "B5", "no": 5, "name": "商誉/净资产", "category": "资产负债表",
     "threshold": "> 30%", "kind": "verdict", "status": "automated", "tool": "minesweeper[2]"},
    {"id": "B6", "no": 6, "name": "资产负债率", "category": "资产负债表",
     "threshold": "> 75%（非金融）", "kind": "verdict", "status": "automated", "tool": "minesweeper[3]"},
    {"id": "B7", "no": 7, "name": "存贷双高", "category": "资产负债表",
     "threshold": "货币资金高 + 有息负债高", "kind": "verdict", "status": "automated", "tool": "minesweeper"},
    {"id": "B8", "no": 8, "name": "有息负债 vs 货币资金", "category": "资产负债表",
     "threshold": "有息负债 远大于 货币资金", "kind": "tool", "status": "tool", "tool": "财报原文"},
    {"id": "B9", "no": 9, "name": "在建工程挂账", "category": "资产负债表",
     "threshold": "在建工程 长期挂账不转固", "kind": "tool", "status": "manual", "tool": "财报原文"},
    {"id": "B10", "no": 10, "name": "周转率恶化", "category": "资产负债表",
     "threshold": "应收/存货周转率 持续恶化", "kind": "tool", "status": "tool", "tool": "财报原文"},
    # ── C. 利润表 ────────────────────────────────────
    {"id": "P11", "no": 11, "name": "毛利率异常", "category": "利润表",
     "threshold": "显著高于同行", "kind": "tool", "status": "tool", "tool": "peer-compare"},
    {"id": "P12", "no": 12, "name": "费用率波动", "category": "利润表",
     "threshold": "销售/管理费用率 异常波动", "kind": "tool", "status": "tool", "tool": "财报原文"},
    {"id": "P13", "no": 13, "name": "研发资本化", "category": "利润表",
     "threshold": "研发费用资本化比例 异常高", "kind": "tool", "status": "manual", "tool": "财报原文"},
    {"id": "P14", "no": 14, "name": "投资收益占比", "category": "利润表",
     "threshold": "投资收益占利润 比重过大", "kind": "tool", "status": "tool", "tool": "财报原文"},
    {"id": "P15", "no": 15, "name": "营业外/补助占比", "category": "利润表",
     "threshold": "营业外收入/政府补助 占比过大", "kind": "tool", "status": "tool", "tool": "财报原文"},
    {"id": "P16", "no": 16, "name": "少数股东损益", "category": "利润表",
     "threshold": "少数股东损益 异常", "kind": "tool", "status": "tool", "tool": "财报原文"},
    # ── D. 审计与治理 ────────────────────────────────
    {"id": "D17", "no": 17, "name": "审计意见非标", "category": "审计与治理",
     "threshold": "保留/否定/无法表示意见", "kind": "redline", "status": "tool", "tool": "audit"},
    {"id": "D18", "no": 18, "name": "股权质押", "category": "审计与治理",
     "threshold": "大股东质押 > 50%", "kind": "tool", "status": "tool", "tool": "pledge"},
    {"id": "D19", "no": 19, "name": "关联交易", "category": "审计与治理",
     "threshold": "占比大、定价存疑", "kind": "tool", "status": "manual", "tool": "公告原文"},
    {"id": "D20", "no": 20, "name": "高管增减持/辞职", "category": "审计与治理",
     "threshold": "频繁减持/辞职/CFO 换人", "kind": "tool", "status": "tool", "tool": "event-monitor"},
    {"id": "D21", "no": 21, "name": "更换审计师", "category": "审计与治理",
     "threshold": "频繁更换 或 大所→小所", "kind": "tool", "status": "tool", "tool": "audit"},
    {"id": "D22", "no": 22, "name": "分红率异常", "category": "审计与治理",
     "threshold": "有利润长期不分红 或 借钱分红", "kind": "tool", "status": "tool", "tool": "dividend"},
    # ── E. 税与现金流 ────────────────────────────────
    {"id": "E23", "no": 23, "name": "实际税率异常", "category": "税与现金流",
     "threshold": "显著低于法定 25%", "kind": "tool", "status": "tool", "tool": "财报原文"},
    {"id": "E24", "no": 24, "name": "自由现金流", "category": "税与现金流",
     "threshold": "OCF - CapEx 长期为负", "kind": "tool", "status": "tool", "tool": "财报原文"},
    {"id": "E25", "no": 25, "name": "预收/合同负债", "category": "税与现金流",
     "threshold": "异常下降（订单透支）", "kind": "tool", "status": "manual", "tool": "财报原文"},
    {"id": "E26", "no": 26, "name": "现金流与利润背离", "category": "税与现金流",
     "threshold": "利润高 现金少 长期背离", "kind": "verdict", "status": "automated", "tool": "minesweeper[1]"},
    {"id": "E27", "no": 27, "name": "商誉减值风险", "category": "税与现金流",
     "threshold": "业绩承诺期后 商誉未减", "kind": "tool", "status": "manual", "tool": "财报原文"},
    {"id": "E28", "no": 28, "name": "诉讼/司法风险", "category": "税与现金流",
     "threshold": "重大诉讼/被执行", "kind": "tool", "status": "tool", "tool": "qcc"},
    # ── 制度红线（一票否决） ─────────────────────────
    {"id": "R01", "no": 0, "name": "退市孰低", "category": "制度红线",
     "threshold": "营收 < 3亿 且 利润孰低为负", "kind": "redline", "status": "automated", "tool": "minesweeper veto"},
    {"id": "R02", "no": 0, "name": "净资产为负", "category": "制度红线",
     "threshold": "净资产 < 0", "kind": "redline", "status": "automated", "tool": "minesweeper veto"},
]


def find_by_id(rule_id: str) -> Rule | None:
    for r in RULES:
        if r["id"] == rule_id:
            return r
    return None


def rulebook_summary() -> dict:
    total = len(RULES)
    by_status: dict[str, int] = {}
    by_kind: dict[str, int] = {}
    for r in RULES:
        by_status[r["status"]] = by_status.get(r["status"], 0) + 1
        by_kind[r["kind"]] = by_kind.get(r["kind"], 0) + 1
    return {
        "total": total,
        "list28": sum(1 for r in RULES if r["no"] > 0),
        "by_status": by_status,
        "by_kind": by_kind,
    }


def empty_findings() -> list[Finding]:
    return [{"rule_id": r["id"], "hit": False, "evidence": "待 minesweeper 计算"} for r in RULES]


if __name__ == "__main__":
    print(rulebook_summary())


# 向后兼容：旧名 RULEBOOK
RULEBOOK = RULES
