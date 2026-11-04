$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$env:ALICAT_FLOW_CONSOLE_HOME = Join-Path $PSScriptRoot "runtime"
$env:PYTHONIOENCODING = "utf-8"
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    throw "缺少 .venv。请先按 README 创建虚拟环境并安装 requirements.txt。"
}
& ".venv\Scripts\python.exe" -m alicat_console.app --read-only --excel "data\实验工况表.xlsx"
