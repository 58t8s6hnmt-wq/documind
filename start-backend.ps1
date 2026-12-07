# 一键启动后端（双击或在 PowerShell 中运行）
# 需要先创建虚拟环境并安装依赖，具体见 README
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$py = Join-Path $root ".venv\Scripts\python.exe"
Set-Location (Join-Path $root "backend")
Write-Host "DocuMind 后端启动中，接口文档： http://127.0.0.1:8000/docs"
& $py -m uvicorn app.main:app --reload --port 8000
