@echo off
REM 纯文件上传部署（Windows）：把整个工程目录上传后，双击本脚本即可启动平台。
setlocal
echo [geo] 安装依赖...
pip install -e . || pip install .
echo [geo] 初始化数据库 schema...
python scripts/migrate.py
if "%PORT%"=="" set PORT=8080
echo [geo] 启动服务 http://127.0.0.1:%PORT%  (Ctrl+C 停止)
uvicorn src.api.main:app --host 0.0.0.0 --port %PORT%
endlocal
