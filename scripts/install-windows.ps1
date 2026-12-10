# CC Switch Windows 安装脚本
# 用法（在仓库根目录）：powershell -ExecutionPolicy Bypass -File scripts\install-windows.ps1
# 或双击 scripts\install-windows.bat

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$Install = Join-Path $env:LOCALAPPDATA "cc-switch"
$App = Join-Path $Install "app"

function Write-Step([string]$Message) {
    Write-Host "==> $Message"
}

function Fail([string]$Message) {
    Write-Host "错误：$Message" -ForegroundColor Red
    exit 1
}

function Resolve-CCPython {
    $candidates = @()
    if ($env:CCS_PYTHON) { $candidates += , @($env:CCS_PYTHON) }
    $candidates += , @("python")
    $candidates += , @("py", "-3")

    foreach ($candidate in $candidates) {
        $command = Get-Command $candidate[0] -ErrorAction SilentlyContinue
        if (-not $command) { continue }
        $extra = @()
        if ($candidate.Count -gt 1) {
            $extra = $candidate[1..($candidate.Count - 1)]
        }
        $commandName = $candidate[0]
        & $commandName @extra -c "import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)" 2>$null
        if ($LASTEXITCODE -ne 0) { continue }
        & $commandName @extra -c "import tkinter" 2>$null
        if ($LASTEXITCODE -ne 0) { continue }
        $exe = (& $commandName @extra -c "import sys; print(sys.executable)").Trim()
        if ($exe) { return $exe }
    }
    return $null
}

function New-CCShortcut([string]$Path, [string]$Target, [string]$Arguments,
                        [string]$WorkDir, [string]$Icon) {
    $shell = New-Object -ComObject WScript.Shell
    $shortcut = $shell.CreateShortcut($Path)
    $shortcut.TargetPath = $Target
    $shortcut.Arguments = $Arguments
    $shortcut.WorkingDirectory = $WorkDir
    $shortcut.IconLocation = "$Icon,0"
    $shortcut.Description = "CC Switch - Claude Code 配置切换"
    $shortcut.Save()
}

Write-Step "检查 Python 与 Tkinter"
$pythonExe = Resolve-CCPython
if (-not $pythonExe) {
    Fail "找不到带 Tkinter 的 Python 3.8+。请从 https://www.python.org/downloads/ 安装 Python（勾选 Add python.exe to PATH），然后重新运行本脚本。"
}
Write-Step "使用 Python: $pythonExe"

Write-Step "复制程序文件到 $Install"
if (Test-Path $App) { Remove-Item -Recurse -Force $App }
New-Item -ItemType Directory -Force -Path $App | Out-Null
Copy-Item -Path (Join-Path $Root "cc_switch") -Destination $App -Recurse
Get-ChildItem $App -Recurse -Directory -Filter "__pycache__" |
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue

$icon = Join-Path $Install "icon.ico"
Copy-Item -Path (Join-Path $Root "cc_switch\assets\icon.ico") -Destination $icon -Force

$launcher = Join-Path $App "cc-switch-gui.pyw"
$launcherCode = @'
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cc_switch.cli import main

sys.exit(main())
'@
Set-Content -Path $launcher -Value $launcherCode -Encoding UTF8

$pythonDir = Split-Path -Parent $pythonExe
$pythonw = Join-Path $pythonDir "pythonw.exe"
if (-not (Test-Path $pythonw)) { $pythonw = $pythonExe }

$cmdFile = Join-Path $Install "cc-switch.cmd"
$cmdCode = @"
@echo off
set "PYTHONPATH=%~dp0app;%PYTHONPATH%"
"$pythonExe" -m cc_switch %*
"@
Set-Content -Path $cmdFile -Value $cmdCode -Encoding Oem

Write-Step "创建快捷方式"
$shortcutArgs = '"' + $launcher + '"'
$desktop = [Environment]::GetFolderPath("Desktop")
if ($desktop) {
    New-CCShortcut (Join-Path $desktop "CC Switch.lnk") $pythonw $shortcutArgs $App $icon
}
$programs = [Environment]::GetFolderPath("Programs")
if ($programs) {
    New-CCShortcut (Join-Path $programs "CC Switch.lnk") $pythonw $shortcutArgs $App $icon
}

Write-Step "把安装目录加入用户 PATH"
$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
if (-not $userPath) { $userPath = "" }
$parts = @($userPath -split ";" | Where-Object { $_ -ne "" })
if ($parts -notcontains $Install) {
    $newPath = (@($parts) + $Install) -join ";"
    [Environment]::SetEnvironmentVariable("Path", $newPath, "User")
}

Write-Host ""
Write-Host "安装完成。"
Write-Host "  图形界面: 桌面或开始菜单中的 “CC Switch”"
Write-Host "  命令行:   cc-switch --list（新开终端后生效）"
Write-Host "  程序目录: $Install"
Write-Host "  配置档案: $(Join-Path $env:APPDATA 'cc-switch\profiles.json')（未改动）"