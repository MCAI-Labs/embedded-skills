# 比较两次链接后的符号变化

选两份来自相同目标、相同优化与链接条件的最终 ELF 符号文本。推荐使用已经导出的 [GNU nm](https://sourceware.org/binutils/docs/binutils/nm.html) BSD 样式，选项为 `-S --defined-only --format=bsd --radix=x`。关闭反修饰，避免空格造成歧义。脚本不运行工具链。

将[改动前样例](../assets/examples/before.txt)与改动后表比较。每行应为十六进制地址、十六进制大小、一个类型字符、原始符号名。没有大小的三列行会保留在 `unmeasured` 并单独计数，不能拿零代替真实大小。其他格式报错，先核对输出选项。

- 按原始名字关联，分成新增、移除、变化和相同。地址平移不计作大小变化，类型大小写变化也会被记录。局部同名符号放进 `ambiguous`，回到 MAP 找对象路径。
- 样例里 heart_step 消失，optical_read 增长 8 B，scratch 有两个同名项。若 heart_step 被内联，符号消失也可能仍有代码。
- 不要累加符号大小当成 Flash 占用。别名、内联、折叠、对齐空洞和加载副本会让总数偏离物理布局。对照 MAP、段表、入包资源以及运行时入口再下结论。

## 离线复核

复制[合成样例](../assets/examples/symbol-diff.txt)到工作目录，按上述规则整理输入。审阅[检查脚本](../scripts/symbol_diff.py)后，可在本技能目录用 Python 3.9 及以上版本运行。仅需标准库。

```sh
python3 -B scripts/symbol_diff.py assets/examples/symbol-diff.txt --before assets/examples/before.txt
```

输出为 JSON。退出码 0 表示已生成报告，判定须看报告字段。输入不符合约定时退出码为 2。
