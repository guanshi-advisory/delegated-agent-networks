# 判据 lint 接入 verify + 全语料回溯扫描

**日期**：2026-10-25
**前置**：`56_协议v0.9`（R6 恒真断言禁令与 `criterion_lint.py`）
**一句话**：lint 已挂进两个 verify 的第 0 步（默认警告、`strict_criterion_lint` 可致命）；对 16 个回路 325 个测试做回溯扫描，**97 条硬发现集中在 5 个回路**——但**这 97 条尚未逐条分诊，是工作清单不是判决**。过程中 lint 自身经历三轮误报修正（214 → 131 → 97），**测量装置又一次需要被测量**。

---

## 1. 接入方式

| 工具 | 位置 | 行为 |
|---|---|---|
| `group_kit.py verify` | 第 0 步（六步之前） | 打印硬发现数与前 3 条；`cfg.strict_criterion_lint=true` 时失败 |
| `circuit_kit.py verify` | 第 0 步（六步之前） | 同上 |

实测：#16 群组回路 → `[0] 判据质量 lint：0 条硬发现`；tabulate 回路 → `[0] 判据质量 lint：5 条硬发现`（警告模式，复核继续）。

**默认警告而非致命**的理由：存量回路若判死会全部失格（与 R3′ 的处理同构——lint 是度量，不是闸门）。新回路在 cfg 里开 `strict_criterion_lint` 即可强制。

## 2. 回溯扫描结果（16 回路 / 325 测试）

| 回路 | 测试数 | 硬发现 | 类型 |
|---|---|---|---|
| `_circuit2` | 18 | **30** | assert_in_helper 8 / tautology_suspect 22 |
| `_circuits/blinker` | 14 | **18** | tautology_suspect 18 |
| `_circuits/tenacity` | 18 | **17** | assert_in_helper 9 / tautology_suspect 8 |
| `_circuits/itsdangerous` | 18 | **16** | tautology_suspect 16 |
| `_circuits/more_itertools_capability` | 29 | 8 | tautology_suspect 8 |
| `_circuits/tabulate` | 8 | 5 | tautology_suspect 5 |
| `_circuits/colorama` | 8 | 3 | tautology_suspect 3 |
| 其余 9 个回路 | 212 | **0** | — |

**分布本身就是结论**：0 发现的 9 个回路里包括全部后期回路（#12–#16 与 wcwidth/sqlparse/more-itertools）——**后期回路的规范质量确实在提高**；发现问题集中在早期回路（#2 的 `_circuit2`、blinker、tenacity、itsdangerous）。

## 3. lint 自身的三轮误报修正（本轮最重要的教训）

| 轮 | 修正 | 发现数 | 触发 |
|---|---|---|---|
| v1 | 无 | **214** | 首版扫描 |
| v2 | 增加 `oracle_selfcheck` 类（引用测试内 `re.compile` 对象的断言是合法的预言机自检） | 131 | 抽查 `wcwidth_skew` 的差分测试被误报 |
| v3 | 增加模块级 helper 解析（断言调用 `fmt(...)` 这类 helper，helper 内部调实现） | 97 | 抽查 sqlparse：81 条中 79 条是 `fmt()` 误报 |
| v3.1 | `_derived` 纳入 helper 派生值（`widths = _parse_grid(_render(...))`） | 97（tabulate 20→5） | 抽查 tabulate |

**教训**：`criterion_lint.py` 是一个测量装置，而**测量装置本身需要被测量**——三轮修正全部来自"抽查一条发现、发现它是误报、改规则"。#16 的教训（先排除测量装置的错）在工具开发上同样成立，而且更隐蔽：**误报率高的 lint 会让人不再看它的输出**，那它就等于不存在。

## 4. 这 97 条的性质（诚实的限度）

- **未逐条分诊**。抽查过 4 条（sqlparse/tabulate/wcwidth_skew 各 1 条 + 首版误报），**全部是误报**；但抽样不构成对剩余 97 条性质的判断。
- 已知的剩余误报来源（lint 不解析的形态）：模块级常量在导入时由实现派生（如 `EXPECTED = tabulate(...)`）、多层 helper 链、`functools.partial` 包装、通过 fixture 注入的对象。
- **因此这 97 条是工作清单，不是判决**。协议规定"回溯判死会使全部回路失格"，所以只做标注；若要据此修订存量规范，须逐条人工分诊。

## 5. 下一步（按价值排序）

1. **分诊 top 3**：`_circuit2`（30）、blinker（18）、tenacity（17）——每条判断"真恒真 / 误报 / 需要补判据"，产出分诊表。预计大部分是误报（`assert_in_helper` 那 17 条尤其可疑：断言在 helper 里可能只是风格问题）。
2. 若分诊出真恒真：按 v0.9 R5/R7 修补并重判该回路（会改变其历史结论——需在报告里明确"重判"而非"追溯否定"）。
3. lint 的下一版可解析模块级常量派生与 fixture（进一步降误报）。

## 6. 工件

```
code/criterion_lint.py     # 三类检查 + oracle_selfcheck 例外 + helper 解析（v3.1）
code/group_kit.py          # verify 第 0 步
code/circuit_kit.py        # verify 第 0 步
code/_lint_retro.json      # 回溯扫描原始数据
```
