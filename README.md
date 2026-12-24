# Embedded Skills

[![CI](https://github.com/MCAI-Labs/embedded-skills/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/MCAI-Labs/embedded-skills/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)

面向嵌入式开发的中文 Agent Skills，覆盖原理图、外设驱动、模块裁剪、SDK 迁移与固件验收。可直接阅读下方的[技能索引](#技能索引)，也可以按项目把技能导入 Codex。

**什么时候用？** 比如你要关闭手表的心率功能，同时保留血氧。先检查两者共用的光学采集驱动，再追踪编译开关、静态库和注册段，最后对比两版 MAP 与固件包。如果只有源码，就列出仍需构建确认的部分。

## 快速开始

导入工具需要 Python 3.9 或更高版本，只用标准库。试用时无需厂商 SDK、编译器或开发板。

```sh
git clone https://github.com/MCAI-Labs/embedded-skills.git
cd embedded-skills
python3 tools/skills.py check
python3 tools/skills.py list
```

Windows 可将 `python3` 换成 `py -3 -X utf8`。检查通过后，按目标项目选择一个组合。

| 组合 | 技能数 | 适用项目 |
| --- | ---: | --- |
| `common` | 10 | 原理图、需求、硬件核对、模块设计和验收 |
| `c` | 12 | 通用能力与 C 运行时、构建分析 |
| `rust` | 11 | 通用能力与 Rust no_std、Cargo、FFI |
| `jieli-br33` | 14 | C 组合加杰理 JL681N / BR33 Watch 工程分析和离线构建审查，适用于 JL6813 项目 |

### 在空目录试用

下面以 `jieli-br33` 为例，在仓库旁边新建一个空目录。已有工程可以跳过 `mkdir`，把后续命令中的路径换成目标项目根目录。

```sh
mkdir ../watch-demo
python3 tools/skills.py list jieli-br33
python3 tools/skills.py install jieli-br33 --project ../watch-demo
```

**默认只预览。** 当前 `jieli-br33` 组合在空目录会新增 18 个文件，包含 14 个技能入口、3 个配套文件和 1 个锁文件。确认清单后加上 `--apply` 写入。用 `verify` 只读核验，再预览一次应显示新增 0 个文件。

```sh
python3 tools/skills.py install jieli-br33 --project ../watch-demo --apply
python3 tools/skills.py verify jieli-br33 --project ../watch-demo
python3 tools/skills.py install jieli-br33 --project ../watch-demo
```

导入工具会把所选技能的入口和全部配套文件复制到项目 `.agents/skills/<技能名>/`，保留子目录和文件字节。它不会改写项目的 `AGENTS.md`、全局安装技能或连接硬件。

## 完整导入，按需读取

以 `embedded-verification` 为例。一般验收只读 `SKILL.md`。需要核算内存时，按入口里的相对链接选择资料。安装完成后可以离开源仓库使用这些文件。

| 路径 | 何时使用 |
| --- | --- |
| `references/region-budget.md` | 需要判断内存重叠、别名或连续空间时，先读核算口径。 |
| `assets/examples/region-budget.json` | 需要准备输入时，复制合成样例到工作目录再修改。 |
| `scripts/region_budget.py` | 有完整的区域和占用区间表时，审阅脚本后显式调用。 |

在本仓库根目录运行以下命令可逐项查看。文件名相对技能根目录，使用正斜杠。省略路径时 `show` 显示入口。

```sh
python3 tools/skills.py resources embedded-verification
python3 tools/skills.py show embedded-verification
python3 tools/skills.py show embedded-verification references/region-budget.md
python3 tools/skills.py show embedded-verification scripts/region_budget.py
```

`list` 和 `resources` 只索引路径，`show` 只读取指定的 UTF-8 文本。二进制模板也会随技能分发，请用匹配的工具打开。检查、安装和核验会读取相关文件，但都不执行配套脚本。

如需试跑已安装的只读计算示例，在本仓库根目录执行以下命令。

```sh
python3 -B ../watch-demo/.agents/skills/embedded-verification/scripts/region_budget.py ../watch-demo/.agents/skills/embedded-verification/assets/examples/region-budget.json
```

合成样例中，未占用空间合计 3072 B，最大连续空隙只有 2048 B，因此放不下单个 2176 B 的连续缓冲区。脚本只计算输入表中的区间，不能据此判断任何实际芯片的 SRAM 容量或可用性。

## 在 Codex 中使用

在有实际源码并已导入相应组合的项目中打开 Codex。可以描述任务，也可以用 `$技能名` 指定技能。空目录仅用于验证安装。详见 [Codex 技能说明](https://developers.openai.com/codex/skills/)。

**通用 · 模块裁剪**

> `$embedded-module-manager` 关闭心率并保留血氧时，哪些模块还必须编译？列出共享依赖、应消失的符号和需要对照的产物。先只读分析。

**杰理 · 构建审查**

> `$jieli-build` 追踪 Watch 工程从默认目标到后处理的调用链。找出只生成 ELF 的候选入口，标明哪些步骤可能访问设备。不要执行构建、复位或烧录。

**Rust · 依赖分析**

> `$embedded-rust-runtime` 从发布固件的 Cargo Feature 入手，查哪个依赖引入了分配器。区分主机工具与设备目标，给出可复核的依赖路径。

## 升级与冲突处理

根目录的 `embedded-skills.lock.json` 记录组合名与逐文件 SHA-256。纯单文件组合沿用格式 1。有配套文件时使用格式 2，保留 `sha256` 中各入口的摘要，并在 `resources` 中按 `技能名/相对路径` 记录其余文件。锁文件不含上游版本号，核验时请使用安装时对应的提交。

`verify` 将目标项目与当前源文件和预期锁文件对照。缺失、额外或修改过的文件会使核验失败，工具不写入项目。核验范围仅包含所选技能和锁文件，同级其他技能不受影响。

| 遇到的情况 | 建议做法 |
| --- | --- |
| 已有同名技能或不同的锁文件 | 预检发现内容不同、未登记文件或符号链接时会停止。保留原件，先对比差异。 |
| 缺少部分配套文件 | 用原版本重新预览，确认只有预期缺失文件后加 `--apply` 补齐，再运行 `verify`。 |
| 从旧锁文件升级或切换组合 | 在新的空目录导入，对比技能与锁文件后按项目流程合并。工具不会自动覆盖旧锁或删除原有技能。 |
| 写入中途被打断 | 工具逐个创建文件。重新预览，检查残留的空目录或不完整文件，处理冲突后再导入。 |
| Windows 上摘要不同 | 检查工作区是否改用了 CRLF。跨平台协作时为技能和锁文件保留 LF。 |
| 只需一个技能 | 复制下表中对应的完整技能目录到项目 `.agents/skills/`。手动复制不生成锁文件。 |

## 技能索引

| 任务 | 技能 | 主要交付 |
| --- | --- | --- |
| 追踪原理图 | [embedded-schematic-reader](skills/common/embedded-schematic-reader/SKILL.md) | 管脚到端点的连接和装配条件 |
| 解析规格 | [embedded-spec-reader](skills/common/embedded-spec-reader/SKILL.md) | 需求与验收用例映射 |
| 读取芯片手册 | [embedded-datasheet-extractor](skills/common/embedded-datasheet-extractor/SKILL.md) | 封装、外设及限制条件 |
| 检查电路 | [embedded-circuit-check](skills/common/embedded-circuit-check/SKILL.md) | 分模式引脚所有权与冲突 |
| 设计架构 | [embedded-architecture](skills/common/embedded-architecture/SKILL.md) | 依赖方向与调用链 |
| 功能裁剪 | [embedded-module-manager](skills/common/embedded-module-manager/SKILL.md) | 传递依赖、互斥项、裁剪证据 |
| 定义接口 | [embedded-port-contract](skills/common/embedded-port-contract/SKILL.md) | 完成条件、错误与缓冲区所有权 |
| 更换 SDK | [embedded-sdk-adapter](skills/common/embedded-sdk-adapter/SKILL.md) | 版本差异、适配点与切回条件 |
| 开发外设 | [embedded-peripheral-drivers](skills/common/embedded-peripheral-drivers/SKILL.md) | I²C、SPI、FIFO 事务和故障用例 |
| 验收与预算 | [embedded-verification](skills/common/embedded-verification/SKILL.md) | 证据表、Flash 和 RAM 预算 |
| C 运行时 | [embedded-c-runtime](skills/c/embedded-c-runtime/SKILL.md) | 生命周期、内存安全、回调竞态 |
| C 构建 | [embedded-c-build](skills/c/embedded-c-build/SKILL.md) | 宏、目标、静态库、链接与后处理 |
| Rust 运行时 | [embedded-rust-runtime](skills/rust/embedded-rust-runtime/SKILL.md) | Feature 来源、分配、FFI 和目标链接 |
| 杰理工程 | [jieli-sdk-analysis](skills/platforms/jieli/jieli-sdk-analysis/SKILL.md) | BR33 配置、注册和适配点 |
| 杰理构建 | [jieli-build](skills/platforms/jieli/jieli-build/SKILL.md) | 隐式下载检查、ELF、应用与资源包 |

## 项目边界

仓库不包含厂商 SDK、原始图纸、设备备份或量产包。具体板型、固件版本和操作授权由目标项目管理。厂商的默认构建可能运行下载脚本，离线工作须先核实实际入口。编译或打包成功不能证明实机运行正常。

## 贡献与自动验证

新增技能时参考 [AGENTS.md](AGENTS.md)，更新[组合定义](profiles/catalog.json)和本页索引。在仓库根目录运行与 CI 相同的检查。

```sh
python3 -B tools/skills.py check
python3 -B -m unittest discover -s tests -v
```

[GitHub Actions 工作流](.github/workflows/ci.yml) 在推送到 `main`、提交或更新拉取请求时运行，也可[手动触发](https://github.com/MCAI-Labs/embedded-skills/actions/workflows/ci.yml)。Linux、macOS 和 Windows 校验技能组合、资源链接、Python 脚本语法、按需读取、分发内容、冲突保护、README 与许可证。CI 还会从 Git 归档安装技能，在独立目录显式试跑上述预算示例。CI 不运行厂商构建或实机测试。

## 许可证

本仓库的技能、文档和工具采用 [Apache License 2.0](LICENSE)。导入工具复制技能、配套资源和锁文件。如需再分发技能，请随附许可证副本，并遵守[原文第 4 条](LICENSE#L90)的要求。第三方 SDK 和产品资料遵循各自的许可。
