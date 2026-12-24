# 工具（Tools）

本目录是白皮书第 4 章实证线与协议样例用到的核心脚本，随包以 **MIT** 许可发布（见仓库根 `LICENSE-CODE`）。它们是**实验台**，不是产品代码。

## 文件

| 文件 | 作用 |
|---|---|
| `circuit_kit.py` | 委托回路工具：`build` / `verify` / `freeze` / `eval`（含无变异模式与 reference_patch 模式） |
| `mvn/` | 判定器实现包：`probe.py`（三形态探针：pytest / 模块式 / 消费者式）、`truth.py`、`crypto.py`（Ed25519 签名）、`local_truth.py`、`pipeline.py` 等 |
| `criterion_lint.py` + `_lint_teeth.py` | 判据质量检查（恒真断言 / 裸 helper / 自比较 / 空测试）与它的牙齿验证样本 |
| `spec_schema.py` | 规范 schema 契约：同义字段组 + 结构约束 + 交叉引用完整性（check / autofix / strict） |
| `group_kit.py` | 群组委托：复合判定 + 部件重放 + 接口缺口检查 |
| `content_guard.py` | 内容守门：薄中心与"不判人"红线的机械执行 |
| `q01_lint.py` / `q01_sample.py` / `q01_sign.py` | L1/L2 协议：委托书（SOW）检查、commit-reveal 抽样、双签 |
| `q03_lint.py` + `q03_claim_template.json` | L3 协议：主张（claim）检查与判定结果（verify）检查 |
| `adjudication_service.py` / `service_v1.py` | 判定服务原型与 P0/P1 生产化实现（鉴权租户 / SQLite 链 / 队列 / 告警 / 重判 / 限流 / 快照 / 密钥轮换） |
| `normalize_spec.py` | 规范字段归一化辅助 |
| `pricing_model.py` | T1 客单经济性验算（假设参数，非实测） |

## 环境

- Python 3.10+；签名相关脚本需 `cryptography`（未安装时签名退回 HMAC 测试替身，仅供实验）。
- 无需联网；脚本只读本地文件。

## 可立刻运行的检查

```bash
# 判据质量检查器的牙齿验证（应输出 selftest: PASS）
python criterion_lint.py selftest

# 规范 schema 契约自测（应输出 selftest: PASS（6 例））
python spec_schema.py --selftest

# 内容守门自测（应输出 selftest: 6/6 通过）
python content_guard.py selftest

# 用随包样例跑 L1 判定与 L3 判定（读 ../records/ 的样例 JSON）
python q01_lint.py l1 ../records/q01_l1_good.json
python q03_lint.py verify ../records/q03_l3_verify_indeterminate.json   # verdict: indeterminate
```

## 未随包发布的部分

- 各回路的实例目录（`_circuits/…`：被测仓库快照、缺陷补丁、规范与封存测试、探针与对抗记录）**体积较大且含第三方仓库代码**，未纳入本包；`circuit_kit.py` 的 `build / verify / freeze / eval` 需要按 cfg 指向一个回路实例目录才能跑，故本包只提供实现本体与检查器（后者可用上面的自测与样例验证）。
- 实验期间使用的临时目录、虚拟环境与缓存未纳入。
