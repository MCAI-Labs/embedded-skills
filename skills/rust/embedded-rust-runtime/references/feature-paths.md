# 区分固件依赖、构建工具与过程宏的 Feature 路径

先确认最终应用包、目标三元组、锁文件、默认 Feature 和实际功能选择。优先选已有的 [Cargo metadata 格式 1](https://doc.rust-lang.org/cargo/commands/cargo-metadata.html) 输出，需含 packages、resolve.nodes、deps 和 dep_kinds。若项目已具备本地依赖且允许执行 Cargo，可用 `cargo metadata --format-version 1 --frozen --filter-platform <目标三元组>` 并补齐实际 Feature 选项。不要使用 `--no-deps`。

从 `resolve.root` 出发。虚拟工作区需用 `--root` 指定 metadata 中的完整包 ID。按 ID 原样匹配，不能把同名不同版本合并。默认筛查 std 和 alloc，可重复传 `--feature` 改为其他精确名称。脚本按路径首次离开普通依赖的边分类。

- `normal` 表示仍在普通依赖上。进入 build、dev 或普通边指向的过程宏后，后续依赖沿用该分类。同一包可能在多个分类中出现。
- 每类每包只留一条最短路径。保留沿途的 `target` 条件，脚本不解释 cfg，未按目标过滤的报告可能包含其他平台的边。
- 样例中的 codec 同时从 screen 和 tool 可达。输出的 features 是包节点信息，不能归因于其中某条边。特别注意 [Cargo resolver 的 Feature 合并规则](https://doc.rust-lang.org/cargo/reference/resolver.html) 和多个构建单元。

沿候选路径对照目标 rustc 参数、条件编译、分配器符号和最终链接图。Feature 名为 std 不足以证明链接了标准库，缺少 alloc 同名 Feature 也不能证明无堆。样例只保留分析所需字段，实际报告可能带本机绝对路径，分享前先脱敏。

## 离线复核

复制[合成样例](../assets/examples/feature-paths.json)到工作目录，按上述规则整理输入。审阅[检查脚本](../scripts/feature_paths.py)后，可在本技能目录用 Python 3.9 及以上版本运行。仅需标准库。

```sh
python3 -B scripts/feature_paths.py assets/examples/feature-paths.json
```

输出为 JSON。退出码 0 表示已生成报告，判定须看报告字段。输入不符合约定时退出码为 2。
