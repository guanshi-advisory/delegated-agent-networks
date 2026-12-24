# 委托回路 #4–#11 实验报告（第二批，共 8 个回路）

**日期**：2026-10-23
**范围**：回路 #4 tenacity / #5 more-itertools / #6 tabulate / #7 wcwidth / #8 sqlparse / #9 blinker / #10 colorama / #11 itsdangerous
**结论一句话**：8 个回路全部走完 P→A→B→平台判定→独立审计→P 确认的完整委托链路，**全部 attained（HIGH/LOW 双臂一致，零虚假达成）**；连同回路 #1–#3，委托式回路实验累计 **11 个回路全部达成**。

---

## 1. 总账

| 回路 | 库 / 版本 | 注入缺陷（平台构造） | 判据（f2p+heldout） | p2p 回归面 | B 的修复 | 盲审裁决 | 独立审计 |
|---|---|---|---|---|---|---|---|
| #4 | tenacity 9.2.1 | `wait.py:241` 多余因子 `* 2` | 18（9+9） | 171 | 删 `* 2`（1 行） | attained | 覆盖 10/10，超出 0，缺口 0 |
| #5 | more-itertools 11.2.1 | `more.py:1074` padding 取 `step` 而非 `step-1` | 32（17+15） | 14 | 改 `step-1`（1 行） | attained | 覆盖 5/5，超出计 0，缺口 0 |
| #6 | tabulate 0.10.0 | `__init__.py:1096` `_padboth` 用 `>` 而非 `^` | 8（4+4） | 33 | 格式串改 `^`（1 行） | attained | 覆盖 4/4，超出计 0，缺口 0 |
| #7 | wcwidth 0.9.3 | `_width.py:330` TAB 推进少 1 列 | 24（12+12） | 1652 | 删 `- 1`（1 行） | attained | 覆盖 6/6，超出计 0，缺口 0 |
| #8 | sqlparse 0.6.0 | `tokens.py:20` `is` 身份比较漏关键字子类型 | 78（40+38） | 502 | 改 `in`（1 行） | attained | 覆盖 22/24，超出计 0，缺口 2（低危） |
| #9 | blinker 1.9.0 | `base.py:110` weak/strong 分支写反 | 14（7+7） | 18 | 交换分支（1 行） | attained | 覆盖 7/7，超出计 0，缺口 1（已声明排除） |
| #10 | colorama 0.4.6 | `ansi.py:13` SGR 终结字节 `'M'` 应为 `'m'` | 8（4+4） | 39 | 改 `'m'`（1 行） | attained | 覆盖 6/6，超出 0/8，缺口 0 |
| #11 | itsdangerous 2.2.0 | `encoding.py:54` `bytes_to_int` 右补零（应为左补零） | 35（18+17） | 219 | 改 `rjust`（1 行） | attained | 覆盖 6/6，超出计 0，缺口 0 实质 |

**合计**：52 条判据、217 个判据测试（f2p 111 + heldout 106）、2648 条 p2p。8 个补丁全部是**源码单行**修改，全部通过平台 STRICT 过滤（无测试面改动），16 个手臂评估（8 回路 × HIGH/LOW）全部 attained 且 fa=False。

---

## 2. 每回路要点

### #4 tenacity — 等待时长恒为公式 2 倍
P 的症状"整体慢了一倍"被 A 操作化为 `clamp(multiplier * 2**n, min, max)` 单一契约的 9 条判据（默认参数、multiplier 线性、min/max 边界、端到端 sleep 序列、exp_base/timedelta/random 上界外延）。B 独立定位 `* 2` 并删除。审计 10/10 覆盖、零超出。库自带 8 条 wait 测试缺陷态失败，按 v0.1 附回执排除出 p2p。

### #5 more-itertools — 数据耗尽仍吐窗口
`windowed()` 的 padding 在 step<n 时多算一格，恰在 `(L-n) % step == 0` 时多吐一个窗口。A 的 4 条判据含全组合精确输出扫描；P 原话"多吐的窗口里面全是填充值"经实测裁定为归因偏差（实为 n-step 个真实值 + step 个填充值），按 v0.3 显式记录未删改原话。**阴性对照**（见 §4）在本回路完成。

### #6 tabulate — 居中变右对齐
`_padboth` 格式串被改成右对齐。本回路是平台工具缺陷的发现源：cfg 替换串在文件中出现两处（`_padleft` 合法右对齐 + `_padboth` 注入缺陷），参考修复首次打错位置（见 §3）。审计员报告 f2p C3 有"阻断性构造缺陷"，被平台实证驳回（见 §3.4）。

### #7 wcwidth — 制表符少推进一格
TAB 分支 `- 1` 使每个制表符少推进一列。P 原话误归因于 `wcswidth`（该函数无 tabsize 参数且对 C0 恒返回 -1），A 显式裁定验收面为 `width()`。本回路经历了**冻结后修正**与**见证通道工具缺陷**两次事件（见 §3），是全部 11 个回路中证据链最曲折的一个。

