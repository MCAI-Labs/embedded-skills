# 检查长度换算、偏移和起始对齐

从目标 ABI 取得无符号长度类型的有效值位数 `bits`，从实际对象取得容量 `capacity`。每个请求给出字节偏移 `offset`、元素数 `count`、每项字节数 `width`。开始地址要求 `alignment` 字节对齐，`base_mod` 是基址除以 alignment 的余数。样例的地址约束只作用于非空访问。

1. 在转换前拒绝负数和不能表示的值，确认 width 非零。这里统一用无符号长度上限，不模拟 C 表达式的隐式提升。无符号回绕规则见 [WG14 N1570 第 6.2.5 节](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n1570.pdf)。
2. 先判断 offset ≤ capacity，再以 count ≤ (capacity − offset) / width 的整数商作边界。两步通过才形成乘积和末端偏移。范围按左闭右开记录。
3. 对齐通过只说明首地址。要按实际元素跨度检查每项地址、有效类型和别名约束。零长度可记录在容量末端，本策略禁止据此解引用。

样例中 32 B 缓冲从偏移 8 放 6 个 4 B 元素恰满。32 位计数下 1073741824 × 4 会越过长度上限，即使截断后为零也应拒绝。第 3 项长度合法但起点未对齐。脚本接受非负十进制整数，超出目标类型的请求列为问题，负数和布尔值视为输入错误。结果须对照实际指针来源、对象生命周期和 DMA 所有权。

## 离线复核

复制[合成样例](../assets/examples/buffer-bounds.json)到工作目录，按上述规则整理输入。审阅[检查脚本](../scripts/buffer_bounds.py)后，可在本技能目录用 Python 3.9 及以上版本运行。仅需标准库。

```sh
python3 -B scripts/buffer_bounds.py assets/examples/buffer-bounds.json
```

输出为 JSON。退出码 0 表示已生成报告，判定须看报告字段。输入不符合约定时退出码为 2。
