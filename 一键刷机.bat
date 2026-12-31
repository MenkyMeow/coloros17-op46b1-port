@echo off
title OPPO Reno (OP46B1) ColorOS 17.0.2.300 V6-M7.1 一键刷机工具
cd /d "%~dp0"
set "FB=%~dp0platform-tools\fastboot.exe"

echo ================================================================
echo   OPPO Reno（OP46B1 / PCAM00）ColorOS 17.0.2.300 V6-M7.1
echo   一键 Fastboot 刷机工具（自动调用内置 platform-tools）
echo ================================================================
echo.
echo 提示：刷入过程中若出现 Fetching super FAILED 属非动态分区正常提示，无需理会
echo.

if not exist "%FB%" (
    echo [错误] 未找到内置工具：%FB%
    echo 请确保已完整解压所有 7z 分卷到同一英文短路径文件夹。
    pause
    exit /b 1
)

echo 正在检测 Fastboot 设备连接，请确保手机已进入 Fastboot 模式。
echo 进入方法：关机后按住【音量减 ＋ 电源键】直到出现 Fastboot 界面
echo.
"%FB%" devices > "%TEMP%\op46b1_fb.txt" 2>&1
type "%TEMP%\op46b1_fb.txt"
findstr /i "fastboot" "%TEMP%\op46b1_fb.txt" >nul
if errorlevel 1 (
    echo.
    echo [错误] 未检测到 Fastboot 设备！
    echo 请检查：1. 数据线是否插紧  2. 是否已安装 USB Fastboot 驱动  3. 手机是否在 Fastboot 模式
    del /q "%TEMP%\op46b1_fb.txt" 2>nul
    pause
    exit /b 1
)
del /q "%TEMP%\op46b1_fb.txt" 2>nul

echo.
echo 请选择刷机模式：
echo   [1] 全新安装（从其他系统或官方 F.56 刷入，刷完需手动进 Recovery 格式化 Data）
echo   [2] 保留数据覆盖升级（仅从 V6 旧版升级，刷完 5 分区直接重启）
echo   [0] 退出
echo.
set /p "MODE=请输入选项编号 [1/2/0]: "

if "%MODE%"=="0" exit /b 0
if "%MODE%"=="1" goto CLEAN_FLASH
if "%MODE%"=="2" goto DIRTY_FLASH
echo [错误] 无效选项：%MODE%
pause
exit /b 1

:CLEAN_FLASH
echo.
echo [模式 1] 正在校验 6 个镜像文件是否齐全...
for %%F in (vbmeta_m5.img boot_m5.img recovery.img system.img vendor_v6.img odm_v6.img) do (
    if not exist "%%F" (
        echo [错误] 缺少镜像文件：%%F
        pause
        exit /b 1
    )
)
echo 校验通过，开始刷入（请勿断开数据线）...
echo 提示：刷入过程中若出现 Fetching super FAILED 属非动态分区正常提示，无需理会
"%FB%" --disable-verity --disable-verification flash vbmeta vbmeta_m5.img || goto FAIL
"%FB%" flash boot boot_m5.img || goto FAIL
"%FB%" flash recovery recovery.img || goto FAIL
"%FB%" flash system system.img || goto FAIL
"%FB%" flash vendor vendor_v6.img || goto FAIL
"%FB%" flash odm odm_v6.img || goto FAIL
echo.
echo ================================================================
echo   [成功] 6 个分区已全部刷入！
echo.
echo   重要提醒（请勿直接开机）：
echo   由于 OP46B1 Bootloader 不支持命令直接重启进 Recovery，
echo   请按照以下步骤手动进入 Recovery 并格式化数据分区：
echo.
echo   1. 直接在手机当前 Fastboot 界面，按【音量键】切换到 Recovery Mode，
echo      再按【电源键】确认进入。
echo      （如无法切换，可拔掉数据线长按电源键强制关机，
echo        然后按住【音量减 ＋ 电源键】进入 Recovery）
echo   2. 进入 Recovery 后，依次选择：
echo      清除数据 → 格式化数据分区 / Format data
echo   3. 格式化完成后，选择重启系统（Reboot system now）。
echo   4. 首次开机大约需要 3 至 6 分钟，请耐心等待。
echo ================================================================
pause
exit /b 0

:DIRTY_FLASH
echo.
echo [模式 2] 正在校验 5 个镜像文件是否齐全...
for %%F in (vbmeta_m5.img boot_m5.img system.img vendor_v6.img odm_v6.img) do (
    if not exist "%%F" (
        echo [错误] 缺少镜像文件：%%F
        pause
        exit /b 1
    )
)
echo 校验通过，开始覆盖升级（保留用户数据）...
echo 提示：刷入过程中若出现 Fetching super FAILED 属非动态分区正常提示，无需理会
"%FB%" --disable-verity --disable-verification flash vbmeta vbmeta_m5.img || goto FAIL
"%FB%" flash boot boot_m5.img || goto FAIL
"%FB%" flash system system.img || goto FAIL
"%FB%" flash vendor vendor_v6.img || goto FAIL
"%FB%" flash odm odm_v6.img || goto FAIL
echo.
echo [成功] 覆盖升级完成，正在重启系统...
echo （正式版 M7.1 默认关闭 ADB 并默认 USB MTP 模式，如需 ADB 请进开发者选项手动开启 USB 调试）
"%FB%" reboot
pause
exit /b 0

:FAIL
echo.
echo [失败] 刷入过程中出现错误，请勿拔线，检查上方报错信息后重试！
pause
exit /b 1