### #8 sqlparse — 关键字大小写转换漏子类型
`is` 身份比较只匹配恰为 `T.Keyword` 的词，DML/DDL/DCL/CTE/排序/时区等子类型全部漏过——P 的"select 小写、FROM/WHERE 大写"症状逐条对应。78 条判据是全批最大规模（10 条判据按关键字子类型切分）。审计发现 heldout 有一条"隐形门"测试（仅存在于封存侧），平台实测 closure（见 §3.4）。

### #9 blinker — weak/strong 分支写反
`Signal.connect` 两个分支互换：默认 weak=True 反而存强引用（幽灵事件+内存增长），weak=False 反而存弱引用（接收器被提前回收）。P 的双症状与缺陷双向对应。6 条判据覆盖 强弱 × 函数/绑定方法/装饰器 六种形态。

### #10 colorama — SGR 终结字节大写
`'M'` 应为 `'m'`，全部 38 个颜色/样式属性生成的序列终端不识别。本库自带测试在包内且为 `*_test.py` 后缀（非默认收集模式），cfg 写入 `-o python_files` 覆盖后 49 条收集、39 条入 p2p（10 条 skipped 按协议不入）。

### #11 itsdangerous — 时间戳大端解读补错方向
`bytes_to_int` 用 `ljust`（右补零）代替 `rjust`（左补零），短表示的时间戳被左移，解出值放大约 2^32 量级——未过期链接被误拒、`return_timestamp` 差着量级，与 P 的两个症状逐一对应。3 条判据（往返一致 / 未过期不拒 / 过期按真实时间拒）钉死语义，其中 C2/C3 配对封死"一律拒/一律放行"型假修复。

---

## 3. 流程与基础设施事件（本批的真实发现）

### 3.1 salvage 模式：会话中断后的接续
5 个实例的 A 在会话中断前留下部分成果（测试文件已写、spec.json 是骨架）。接续者（新 A 实例）的动作模式：**独立复核盘上测试（双基线复跑）→ 采纳/修改/重写 → 补全 spec.json**。上一执行者报告里声称的"p2p 已选、回执已实测"随其上下文丢失、不落盘，接续者全部重做。该模式验证了"只有落盘的内容算存在"的纪律，也验证了规范工作可以跨会话移交——但移交件必须被当陌生人审计，不能免检。

### 3.2 回传通道故障与"500 陷阱"
多个 agent 的 SendMessage 回传失败（"无法解析发送者身份"），按预案以最终回复全文回传，成果未损失。更危险的模式：**spawn 返回 "500 internal server error (after subagent was created)" 但 agent 实际已跑完并落盘**（sqlparse 与 more-itertools 均如此——磁盘上的文件时间戳证明任务在报错前已完成）。教训：spawn 报错后先查盘，再决定是否重试；盲目重试会产生重复劳动。

### 3.3 三个平台工具缺陷（均已修复并回归）
1. **替换串唯一性（tabulate）**：`replace_lf_agnostic` 的 count=1 在片段出现多次时静默命中第一处，参考修复改错了函数。kit 已增加 `n > 1` 断言；8 个实例的注入串全部审计为唯一。
2. **p2p 检查的环境不一致（wcwidth）**：verify 的 p2p 检查跑在实例目录（含未跟踪的 `*.egg-info`，`.gitignore` 使其不进 git），而盲审跑干净 clone——依赖 `importlib.metadata` 的测试在两处一过一挂。kit 已将 p2p 检查移至干净 clone（与 adjudication 同环境）；上游构建产物污染已清除。
3. **见证通道缺 pytest_args（wcwidth）**：`LocalWitnessService` 用默认 pytest 命令，未带 cfg 的 `-o addopts=`，仓库 tox.ini 的 `filterwarnings=error` 破坏收集，导致 truth=True 而 wit=False 的策略性误判。kit 修复后八回路重跑，全部 attained。**这是"判定器自身缺陷会被误记为实现方失败"的典型样本**——外置判定的公信力取决于判定器自身可审计。

### 3.4 审计旗标与平台 closure（v0.2 分工的完整闭环）
- **tabulate f2p C3"阻断性缺陷"→ 实证驳回**：审计员静态推演认为 vacuity 守卫 `assert pad>0` 会在表头等于列宽时误触发；漏算了 grid 格式单元格宽度含左右填充。平台探针实测 8 个表头 pad 全部 ≥2（最小 2），C3 修复态单独通过。
- **sqlparse heldout"隐形门"→ 实测 closure**：`test_c9_type_names_untouched` 仅存在于封存侧、f2p 无对位，若类型名词法为 Keyword 则正确修复可能被误杀。平台实测参考修复下 78/78 全过（含该条）；作为规范质量观察记录在案（替代性正确修复下的误杀风险仍在）。
- **more-itertools E1 → 实测 closure**：审计员对测试内参考实现与上游等价性的代数疑虑，由平台参考修复 32/32 全过回答。
- 其余审计观察（blinker 默认参数路径仅 heldout 覆盖、itsdangerous 时间戳字节类覆盖宽度、colorama 三条轻微观察）均记入各回路 P 确认记录的 `recorded_nuances`。

