@echo off
echo ========================================
echo   Super Agent - Web 服务启动脚本
echo ========================================
echo.

REM 检查 Python
python --version >nul 2>&1
if not errorlevel 1 goto :python_ok
echo [错误] 未找到 Python，请先安装 Python 3.10+
pause
exit /b 1
:python_ok

REM 检查 .env 文件
if exist .env goto :env_ok
echo [提示] 未找到 .env 文件
echo 请确保已配置 SILICONFLOW_API_KEY 等环境变量
echo.
:env_ok

REM 检查依赖
echo [1/3] 检查依赖...
pip show fastapi >nul 2>&1
if not errorlevel 1 goto :deps_ok
echo [安装] 正在安装 FastAPI...
pip install -r requirements.txt
:deps_ok

REM 初始化测试数据库
echo [2/3] 初始化测试数据库...
if exist data\test.db goto :db_ok
python data\init_db.py
:db_ok

REM 启动服务
echo [3/3] 启动 Web 服务...
echo.
echo 访问地址: http://localhost:8000
echo API 文档: http://localhost:8000/docs
echo.
echo 按 Ctrl+C 停止服务
echo.

python -m uvicorn src.web.main:app --host 0.0.0.0 --port 8000 --reload
