# 记录样例（Records）

本目录收录 22 个 JSON 文件，是实证线里若干代表性**冻结记录、判定输出与协议样例**的原件拷贝，用于让读者核对"一个回路从冻结到裁决"的字段形态与判定口径。**不是全部工件**——其余留痕文件（各回路的 `_wi1_check/`、初审版本 `*_preaudit.json` 等）可按需索取。

| 文件 | 来源 | 内容 |
|---|---|---|
| `freeze_record_sqlparse.json` | 回路 #8（sqlparse） | 冻结记录：`freeze_id`、`spec_hash`、冻结文件清单（`files`）、签署与签名载荷 |
| `eval_report_sqlparse.json` | 回路 #8（sqlparse） | 判定输出：`verdict`、`failure_predicate`、`arms`（high/low/probe/consumer）、`gates`、`criteria` |
| `p_confirmation_sqlparse.json` | 回路 #8（sqlparse） | 委托人确认（Tier 4）：`tier`、`confirmer`、`confirmed_object`、`confirmation_scope`、`evidence_chain_status` |
| `platform_verification_sqlparse.json` | 回路 #8（sqlparse） | 平台见证与真值重跑：`repo_commits`、`falsifiability`、`satisfiability`、`reversibility`、`p2p`、`coverage`、`receipts` |
| `freeze_record_wcwidth_group2.json` | 回路 #16（群组） | 群组回路的冻结记录（同字段结构） |
| `freeze_record_wcwidth_skew2.json` | 回路 #13（规范超出上游） | 冻结记录（同字段结构） |
| `eval_report_wcwidth_skew2.json` | 回路 #13 | 判定输出（`verdict: attained`） |
| `p_confirmation_wcwidth_skew2.json` | 回路 #13 | 委托人确认（Tier 4） |
| `freeze_record_more_itertools_capability.json` | 回路 #14（无外部基准） | 冻结记录 |
| `eval_report_more_itertools_capability.json` | 回路 #14 | 判定输出（审计否决后补强重判：`attained`） |
| `p_confirmation_more_itertools_capability.json` | 回路 #14 | 委托人确认（Tier 4） |
| `eval_report_wcwidth_group2.json` | 回路 #16（群组） | 判定输出（补强重判：`attained`） |
| `p_confirmation_wcwidth_group2.json` | 回路 #16 | 委托人确认（Tier 4） |
| `freeze_record_tqdm_sizeof.json` | 回路 #18（协议检验） | 冻结记录 |
| `eval_report_tqdm_sizeof.json` | 回路 #18 | 判定输出（两轮对抗迭代后：`attained`） |
| `p_confirmation_tqdm_sizeof.json` | 回路 #18 | 委托人确认（Tier 4） |
| `q01_sow_signed.json` | 协议样例 | L1/L2 委托书（SOW）双签样例：`doc_hash`、`signatures`、`signing_payload` |
| `q01_l1_good.json` | 协议样例 | L1 判定样例：`title`、`scope`、`facts`、`judgments` |
| `q03_l3_claim_good.json` | 协议样例 | L3 主张（claim）样例：`claim_id`、`claim_text`、`principal`、`vendor`、`metrics`、`go_live_date`、`go_live_evidence` |
| `q03_l3_verify_indeterminate.json` | 协议样例 | L3 判定输出样例（**不可定**）：三项指标的基线样本量均低于下限 300（120 / 80 / 100），证据不足 → `verdict: indeterminate` |
| `q03_l3_verify_tampered.json` | 协议样例 | L3 判定输出样例（**篡改**）：`claim_digest` 为全 0，与主张摘要不匹配 |
| `criterion_lint_retro.json` | 判据 lint 回溯扫描 | 判据质量检查器在全语料上的回溯结果（16 条） |

阅读提示：`eval_report_*.json` 的 `verdict` 取白皮书 §3.3 的四态（attained / partially attained / not attained / indeterminate）；`freeze_record_*.json` 是判定前冻结的材料清单，判定链只读冻结后的材料。样例中的姓名与主体均为占位符（如「王XX」），非真实姓名。
