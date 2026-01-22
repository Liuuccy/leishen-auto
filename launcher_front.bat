@echo off
chcp 65001 >nul
cd /d "%～dp0"

:: 检查 Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python not found. Please install Python with PATH.
    timeout /t 10 >nul
    exit /b 1
)

:: 安装依赖（如果缺失）
python -c "import psutil" >nul 2>&1 || (
    echo [*] Installing psutil...
    pip install psutil --quiet --disable-pip-version-check
)

python -c "import requests" >nul 2>&1 || (
    echo [*] Installing requests...
    pip install requests --quiet --disable-pip-version-check
)

echo.
echo [*] 启动雷神智能监控服务（前台模式，窗口将保持打开）
echo [*] 日志将实时显示在此窗口中...
echo [*] 关闭此窗口 = 停止监控服务
echo.

:: 直接运行 leishen.py（前台，带输出，不退出）
python leishen.py

:: 程序结束后暂停（方便看最后几行）
echo.
echo [*] leishen.py 已退出。
pause