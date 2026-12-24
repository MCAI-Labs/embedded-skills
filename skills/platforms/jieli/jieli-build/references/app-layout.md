# 按真实拼接顺序核验 app.bin

只使用已获准保存的构建产物。不要为了取得输入而运行默认构建、下载脚本或打包器。先确认当次目标、系统和生成脚本的版本，记录每个原始段的字节数和 SHA-256。清单应来自拼接前的独立文件，不能从待验应用切片后反算清单来证明它自己。

在 JL681N 1.0.0 的一种 BR33 Watch 分支，Windows 拼接顺序为 startup_entry、pmc_code、text、data、data_code、aec、aac、psr_data_code、d_ram_data、i_ram_data_code、pmc_ram_data_code。以生效脚本的实际文件名、条件和顺序为准。核对 case_suffix 选择的 PMC。若 P11 通过资源列表加入，单独检查其来源与摘要，不能拿 P11 替代应用里的 PMC。

`variant` 记录构建变体，`parts` 按顺序逐项列出唯一标签 `name`、字节数 `size` 和独立摘要 `sha256`。显式保留已证实的空段。存在填充时把填充作为一段，注明依据。如果应用经过压缩、加密或二次封装，先定位同阶段的明文拼接结果，否则停止这一项核验。

[36 字节合成输入](../assets/examples/mock-app.bin)只演示五段，无真实固件。入口占 8 B，模拟 PMC 从偏移 8 开始，正文从偏移 24 开始，最后一段长度为零。将清单与待验文件分别作为两个参数传入。脚本仅将 name 当作标签，不根据清单访问其他文件。

`matches` 需要所有分段长度和摘要一致且无额外字节。所有段均为空的清单无效。若某段变短导致后续全部错位，先定位第一个偏差。输出偏移相对于 app.bin 起点。核验范围不含引导、资源包、Flash 物理偏移或设备启动。

## 离线复核

复制[合成样例](../assets/examples/app-layout.json)到工作目录，按上述规则整理输入。审阅[检查脚本](../scripts/app_layout.py)后，可在本技能目录用 Python 3.9 及以上版本运行。仅需标准库。

```sh
python3 -B scripts/app_layout.py assets/examples/app-layout.json --app assets/examples/mock-app.bin
```

输出为 JSON。退出码 0 表示已生成报告，判定须看报告字段。输入不符合约定时退出码为 2。
