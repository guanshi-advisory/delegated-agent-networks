# 委托式智能体网络（Delegated Agent Networks）V2.0.1

Guanshi Advisory&nbsp;&nbsp;|&nbsp;&nbsp;**GSA**

DOI: [10.5281/zenodo.25608357](https://doi.org/10.5281/zenodo.25608357)

> **版本撤回声明（2026-12-28）**：V2.0.1 已被 **V3.0** 取代，本版核心理论主张已撤回：GS 定理推出外置判定必要性、原创「命题 3.1」、以及「四态优于二值」的结论；第 4 章不再被视为对第 3 章设计条件的验证。以下 V2.0.1 正文/PDF 与 DOI 仅作历史留档，**请勿作为当前版本引用**；V3.0 中文稿见工作区 `白皮书_ZH_委托式智能体网络_V3.0_2026-12-28.md`（英文对应修订待另行安排）。

白皮书 V2.0.1 中文定稿与英文全译本，及其实证工件（协议、实验报告、数据样例、工具脚本）的公开发布包。

- 中文：[在线正文](whitepaper/whitepaper_zh_V2.0.1_2026-12-24.md) · [PDF](whitepaper/whitepaper_zh_V2.0.1_2026-12-24.pdf)
- English: [Full text](whitepaper/whitepaper_en_V2.0.1_2026-12-24.md) · [PDF](whitepaper/whitepaper_en_V2.0.1_2026-12-24.pdf)
- 两版如有歧义，以中文为准（In case of discrepancy, the Chinese text governs）。

## 证据口径与反馈（先读这一段）

- **证据边界**：全部实证为 n ≤ 18 的探索性委托回路，**未经同行评审**；「达成（attained）」是机制走通的证据，不是统计有效性的证据。判定语义随类别变化，三类不可混引（见附录 C）。
- **明确不主张**：架构已被验证；责任归属已解决；为设计的经济价值提供经验支持。
- **挑错入口**：勘误、复现问题与批评请开 [Issue](https://github.com/guanshi-advisory/delegated-agent-networks/issues)（附文件路径与段落号）。重大问题将记入 `CHANGELOG.md` 并在下一版本修正；本版不原地改动。


## 这份白皮书说什么

它把多智能体网络的分析单位从"自治的智能体"换成一个**委托**：可识别的委托人设定目的与边界，受托人承载其意志，外置的判定函数 Adv 依据分级证据，对"目的是否达成"作出**四态裁决**（达成 / 部分达成 / 未达成 / 不可定）。

三条可引用结论（每条带限定，详见摘要）：

1. **规则层能追上结构性缺口，追不上值域级缺口**——判定语义只能表述为"在已探点上正确 + 阈值邻域已探"。
2. **对抗迭代优于一次性终审**——迭代的终点不是零洞，而是洞的性质从"可修"变为"需裁决"。
3. **判定链的可靠性上限是审计的召回率**，而召回率恰是审计无法自测、也无法自我改进的量（约 80%，分母不可知；是估计而非测量）。

**【已撤回】**核心理论是**命题 3.1**（判定不可定性条件下的弱激励相容）：条件 (i)–(iv)、适用范围 S1（观测面独立）与 S2（规范完全性外置），以及二值 vs 四态的 toy game 命题 3.1-T。实证线是 18 个委托回路（n ≤ 18，探索性）。 上述命题 3.1 与命题 3.1-T 已在 V3.0 撤回；实证线 18 个委托回路（n ≤ 18，探索性）保留，但其贡献重定为失败模式清单，不构成对第 3 章设计条件的验证。

**本文明确不主张**：架构已被验证；责任归属已解决；为设计的经济价值提供经验支持。

## 包内结构

```
README.md                     本文件
CHANGELOG.md                  修订记录（对外版）
CITATION.cff                  引用元数据（含 DOI）
LICENSE                       文档、报告、协议文本：CC BY 4.0
LICENSE-CODE                  配套代码：MIT
whitepaper/                   白皮书正文（中英 Markdown + PDF）与 APA 文献表
protocol/                     委托式判定协议 V1.0（中英 PDF）
evidence/
  INDEX.md                    证据包索引（报告编号 → 内容 → 对应白皮书章节）
  reports/                    26 份实验报告（report_26.md … report_65.md）
  G1_evidence_cost_matrix.md  证据成本矩阵
  G2_adjudicator_spec.md      判定器规格
  records/                    22 个代表性冻结 / 判定 / 样例 JSON（含说明）
  tools/                      核心脚本与 mvn 包（MIT）
```

## 5 分钟验证

| 想验证什么 | 去哪里看 |
|---|---|
| ~~命题 3.1 的前提与适用范围 S1/S2~~（已撤回，仅留档） | 正文 §3.4 |
| ~~二值 vs 四态 toy game 的证明~~（已撤回，仅留档） | 正文 §3.4（命题 3.1-T） |
| 18 个回路、各类别的判定语义 | 正文 §4.1–4.9 与附录 C；`evidence/reports/report_29.md`–`report_35.md` |
| 独立审计的统计与审计否决 | 正文 §4.7.1、§4.8；`report_53.md`–`report_65.md` |
| 冻结记录与判定输出的真实样例 | `evidence/records/freeze_record_sqlparse.json`、`eval_report_sqlparse.json` |
| 判定链的机械实现 | `evidence/tools/circuit_kit.py`（build / verify / freeze / eval） |

## 证据包的边界

- 公开集为 26 份报告（编号 26、29–35、41–44、49、53–65），以及 G1/G2、22 个 JSON 样例（覆盖回路 #8、#13、#14、#16、#18 与协议样例）与核心脚本。**其余编号（27–28、36–40、45–48、50–52）是未公开的内部工作文档**（商业、法务、运营类），不在本包内。
- 全部实证为 n ≤ 18 的探索性实验，**未经同行评审**；"达成（attained）"是机制走通的证据，不是统计有效性的证据。判定语义随类别变化，三类不可混引（见附录 C 引用注意）。
- 过程妥协已披露的不抹平；样本量限定见附录 C。

## 许可与引用

- 文档、报告与协议文本：**CC BY 4.0**（`LICENSE`）。
- 配套代码：**MIT**（`LICENSE-CODE`）。
- 名称与标识（Guanshi Advisory / GSA）不在许可授权范围内，不得用于暗示背书或认证。
- 引用格式见 `CITATION.cff`；转载或翻译请保留署名、版本号与出处。

## 反馈

勘误、复现问题与批评请开 Issue（附文件路径与段落号）。重大问题将记入 `CHANGELOG.md` 并在下一版本修正；本版不原地改动。

---

## English summary

This repository publishes *Delegated Agent Networks* V2.0.1 (Chinese final edition and English full translation) together with its evidence bundle: the adjudication protocol V1.0, 26 experimental reports, representative JSON records and the core scripts.

The unit of analysis is the **delegation**: an identifiable principal sets a purpose and its boundaries; a delegate carries it; an external adjudication function renders a four-valued verdict — attained / partially attained / not attained / indeterminate — over tiered evidence. Self-assessment is inadmissible; the indeterminate verdict is a legitimate result.

Three citable conclusions (each with its qualifier): rules catch up with structural gaps but not value-domain gaps; adversarial iteration outperforms one-shot final review; the reliability ceiling of the adjudication chain is the recall of the audit, which the audit can neither measure nor improve by itself.

The evidence line consists of 18 exploratory delegated circuits (n ≤ 18), not peer-reviewed. Documents and reports are CC BY 4.0; code is MIT. In case of discrepancy between the two languages, the Chinese text governs.
