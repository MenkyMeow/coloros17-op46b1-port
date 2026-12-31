# ColorOS 17.0.2.300 for OPPO Reno (OP46B1 / PCAM00) — V6-M7.1 Final

基于 OnePlus 13 ColorOS 17.0.2.300(CN01) 骨架移植到 OPPO Reno 标准版（SDM710 6GB、CAF 4.19.325、非动态分区、F.56 底包）的最终归档代码库。

## 快速入口
- **修 Bug 经验与踩坑全记录（强烈推荐）**：[`TROUBLESHOOTING_AND_EXPERIENCE.md`](./TROUBLESHOOTING_AND_EXPERIENCE.md)
- 移植编年史：[`PORTING_CHRONICLE.md`](./PORTING_CHRONICLE.md)
- 移植指南：[`PORTING_GUIDE.md`](./PORTING_GUIDE.md)
- V6-M7.1 正式版门禁与交付报告：[`V6_M7_1_FINAL_RELEASE_REPORT.md`](./V6_M7_1_FINAL_RELEASE_REPORT.md)
- 发布包刷机脚本与说明：`一键刷机.bat` / `README.txt` / `SHA256SUMS.txt`（刷机 7z 分卷包请见仓库右侧 Releases → Tag `v6-m7.1-final`）

## 目录说明
- `scripts/`：正式版合入、EROFS 重打、6 道硬门禁与发布包生成脚本（本地环境路径已脱敏）
- `userspace/`、`src/`：热修、RRO overlay、Java 组件补丁源码与构建脚本
- `kernel/`：内核补丁 diff 与打包脚本
- `packaging/`、`reference/`：打包清单与原厂参考配置提取件
- `docs/`、`logs/`：各阶段测试报告与 6 门禁原始输出日志

## 红线提醒
- 仅限 OPPO Reno 标准版 OP46B1（PCAM00），不可刷其他机型；
- HWC Composer MD5 必须保持 `f2c9a2bcafb2405dcca3508da7453a44`；保持 `debug.hwui.renderer=skiavk` 与 `vendor.usb.use_gadget_hal=1`；
- 不要重签系统 `SettingsProvider.apk` / `Settings.apk`；不要开启 `ro.config.low_ram=true`。

## 已知未闭环
指纹录入（Goodix TA `1010` 前处理失败）、VoLTE 通话无声（ACDB `0x1327F` 缺失 / CVP `0x13169` NACK）未闭环；本版首次同时默认开启进桌面 Enforcing 与关闭 ADB，刷机前请保留回退镜像。
