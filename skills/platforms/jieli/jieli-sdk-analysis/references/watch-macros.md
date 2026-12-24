# 从预处理快照核对 Watch 的有效宏

适用于 JL681N 1.0.0 中一类 BR33 Watch 工程。先定位实际目标和翻译单元，保留编译命令、生成头文件版本、强制包含、宏和搜索顺序。只读取同一编译器对这个单元导出的完整宏表。不要把 grep 结果、原始 sdk_config.h、另一个板型或多份表拼在一起。

输入为每行一条 define 的宏快照，形态参考 [GCC 预处理选项](https://gcc.gnu.org/onlinedocs/gcc/Preprocessor-Options.html) 中的 `-E -dM`。须另核实本机工具链支持的输出格式。脚本不调用编译器，不执行宏正文。不完整的表只能证明某项未见于该快照。

默认核对传感器配置 TCFG_HRSENSOR_CONFIG_ENABLE 和业务 TCFG_SPORT_HEALTH_HEART_RATE。可用多个 `--macro 名称` 替换默认集合。

| state | 可得结论 |
| --- | --- |
| zero | 表中有定义，值为 0。仍满足定义性检查 |
| one | 值为 1，仍需检查是否有其他联合条件 |
| absent | 表中未见该名称 |
| unknown | 函数宏、空定义、复杂表达式、循环别名或别名断链 |

仅解析十进制 0、1、对应的十六进制字面量、简单括号与单一标识符别名。重复定义视为输入错误。样例中传感器为零、心率业务为一，不能由此认定有采样或代码矛盾。继续沿条件编译、实际对象、KEEP 注册、任务启动和外接设备应答逐层查证。分享时只保留需要的宏名和判定，不提交完整宏表。

## 离线复核

复制[合成样例](../assets/examples/watch-macros.txt)到工作目录，按上述规则整理输入。审阅[检查脚本](../scripts/watch_macros.py)后，可在本技能目录用 Python 3.9 及以上版本运行。仅需标准库。

```sh
python3 -B scripts/watch_macros.py assets/examples/watch-macros.txt
```

输出为 JSON。退出码 0 表示已生成报告，判定须看报告字段。输入不符合约定时退出码为 2。
