@echo off
rem 重新打包桌面版 exe（输出到 build\dist\字幕同传\）
cd /d "%~dp0"
if not exist ".venv\Scripts\pyinstaller.exe" (
  echo [ERROR] 缺少 PyInstaller，请先执行：
  echo   .venv\Scripts\python.exe -m pip install pyinstaller
  pause
  exit /b 1
)
if not exist "models\opus-mt-zh-en\model.bin" (
  echo [ERROR] 缺少 models 目录，请先按 README「模型与许可」恢复离线翻译模型。
  pause
  exit /b 1
)
.venv\Scripts\pyinstaller.exe --noconfirm --clean --workpath build\work --distpath build\dist subtitle_translate.spec
if errorlevel 1 (
  echo [ERROR] 打包失败，请查看上方日志。
  pause
  exit /b 1
)
xcopy /E /I /Y "models" "build\dist\字幕同传\models" >nul
copy /Y "assets\使用说明.txt" "build\dist\字幕同传\使用说明.txt" >nul
echo.
echo 打包完成：build\dist\字幕同传\字幕同传.exe
pause
