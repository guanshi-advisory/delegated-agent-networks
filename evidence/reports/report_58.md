# 判据 lint 分诊闭环：97 → 0（九轮误报修正与牙齿验证）

**日期**：2026-10-25
**关联**：报告 56（协议 v0.9 + criterion_lint）、报告 57（lint 接入 verify + 回溯 97 条）
**结论**：回溯扫描的 97 条硬发现**全部是误报**——零真阳性。lint 经九轮规则精化后，全语料 325 个测试 **0 硬发现 / 5 信息项**，并通过"牙齿验证"（真问题仍被抓）。

---

## 1. 这一轮做了什么

报告 57 留下的状态是：全语料 97 条硬发现，集中在 7 个回路，**未逐条分诊**，并明确标注"是工作清单不是判决"。本轮做两件事：

1. **分诊 top 3**（`_circuit2` 30 / blinker 18 / tenacity 17）→ 逐条查代码 → **全部是误报**；
2. 沿误报根因改 lint 规则 → 重扫全语料 → 剩余 32 条 → 继续分诊 → 再改 → 直至 0。

## 2. 九类盲区（每一类都对应一种真实的测试写法）

| # | 盲区 | 真实写法 | 修法 |
|---|---|---|---|
| 1 | 被测模块识别 | `_circuit2` 测 click，但运行时默认 `{wcwidth}` | `auto_modules()`：从 import 推断，排除 stdlib/测试框架 |
| 2 | helper 内有断言 | `_assert_visible_contract()` 内 4 条断言 | helper 有 assert → helper 模式合法，不报 |
| 3 | 工厂/计算型 helper | `_state()` / `_expected()` 本就不该有断言 | 只要**有一个**被调 helper 有断言即合法 |
| 4 | 多层 helper 派生 | `_render()` → `tabulate()`，断言引用 `_render` 结果 | `impl_helpers` 纳入 `derived` 的 known 集 |
| 5 | 类继承实现 | `class _ClockSigner(TimestampSigner)` | `_helper_map` / `helper_names` 纳入 `ClassDef` |
| 6 | 闭包回调 | `sig.connect(receiver)` → `sig.send` → `receiver` → `log.append` | 注册调用的回调体内所有名字 → 实现可达 |
| 7 | 绑定方法 / 装饰器 / 容器回调 | `connect(listener.on_event)`、`@sig.connect_via(...)`、`Retrying(sleep=slept.append)` | 实例→类→方法体；装饰器注册；容器 base 变量 |
| 8 | 异常捕获 | `with pytest.raises(E) as exc: assert exc.value.x == ...` | `With`/`ExceptHandler` 捕获变量 → 实现可达 |
| 9 | 被实现接收的参数 | `fn(source); assert source.pulled == 3`、`fn(gen())` | impl 调用的实参 → 实现可达（实现可任意读写其状态） |

外加一类**信息项**而非失败：

| 类 | 含义 | 处理 |
|---|---|---|
| `vacuity_guard` | `assert padded_seen` 防"循环一次都没跑" | 归信息项（合法自检） |
| `oracle_selfcheck` | 引用测试内 `re.compile()` 对象的预言机自检 | 归信息项（须有配套差分断言） |

## 3. lint 自身出的三个 bug（都是本轮引入的）

1. **死循环**：闭包分支里 `derived.add(x)` 对已存在的名字也置 `changed = True` → `while changed` 永不退出 → 扫描挂起被 SIGTERM。修：加 `not in derived` 前置判断。
2. **替换不命中**：我以为 `assert_in_helper` 是多行实现，实际是一行版（`kind = ... if called & helper_names else "no_assert"`）→ `str.replace` 静默失败，改动未生效，扫描数字不变，误以为"规则没用"。
3. **selftest 期望与规则不同步**：规则改成"helper 有断言即合法"后，selftest 的 `test_helper`（helper 内有 `assert s`）不再被抓，期望仍写着要抓 → selftest FAIL。修：新增 `test_bare_helper` + `_bare()`（真裸 helper）作为 `assert_in_helper` 的正样本。

## 4. 牙齿验证（放宽的护栏）

九轮放宽之后，最大的风险不是误报而是**失牙**——规则太松，真问题也放过。因此构造混合样本 `_lint_teeth.py`（8 个测试）：

| 样本 | 期望 | 实测 |
|---|---|---|
| 恒真断言（自建正则匹配自建字符串） | 抓 | ✅ `tautology_suspect` |
| 断言藏进无断言 helper | 抓 | ✅ `assert_in_helper` |
| 正常直接断言 | 过 | ✅ |
| helper 内有断言 | 过 | ✅ |
| 异常捕获断言 | 过 | ✅ |
| 生成器被实现消费（`fn(gen())`） | 过 | ✅ |
| 收集器（`seen.append(parse(...))`） | 过 | ✅ |
| 空测试防护（`assert touched`） | 信息项 | ✅ `vacuity_guard` |

结果：**2 条硬发现 = 恰好两个真问题**，6 个合法模式全放过。

**过程中一次自我纠错**：样本 4 最初写成"嵌套函数 `cb` 由测试自己调用 `cb(1)`"，lint 报错时我第一反应是误报——查代码后确认 **lint 是对的**：`log` 完全由测试控制，对实现零约束，是真阳性。样本改为真实的"回调交给实现"形态（`fn(gen())`）后才通过。这条恰好演示了"抽查发现要先怀疑自己的样本"。

## 5. 最终数字与诚实限度

```
全语料 16 回路 / 325 个测试 / 0 硬发现 / 5 信息项（tabulate 的空测试防护）
#16 群组 verify 第 0 步：0 条硬发现（六步复核全过，部件 8/8 与 10/10、复合 6/6、既有 1676）
```

**诚实限度（必须随结论一起引用）**：

1. **0 硬发现 ≠ 规范完全正确**。lint 只检查"断言是否引用了被测实现"，**不检查"断言是否覆盖了意图的边界"**——#14 的 falsy/None 维度零覆盖、#16 的零分隔与同 URL 维度零覆盖，都是 lint 结构上抓不到的（那是独立审计的职责）。
2. **宽松规则本身可被利用**：把恒真断言写成引用实现派生变量的形式（如 `assert seen == seen`）仍会通过。lint 是"低成本的粗筛"，不是"判定"。
3. **97 条全部误报这个结果本身值得警惕**：它说明 lint 首版的假阳性率接近 100%，而报告 57 当时把它当作"工作清单"交给下一轮——如果当时就按清单去改规范，会浪费大量精力在正确的东西上。**工具的假阳性率决定它是否会被使用。**
4. 信息项 5 条（tabulate 的 vacuity guard）未逐一核对是否都真属"空测试防护"，仅按规则归类。

## 6. 方法论沉淀（补入协议 v0.9 R6 的实践注）

- **R6 的 lint 是"可执行的最小检查"，其价值取决于假阳性率**。误报率高的 lint 会让人不再看输出，等于不存在。
- **规则精化的标准循环**：抽查一条发现 → 读被测代码 → 判断真假 → 若误报，找出"哪种真实写法被漏判" → 补规则 → **重跑全语料 + 牙齿验证**。缺任一步都会滑向"改一个坏一个"。
- **牙齿验证必须常备**：每次放宽规则后重跑混合样本，确认真问题仍被抓。样本要覆盖已知的每一类真问题（恒真断言、裸 helper、空测试）。
- **不要用 lint 替代审计**：lint 管"写法"，审计管"完全性"。三次审计统计（#13 通过/#14 否决/#16 否决）说明后者才是稀缺品。
