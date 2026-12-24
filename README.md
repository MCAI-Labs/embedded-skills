# Embedded Skills

给嵌入式开发者和编程智能体使用的中文技能库。围绕一个工程问题选择一项或几项技能，按证据逐步核对硬件、模块、构建和验收结果。

例如，**关掉心率功能并保留血氧，固件到底省了多少空间？** 用模块管理查清共享采集依赖，用杰理 SDK 分析追到生效宏和注册段，最后对比两版 MAP 和镜像。只有源码时，把能确认的分支和仍需构建验证的结论分开。

## 按项目选用

| 组合 | 技能数 | 适用项目 |
| --- | ---: | --- |
| `common` | 10 | 原理图、需求、硬件核对、模块设计和验收 |
| `c` | 12 | 通用能力与 C 运行时、构建分析 |
| `rust` | 11 | 通用能力与 Rust no_std、Cargo、FFI |
| `jieli-br33` | 14 | C 组合加杰理 JL681N / BR33 Watch 工程分析和离线构建审查 |

使用 Python 3.9 或更高版本，只依赖标准库。在仓库根目录执行以下命令即可检查和预览。

```sh
python3 tools/skills.py check
python3 tools/skills.py list
python3 tools/skills.py list jieli-br33
```

假设同级已有目标工程 `my-watch`。第一条命令只预览，核对路径和文件清单后再执行第二条。Windows 可将 `python3` 换成 `py -3`。

```sh
python3 tools/skills.py install jieli-br33 --project ../my-watch
python3 tools/skills.py install jieli-br33 --project ../my-watch --apply
```

- 导入到目标工程 `.agents/skills/<技能名>/SKILL.md`，并在项目根目录生成 `embedded-skills.lock.json`，记录组合和逐文件 SHA-256。工具不访问设备，也不运行厂商工具。
- 同一版本重复执行会核对内容，跳过相同文件。已有不同内容、额外资源、路径链接或不匹配的锁文件会阻止导入。预检后通过独占创建逐个写入，系统中断时可能留下部分文件。
- 切换组合或升级时，先向空的临时项目导入新版本，比较差异后再按项目流程合并。保留原有本地修改。Windows 跨平台协作时保持技能文件和锁文件使用 LF 换行。
- 仅需一项时，可以单独复制下表对应的技能目录到项目 `.agents/skills/`。手动复制不生成锁文件。已维护同名技能的项目应先做差异评审，尤其是带文件白名单的工程。

导入后在目标工程中打开 Codex，按任务描述使用，或在输入框显式指定技能。详见 [Codex 技能说明](https://developers.openai.com/codex/skills/)。

> $jieli-build 只读追踪当前 Watch 工程从默认目标到后处理的调用链。找出只生成 ELF 的可行入口，先不执行构建，不复位、不烧录。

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

本仓库维护通用方法和按平台划分的核对流程。具体板型、固件版本、构建入口、保密要求和硬件操作授权由目标项目管理。导入工具不会替换项目的 `AGENTS.md`，也不会安装到用户全局目录。

技能不包含厂商 SDK、原始图纸、设备备份或量产包。示例中的版本与路径只用于定位。默认构建可能运行下载脚本，离线工作须先核实实际入口。编译或打包成功不能证明实物运行正常。

## 维护与验证

组合定义见 [profiles/catalog.json](profiles/catalog.json)，贡献规则见 [AGENTS.md](AGENTS.md)。以下测试通过临时工程检查组合、预览、文件摘要、重复执行与冲突保护，不调用编译器或连接硬件。

```sh
python3 -B -m unittest discover -s tests -v
```
