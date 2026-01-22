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

echo [*] 启动雷神智能监控服务（后台静默模式）...

:: 使用 pythonw 后台运行（无窗口）
start "" pythonw leishen.py

:: 立即退出，不等待
exit /b 0