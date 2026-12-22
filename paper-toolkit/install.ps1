param(
    [string]$Python = "python",
    [string]$VenvDir = "",
    [ValidateSet("default", "tsinghua", "aliyun")]
    [string]$Mirror = "default",
    [switch]$SkipCheck
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
if ([string]::IsNullOrWhiteSpace($VenvDir)) {
    $VenvDir = Join-Path $ScriptDir ".venv"
}

Write-Host "[paperkit] 使用 Python: $Python" -ForegroundColor Cyan
& $Python --version

if (-not (Test-Path $VenvDir)) {
    Write-Host "[paperkit] 正在创建独立虚拟环境: $VenvDir" -ForegroundColor Cyan
    & $Python -m venv $VenvDir
} else {
    Write-Host "[paperkit] 复用已有虚拟环境: $VenvDir" -ForegroundColor Yellow
}

$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
$PaperkitBin = Join-Path $VenvDir "Scripts\paperkit.exe"

$PipArgs = @("-m", "pip", "install", "-e", $ScriptDir)
if ($Mirror -eq "tsinghua") {
    $PipArgs += @("-i", "https://pypi.tuna.tsinghua.edu.cn/simple")
} elseif ($Mirror -eq "aliyun") {
    $PipArgs += @("-i", "https://mirrors.aliyun.com/pypi/simple/")
}

Write-Host "[paperkit] 正在安装依赖与命令行工具..." -ForegroundColor Cyan
& $VenvPython @PipArgs

if (-not $SkipCheck) {
    Write-Host ""
    Write-Host "[paperkit] 正在执行环境自检..." -ForegroundColor Cyan
    & $PaperkitBin env
}

Write-Host ""
Write-Host "[paperkit] 安装完成！" -ForegroundColor Green
Write-Host "  方式 1（直接运行，无需激活环境）："
Write-Host "    `"$PaperkitBin`" --help"
Write-Host "  方式 2（在当前终端激活环境后直接用 paperkit）："
Write-Host "    `"$VenvDir\Scripts\Activate.ps1`""
Write-Host "    paperkit --help"
