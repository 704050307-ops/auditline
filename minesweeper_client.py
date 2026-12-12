#!/usr/bin/env python3
"""minesweeper 客户端：把 ~/bin/minesweeper 文本输出解析为结构化 Finding。

供 T1 AuditLine executor 使用（LangGraph 工具封装 + BAND 在线运行时直接调用）。
"""
import json
import re
import subprocess
import sys
from pathlib import Path

MINE_BIN = Path.home() / "bin" / "minesweeper"

# 红旗行示例: "[2] 商誉/净资产 = 70% ❌"
FLAG_RE = re.compile(r"^\[(\d+)\]\s+(.+?)(?:✅|❌|⚠️)", re.MULTILINE)


def run(stock_code: str, timeout_s: int = 300) -> dict:
    """跑 minesweeper 并解析。返回 {code, flags, summary, raw}。"""
    if not MINE_BIN.exists():
        return {"code": stock_code, "error": "minesweeper not installed", "flags": 0, "items": []}
    try:
        proc = subprocess.run(
            [str(MINE_BIN), stock_code],
            capture_output=True, text=True, timeout=timeout_s,
        )
    except subprocess.TimeoutExpired:
        return {"code": stock_code, "error": "timeout", "flags": -1, "items": []}
    text = proc.stdout or ""
    items = []
    sections = re.split(r"^\[(\d+)\]\s+", text, flags=re.MULTILINE)
    # sections: [pre, '1', sec1, '2', sec2, ...]
    for i in range(1, len(sections) - 1, 2):
        num, title, body = sections[i], sections[i + 1].splitlines()[0], sections[i + 1]
        verdict = "flag" if "❌" in body else ("warn" if "⚠️" in body else "ok")
        first_line = next((ln.strip() for ln in body.splitlines() if "✅" in ln or "❌" in ln or "⚠️" in ln), title.strip())
        items.append({"rule": title.strip(), "verdict": verdict, "line": first_line})
    flag_count = 0
    m = re.search(r"红旗:\s*(\d+)\s*个", text)
    if m:
        flag_count = int(m.group(1))
    veto = ("R01 退市孰低：退市孰低触发" in text) or ("R02 净资产为负：触发" in text) or (proc.returncode == 42)
    return {
        "code": stock_code,
        "flags": flag_count,
        "veto": veto,
        "exit": proc.returncode,
        "items": items,
        "raw": text,
    }


def as_findings(result: dict) -> list:
    """把 minesweeper 结果转成 rules.py 的 Finding 结构（RuleFindings）。"""
    from pathlib import Path as _P
    findings = []
    if result.get("veto"):
        findings.append({
            "rule_id": "R00", "severity": "veto",
            "statement": "minesweeper 一票否决触发（退市孰低/净资产为负）",
            "evidence": result["raw"].splitlines()[3] if len(result["raw"].splitlines()) > 3 else "",
        })
    for it in result.get("items", []):
        findings.append({
            "rule_id": "M", "severity": "high" if it["verdict"] == "flag" else "ok",
            "statement": it["rule"],
            "evidence": it.get("line") or it["rule"],
        })
    return findings


if __name__ == "__main__":
    code = sys.argv[1] if len(sys.argv) > 1 else "600519"
    result = run(code)
    print(json.dumps(result, ensure_ascii=False, indent=2)[:3000])
