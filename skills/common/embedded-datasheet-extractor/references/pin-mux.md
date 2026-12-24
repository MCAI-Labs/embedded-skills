# 按完整料号与封装筛选复用脚

先把功能矩阵与封装表分开读。用芯片内部的 pad 名关联两表，再取目标封装的物理脚号。核对料号后缀、硅版本、手册修订、勘误及脚注。同一功能的重映射组可能需要成组选择，单脚通过后仍需检查整组约束。

以 `part/package/revision/function` 固定查询范围。将结论逐条录入 `records` 并保留 `source` 的表号和脚注。引出的 pad 写明脚号字符串 `pin`。明确未引出写 null，此时 `state` 必须为 `excluded`。资料缺页时保留 `pads` 中的查询项，别填推测行。

- `supported` 表示指定条件下明确列出，`excluded` 表示明确排除，`conditional` 必须附 `condition`。缺行返回 `unknown`。
- 同一 pad 命中多条互相矛盾的脚号、状态或条件时保留全部出处，标为 `conflict`。先判断勘误适用范围，再决定是否更新原始摘录。
- 合成样例中 PA1 在 Q32 未引出，Q48 的第 31 脚不能移植过来。PA2 需要解除复用限制，PA3 没有证据。

结果只回答候选脚。另查上电默认功能、输入容限、封装保留脚与板级连线。明确标为 NC 或保留的脚不能因软件有枚举就当作可用 GPIO。

## 离线复核

复制[合成样例](../assets/examples/pin-mux.json)到工作目录，按上述规则整理输入。审阅[检查脚本](../scripts/pin_mux.py)后，可在本技能目录用 Python 3.9 及以上版本运行。仅需标准库。

```sh
python3 -B scripts/pin_mux.py assets/examples/pin-mux.json
```

输出为 JSON。退出码 0 表示已生成报告，判定须看报告字段。输入不符合约定时退出码为 2。
