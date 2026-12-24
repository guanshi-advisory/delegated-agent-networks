# 协议 v0.13：规范 schema 契约化——把"平台自由裁量"变成"按契约映射"

**日期**：2026-10-25
**关联**：报告 62（v0.12 对抗迭代）、61（#18 一次性终审）
**结论**：`spec_schema.py` 把规范字段的同义集与结构约束写成显式契约。平台行为从"我判断怎么改"变为"按契约映射"，且**契约外的缺失一律退回 A，平台不得自行补**。实证中它抓到了既有 verify 漏掉的一个真问题（#17 的回执悬空引用）。

---

## 1. 问题：三次交付，三次手工修补

#18 的 A 三次交付 `spec.json`，字段命名三次不一致：

| 交付 | 不一致处 | 平台的处置 |
|---|---|---|
| draft-1 | `f2p_ids` / `guard_ids` 均为裸名 | 无需处理 |
| （平台归一化） | — | 手工去前缀（无留痕） |
| draft-2 | `f2p_ids` 带 `tests/xxx.py::` 前缀、`guard_ids` 不带；回执用 `boundary`、`output`、`verdict` | 又手工补 `boundary_id`、`observed_*` |
| （平台二次归一化） | — | 手工改写披露文字（**结果自指泄漏、文字互相矛盾，被 B 在盲态下发现**） |

**问题不在字段名不统一，而在平台每次都在自行决定怎么改。** 这个决定过程：没有契约、没有留痕、无法被审计。

它和 #17/#18 记录的"审计材料由平台准备"是同一类独立性缺口，但更隐蔽：**材料的生成规则掌握在被审计对象手里**。审计员看到的是平台整理后的规范；如果平台整理错了（如 #18 那次"边界清单空壳"其实是平台取错键），审计会基于错误材料作出判断——而审计无从知道这一点。

## 2. 契约设计

### 同义字段组（组内任一存在即可）

| 规范名 | 接受的同义名 |
|---|---|
| `type` | `type` / `kind` |
| `statement` | `statement` / `excluded` |
| `boundary_id` | `boundary_id` / `boundary` |
| `observed_defect` | `observed_defect` / `output` / `method` |
| `observed_fixed` | `observed_fixed` / `verdict` |

### 六条结构约束

1. 顶层必需：`criteria` / `boundaries` / `boundary_receipts` / `f2p_ids` / `heldout_ids` / `p2p_ids`
2. 判据必需：`id` / `falsifiable_form` / `rationale`，且至少挂一个测试 ID
3. 边界必需：`id` / `type` / `statement`
4. 回执必需：`id` / `claim` / `command` / `boundary_id` / `observed_defect` / `observed_fixed`
5. **ID 字段内格式一致**：同一字段不得混用带前缀与裸名
6. **交叉引用完整**：回执的 `boundary_id` 必须在 boundaries 里；判据引用的测试必须在 `f2p_ids ∪ heldout_ids` 里；`guard_ids ⊆ f2p_ids ∪ heldout_ids`

### 三种模式与一条界线

| 模式 | 行为 | 用途 |
|---|---|---|
| `check`（默认） | 只报告违约与可归一化项 | 起草期自查 |
| `--autofix` | 按契约机械映射并写回，动作记入 `platform_normalization` | 平台侧归一化 |
| `cfg.strict_spec_schema=true` | 违约即失败（verify 第 0a 步） | 新回路强制 |

**界线**：`autofix` 只能做契约列出的映射（去前缀、同义名替换、补 `guard=false`）；**契约外的缺失（如判据缺 `rationale`）一律 FAIL 并退回 A，平台不得自行补**。这条划清了"机械归一化"与"替 A 写规范"。

## 3. 实证

### 自检 6/6

| 用例 | 期望 | 结果 |
|---|---|---|
| 合法规范 | PASS | PASS |
| 判据缺 `rationale` | FAIL | FAIL |
| 同义字段可修复 | PASS（有 fix） | PASS（6 项 fix） |
| 混合 ID 格式 | FAIL | FAIL |
| 回执指向不存在的边界 | FAIL | FAIL |
| 判据引用不在清单的测试 | FAIL | FAIL |

### 对 4 个真实规范

| 回路 | 结果 |
|---|---|
| #18 tqdm_sizeof（draft-2） | PASS（36 项可归一化） |
| **#17 tqdm_interval** | **FAIL：回执 R7 指向不存在的边界 `P2P-BASELINE`** |
| #13 wcwidth_skew2 | PASS（17 项） |
| #14 more_itertools_capability | PASS（37 项） |

### #17 的悬空引用：既有 verify 漏掉的真问题

`circuit_kit` 的回执检查只看 `observed_*` 字段是否存在，**不校验 `boundary_id` 是否指向真实边界**。#17 的 R7 声称"既有套件 150 passed / 13 skipped，说明本委托不改变任何既有行为"——claim 是对的，但它挂在一个不存在的边界 `P2P-BASELINE` 上（boundaries 只有 BD1–BD6）。

这条缺陷穿过了 #17 的**六步复核、盲审、独立审计、冻结、P 确认**全流程，直到 schema 引入才被发现。

**处置**：记为存量缺陷，不追溯否定 #17 的 attained（悬空引用不影响判定结论——R7 的 claim 是事实陈述，只是挂错了边界）；新回路强制 strict schema。

### 另一次现场验证

本轮把 schema 挂进 verify 时，`spec.json` 的 ID 又变回了带前缀格式（A 的 agent 在结束前重写了文件），导致 `guard_split` 匹配 0 条、verify 失败。用 `--autofix` 一条命令修复并重跑通过——**这正好演示了工具的价值：同样的修补，之前是手工三次，现在是一次契约映射**。

## 4. 这一版的真正意义

**判定链的独立性不只取决于"谁做判断"，也取决于"材料怎么来"。**

| 层 | 缺口 | 对策 |
|---|---|---|
| 谁判定 | 判定权必须外置（白皮书 §3.2 的核心） | 独立审计 + 三上下文 + 盲态 |
| 判定依据什么材料 | **材料由平台整理，规则不透明** | **v0.13：schema 契约化** |
| 谁评价审计 | 平台实测审计假设（R9） | **未解决**（报告 60 §6.3、62 §7.2） |

v0.13 解决的是中间那层。它让"平台对规范的任何改动"都可追溯到契约条款，而不是"平台觉得该这么改"。

## 5. 诚实限度

1. **schema 只约束形态，不约束内容**。它能保证"回执有 `observed_defect` 字段"，不能保证"该字段写的是真的观测"。后者仍靠审计与 R9 实测。
2. **同义字段集是我定的**。为什么接受 `output` 而不接受 `result`？这个选择本身就是一种裁量。缓解方式是：把它写进协议（可被引用、可被质疑），而不是留在我的脑子里。
3. **strict 模式会误伤存量**。#17 在 strict 下会 FAIL，而它已 attained。目前的处理是"存量不追溯、新回路强制"，但这意味着**同一套协议对历史与未来适用不同标准**——这是一个需要委托人 P 知情的取舍。
4. **仍未解决"谁评价审计"**。schema 让材料可审计，但"审计的假设是否成立"仍由平台实测（R9）。这是三层独立性里最硬的一层，目前没有对策。
5. **`spec_schema.py` 与 `normalize_spec.py` 功能重叠**。前者是契约版，后者是临时版。后者应废弃，但本轮未删（避免影响可能引用它的脚本）。
