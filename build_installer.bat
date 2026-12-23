@echo off
rem 生成桌面安装包（需要先运行 build_exe.bat 产出 build\dist\字幕同传）
cd /d "%~dp0"
set "ISCC=build_tools\InnoSetup605\app\ISCC.exe"
if not exist "%ISCC%" (
  echo [ERROR] 缺少 Inno Setup 编译器：%ISCC%
  echo 请重新获取 Inno Setup 6.0.5 并解包到 build_tools\InnoSetup605\app\
  pause
  exit /b 1
)
if not exist "build\dist\字幕同传\字幕同传.exe" (
  echo [ERROR] 未找到 build\dist\字幕同传\字幕同传.exe，请先运行 build_exe.bat
  pause
  exit /b 1
)
"%ISCC%" "installer\installer.iss"
if errorlevel 1 (
  echo [ERROR] 安装包编译失败，详见上方日志。
  pause
  exit /b 1
)
echo.
echo 安装包已生成：build_tools\dist_installer\字幕同传-1.0.0-安装包.exe
copy /Y "build_tools\dist_installer\字幕同传-1.0.0-安装包.exe" "%USERPROFILE%\Desktop\" >nul
echo 已复制到桌面。
pause
