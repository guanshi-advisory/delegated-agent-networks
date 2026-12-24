# 回路 #14 补强与重判：审计否决 → 规范修正 → 重判 attained

**日期**：2026-10-25
**前置**：`43_上游没有答案_新能力回路`（机械 attained 25/25，独立审计否决，P 暂缓）
**结论**：按审计书面处方补强规范 → **对抗核查证明洞已封闭**（WI-1 从 25/25 全过变为 8 条测试失败）→ 六步复核复过 → 重新冻结（`eb62c088…`）→ **B 的补丁按补强规范重新判定 attained 29/29** → P 作意图级确认。

---

## 1. 补强内容（审计处方的机械执行）

| 审计条件 | 补强动作 |
|---|---|
| G1：falsy 最后匹配零判据（WI-1 `result or default` 全过） | C3 两侧各补 1 条：f2p `test_c3_last_match_falsy_returned_asis`（`_Falsy` 对象身份 + 空串 + 0）、heldout `test_heldout_c3_falsy_via_len_returned_asis`（`__len__=0` 对象身份 + 类型） |
| G1：None 最后匹配零判据（WI-2 None 哨兵全过） | C3 两侧各补 1 条：f2p `test_c3_last_match_none_returned_asis`、heldout `test_heldout_c3_none_last_match_not_default`（含 pred 显式匹配 None 的情形） |
| G2：文档如实被降级为 docstring 非空（WI-3） | C7 澄清机械覆盖范围（只保存在与非空）；新增边界 **B7**：措辞真伪无机械判据，移交人工评审——不允许以 C7 冒充该保证 |
| WI-4（物化实现合规但违背 P 动机） | **不封闭**：B4 边界放行，P 明言"我不管怎么修"，实现自由在委托授权内；审计亦未要求封闭。如实记录为已声明边界 |

判据规模：f2p 13→15，heldout 12→14，合计 25→29；边界 6→7。

## 2. 对抗核查（补强的意义证明）

把审计构造的 WI-1 错误实现（`return result or default`）注入干净副本并正确导出后实测：

| 规范版本 | WI-1 的结果 |
|---|---|
| 旧规范（25 条） | **25/25 全部通过**（初审误判 attained 的直接原因） |
| 补强规范（29 条） | **8 条失败**：f2p 4 条（c3 falsy、c3 None、c4 no_match、c6 truthiness）+ heldout 4 条（c3 falsy、c3 None、c6 两条）——**含全部 4 条新判据** |

**洞已封闭，且是判据抓住的，不是运气。** 对抗核查工件留存于 `_wi1_check/`。

## 3. 重跑与重判

| 步骤 | 结果 |
|---|---|
| 六步复核（补强规范） | 缺陷态 15+14 全失败；R 参考实现 29 全过；revert 复失败；p2p 765 零幻象；覆盖 15/15+14/14 |
| 重新冻结 | spec_hash `eb62c088…`（旧冻结 `bf53eecb…` 留存 `freeze_record_v1_preaudit.json`；旧判定留存 `eval_report_v1_preaudit.json`——**否决与误判的记录不抹平**） |
| 重判 B 补丁 | **attained 29/29**，p2p 765/765，三上下文一致，fa=False，断言多样性 29/29，R3′ 差分闭合 |
| P 确认 | 作出（Tier 4 corroborating），附前提记录：本轮确认部分依赖"B 的交付恰好正确"这一幸运事实；WI-3 类欺骗按 B7 移交人工评审 |

## 4. 这个过程 itself 的产出（比 attained 更重要）

1. **审计否决 → 规范修正 → 重判的闭环走通了**，且闭环的每一环都有工件：否决报告、补丁记录（amendment 段）、对抗核查、新旧冻结/判定双档留存。
2. **对抗核查应成为审计否决后的标准动作**：补强是否真封闭了洞，要用"错误实现在新规范下失败"来证明，而不是用"新测试存在"来假定。本次 WI-1 的 25/25→8 失败就是该动作的模板。
3. **补强的执行者是平台（按审计书面处方），不是 A**——A agent 未恢复。处方内容来自审计（独立第三方），平台实现为机械执行，已披露。这与"平台自造判据"的区别在于：判据的**内容**由审计规定，平台只做落地。
4. **B7 是本条产品线的一处诚实边界新增**：docstring 措辞真伪不可机械判定。它意味着"文档如实"这类软要求在产品里只能以人工评审或免责声明存在，不能包装成机械判据——与 37 号报告"平台不判判断对不对"的分工表同向。

## 5. 工件

```
_circuits/more_itertools_capability/
  spec/spec.json（status: draft_amended → platform_verified，含 amendment 段）
  freeze_record.json（eb62c088…）/ freeze_record_v1_preaudit.json（bf53eecb…）
  eval_report.json（attained 29/29）/ eval_report_v1_preaudit.json（attained 25/25，旧规范）
  audit/audit_report.md（否决原报告）
  _wi1_check/（对抗核查：WI-1 注入副本，8 条失败实录）
  p_confirmation.json（补强后确认，附前提记录）
```
