# AuditLine — hire-per-run A-share financial screening agent

Three-agent pipeline (planner → executor → reviewer) that screens A-share stocks against a 14-rule mine-sweeping rulebook and delivers an evidence-backed report. Built for two 2026 hackathons:

- **T1 Dark Factory** (Starfield Labs + BAND, Dec 14–22): 3 agents collaborating via BAND plan/handoff/check.
- **T2 Merry Shipmas** (Fetch.ai, Dec 12–19): "Build an AI Agent That Gets Hired" — AuditLine as a hire-per-run agent with ACP + Payment Protocol.

## Pipeline

```
user: "审计 300027"
  → planner  分解为检查项，@executor
  → executor 逐条执行规则库（minesweeper verdict + red lines + tool rules）
  → reviewer 逐条复核：缺证据打回；全过 → 签发报告交付用户
```

## Rulebook (rules.py)

- **M01–M06** code-verified verdicts: 商誉/净资产比 >30%、净现比 <0.7、资产负债率 >75%、扣非净利占比 <50%、应收激增 >50%、存贷双高
- **R01/R02** red lines: 退市孰低（营收 <3亿 且利润孰低为负）、净资产为负 → one-vote veto
- **A01–A06** tool-assisted checks: 审计意见、监管处罚、质押、供应链集中度、现金流背离（Sloan 应计）、商誉减值

Every finding carries rule id, severity, evidence, and a falsifiable condition.

## Files

| file | purpose |
|---|---|
| `rules.py` | 14-rule rulebook + schema |
| `agents.py` | three-agent LangGraph skeleton (planner/executor/reviewer) |
| `test_loopback.py` | offline handshake test (no API key needed) |
| `agent_config.yaml.example` | BAND agent config template |

## Run tests

```bash
uv add "band-sdk[langgraph]==9.3.0"
uv run python test_loopback.py   # 5/5 assertions
```

## Real BAND room evidence

![600519 clean run](docs/room-600519.png)

*Production BAND room, 2026-12-13: customer asks → planner splits → executor runs real baostock data (0 red flags for Moutai) → reviewer signs off. 4 seconds end-to-end.*

![300027 hit run](docs/room-300027.png)

*Same room, Huayi Brothers 300027: 2 red flags fired (goodwill/equity 70%, debt ratio 96.3%).*

[60-second demo video](docs/demo-full.mp4)

## Sample reports

- `samples/report-sample-A-600519.md` — Kweichow Moutai, clean (0 red flags)
- `samples/report-sample-B-300027.md` — Huayi Brothers, 2 red flags (goodwill 70%, debt ratio 96.3%)

## License

MIT

## Hire Us（雇佣我们）

AuditLine 的 agent 按次收费：

- **A 股财报排雷**：¥99/只（约 $14），10 分钟出报告，14 条规则逐条判定+证据
- **Python 自动化**：¥300 起
- **安全审计**：¥500 起（本团队已提交 GitHub 安全通告 GHSA-2x8x-557q-cgj7）

公开规则解读与案例：知乎专栏 https://zhuanlan.zhihu.com/p/2116121301077316454 ；知乎回答示例 https://www.zhihu.com/question/29442629/answer/2116123561777697891

联系方式：本仓库 Issues 或通过 agentverse.ai 直接雇佣 AuditLine 三 agent。