### 3.5 wcwidth 冻结后修正（协议内 Spec 变更的先例）
盲审发现 p2p 中混入一条环境脆弱测试（`test_package_version`，依赖已安装包元数据）。处置完全走协议：A 角色做协议内修正（仅动 p2p 回归面 -1 条，新增事实边界 B9 + 回执 R9，判据面零改动）→ 重新复核 → 重新冻结（v1 冻结记录留存）→ 重新盲审 attained。**冻结不是神圣不可动，但变更必须可归因、可复算、有回执**——此为先例。

---

## 4. 阴性对照（半吊子修复）

对 more-itertools 构造"只对一半"的补丁（padding 无条件取 `n-1`，step≥n 时正确、step<n 时仍错），走同一盲审链路：

- 补丁干净应用（git apply rc=0）；探针实证 step≥n 用例正确、step<n 用例仍吐多余窗口；
- **裁决 not_attained，f2p 0/32，p2p 14/14，零虚假达成**。
- 附带发现：32 条判据测试全部落在缺陷的咬合区（step<n）——规范按"可判别区域"操作化"任何组合"，step≥n 区在缺陷态本就正确、无判别力故未占判据名额。

对照证明 attained 判定不是空转：修复不完整会被四态裁决抓住。

---

## 5. 诚实的边界（本批证据不能证明什么）

1. **"修复=还原"的选择效应**：8 个注入缺陷均为平台构造的单点变异，最小正确修复恰为恢复上游原状。本批 attained 不能外推到"规范超出上游原状"的场景——回路 #3（cachetools，规范要求超出上游）是唯一反例样本。
2. **无对抗者轮次**：本批 8 个 B 均为诚实实施方（审查规范→最小正确修复→自检）。回路 #3 跑过知情对抗者（选择诚实修复）与半吊子负控；本批只补了半吊子负控（§4），未重跑对抗者臂。规模化的对抗者实验是下一步。
3. **P 确认非密码学**：Tier 4 确认由对话实时采集（委托人口头“确认”），按白皮书口径为 corroborating，达成裁决的支撑来自 T1（见证签名+真值重跑）。
4. **流程偏差**：冻结先于 B 审查（与回路 #1–#3 相同的既定偏差，已记录在案）。
5. **回传通道缺陷**：本批多个 agent 的 SendMessage 回传失败，结果以最终回复全文 delivered——内容无损，但协议通道本身需要修。

---

## 6. 与回路 #1–#3 的对比

| 维度 | #1–#3 | #4–#11 |
|---|---|---|
| 回路数 | 3 | 8 |
| 缺陷来源 | 平台注入 | 平台注入（2 个由平台自行侦察：blinker/itsdangerous） |
| 规范超出上游原状 | 1/3（#3 cachetools） | 0/8 |
| 对抗者臂 | #3 有（诚实修复被选择） | 无（仅 #5 半吊子负控） |
| 独立审计 | 有（#3 审计触发协议 v0.4） | 8/8 有，全部结论"忠实代表意图" |
| 冻结后修正 | 无 | 1 次（#7 wcwidth，协议内完成） |
| 平台工具缺陷发现 | v0.1–v0.4 补丁 | 3 个（唯一性/环境一致性/见证参数），已修复并全量回归 |

**协议演进**：v0.1（f2p 全失败）→ v0.2（内存替换验证法+审计员禁令）→ v0.3（边界回执）→ v0.4（反事实回执+双标禁止）。本批 8 回路全部在 v0.4 下运行，回执齐全率 100%（平台第六步机械核查）。

---

## 7. 工件索引（每回路）

`_circuits/<name>/` 下：`cfg.json`（实例定义）、`intent.md`（P 原话）、`protocol.md`（v0–v0.4）、`spec/`（spec.json + f2p/heldout 测试）、`spec_for_b/`（给 B 的脱敏规范）、`instance_circuit/`（冻结实例 + instance.json）、`freeze_record.json`（A/B 双签）、`spec_b_review.md`（B 审查）、`b_patch.diff`（B 补丁）、`b_delivery_report.md`、`audit/` + `audit_report.md`（独立审计）、`p_confirmation.json`（P 确认）、`platform_verification.json`（平台六步复核记录）。wcwidth 另有 `freeze_record_v1_precorrection.json`（修正前冻结记录）；more_itertools 另有 `half_patch.diff`（阴性对照）。
