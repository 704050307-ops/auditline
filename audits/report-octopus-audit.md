# Octopus-SI-OS 安全审计（独立，2026-12-12）

**目标**：miuuyy/Octopus-SI-OS @ main（2026-12-12 clone）
**范围**：内核面——process authority（Seatbelt/AppArmor profile 生成）、policy/grant 计算、interface 进程生命周期、app-server、ledger 持久化、tool registry
**方法**：宣称 vs 实现对照（docs/security-model.md + contracts/POLICY.md 为宣称基线），静态审计 + 危险模式扫描
**结论**：**审计范围内未发现可成立的安全缺陷。** 与 openminion F3（本组 12-12 同日提交 GHSA-2x8x-557q-cgj7，高危）形成对照。

## 逐层核验记录

### 1. 沙箱 profile 生成（process_authority）

| 检查点 | 宣称 | 实现 | 判定 |
|---|---|---|---|
| macOS Seatbelt 默认模式 | 默认 enforced | `ProcessSandboxMode::Enforced` 为 `#[default]`（process_authority.rs:18-23） | ✓ |
| 模式变更方向 | 只能收窄 | `sandbox_mode == original || == Enforced`（process_authority.rs:230） | ✓ |
| Seatbelt 路径 regex 转义 | 路径按字面量发布 | `MacosRegexAtom::Character` 对 `\\.^$|?*+()[]{}` 全转义（process_authority.rs:1970-1980） | ✓ |
| profile 文件自保护 | 写权限进程不能改 profile | write_macos_profile 末尾追加 `(deny file-write* (regex <profile路径>))` guard（:1899-1912） | ✓ |
| profile 字符串 | UTF-8 + 无控制字符 | macos_profile_string 拒绝控制字符 + 长度上限（:1877+） | ✓ |
| AppArmor 路径转义 | 字面量发布 | `literal()` 转义 `\\"*?[]{}^`、拒绝控制字符、要求绝对路径无 `..`（linux.rs:863-889） | ✓ |
| Linux 无沙箱后端 | 拒绝启动（不静默降级） | prepared 路径返回 Err，无 fallback 到 unconfined | ✓（与宣称一致） |

### 2. Policy / grant（octopus-policy，997 行）

- 纯计算 crate：`form_narrowed_interface_policy` 只做交集/收窄，无 I/O、无 record 信任路径
- `ArtifactAccess` 掩码/交集（masked_by_verbs/intersect）实现完整，未见"读 record 里的 grant"路径 → "Nothing a model writes into a run record becomes a right" 成立
- 环境变量名/值校验（validate_policy_variable_name/value）拒绝非法名

### 3. interface 进程生命周期（interface_life.rs 6,445 行）

- 环境变量：`is_reserved_life_env` 拦截保留名，声明侧与传递侧双重校验（:2033/:2050/:2073/:2089/:2105）
- 生产代码无 shell 拼接（`/bin/sh -c` 仅出现在 `#[cfg(test)]` 清理测试中，:4302）
- spawn 前校验 executable 所有权/来源（resolve_spawn_life_executable + executable_file_stamp 十元组指纹）

### 4. app-server（spine）

- 无 TCP 监听面：app-server 是进程内 spine（arrival/commit/artifact cache），对外面由 app 客户端 Unix socket 承担 → 无可攻击的 HTTP 面（与 openminion api/server 的 18789 形成对比）

### 5. ledger（durable_ledger.rs）

- 每行 write_all + flush + **sync_all（fsync）**（:640-648），append 失败 `panic!("fail-closed, not skipped")`
- 无行级哈希链，但安全模型未宣称哈希链；same-user 篡改已被 docs/security-model.md 明确列为非威胁边界 → 不构成 finding

### 6. tool registry / tool handlers

- registry 不自动下载安装（无 install/download 路径），工具安装走 registry 打包分发 → 无供应链自动拉取面

## 残余观察（非 finding，供维护者参考）

1. `allows_sandbox_delegation`/`allows_process_signals`（process_authority.rs:60-69）：descriptor 可声明信号/沙箱委派能力，滥用面取决于生态中是否出现声明这些能力的恶意包——与安全模型"Installed packages 是信任的代码"定位一致，属设计而非缺陷。
2. `macos_publication_patterns` 的二分装包逻辑（:1809-1846）复杂度高（profile 长度限制下的贪心+二分），正确性靠测试覆盖；未见明显错误但值得模糊测试关注。
3. `octopus-ee` 允许 `shell` WorkerEnvironmentKind（lib.rs:654/673）——shell 环境需操作者显式授权，符合"full-access room 无沙箱可保护"的宣称。

## 元结论

Octopus-SI-OS 的防御密度显著高于同生态平均水准：宣称的每一条不变量都有对应代码证据（默认 Enforced、收窄-only、双平台路径转义、fsync fail-closed）。**与同日提交的 openminion F3（localhost API 零鉴权 → drive-by agent takeover）形成「同生态两端」**：Neon 的身体（Octopus）硬，Neon 用的门房（openminion 网络面）破。这支持一个判断：攻击面集中在「为原型速度牺牲鉴权的 Python 服务层」，而非 Rust 内核层。

审计人：独立审计（DeepSeek AI 劳动 + 人类主体）
关联产出：auditline 仓库 https://github.com/704050307-ops/auditline
