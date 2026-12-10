# 构建 Windows 独立版本：单文件 exe + Inno Setup 安装包
# 用法: powershell -ExecutionPolicy Bypass -File packaging\windows\build.ps1 -Version 2.0.0
param([string]$Version = "2.0.0")

$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $Root

$Out = Join-Path $Root "dist\release"
Remove-Item (Join-Path $Root "build\pyinstaller-gui") -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item (Join-Path $Root "build\pyinstaller-cli") -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item $Out -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $Out | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $Root "build") | Out-Null

Write-Host "==> 构建 GUI 单文件 exe"
python -m PyInstaller --noconfirm --clean --onefile --windowed `
    --name "CC-Switch" `
    --icon "$Root\cc_switch\assets\icon.ico" `
    --add-data "$Root\cc_switch\assets;cc_switch/assets" `
    --paths "$Root" --hidden-import cc_switch.gui `
    --workpath "build\pyinstaller-gui" --specpath build `
    "$Root\packaging\entry_gui.py"

Write-Host "==> 构建命令行 exe"
python -m PyInstaller --noconfirm --clean --onefile --console `
    --name "cc-switch-cli" `
    --icon "$Root\cc_switch\assets\icon.ico" `
    --add-data "$Root\cc_switch\assets;cc_switch/assets" `
    --paths "$Root" --hidden-import cc_switch.gui `
    --workpath "build\pyinstaller-cli" --specpath build `
    "$Root\packaging\entry_cli.py"

Write-Host "==> 冒烟测试"
$guiTest = Start-Process -FilePath "dist\CC-Switch.exe" -ArgumentList "--selftest" -Wait -PassThru
if ($guiTest.ExitCode -ne 0) { throw "GUI self-test failed with exit code $($guiTest.ExitCode)" }
$cliTest = Start-Process -FilePath "dist\cc-switch-cli.exe" -ArgumentList "--version" -Wait -PassThru
if ($cliTest.ExitCode -ne 0) { throw "CLI self-test failed with exit code $($cliTest.ExitCode)" }

Copy-Item "dist\CC-Switch.exe" `
    (Join-Path $Out "CC-Switch-$Version-portable.exe") -Force

$iscc = $null
$isccCommand = Get-Command iscc.exe -ErrorAction SilentlyContinue
if ($isccCommand) {
    $iscc = $isccCommand.Source
} else {
    $found = Get-ChildItem "C:\Program Files (x86)\Inno Setup*\ISCC.exe" `
        -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($found) { $iscc = $found.FullName }
}
if ($iscc) {
    Write-Host "==> 构建安装包"
    & $iscc "/DAppVersion=$Version" "packaging\windows\installer.iss"
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed with exit code $LASTEXITCODE" }

    Write-Host "==> 安装/卸载冒烟测试"
    $setup = Get-ChildItem (Join-Path $Out "CC-Switch-*-Setup.exe") |
        Select-Object -First 1
    if ($setup) {
        $tempRoot = $env:RUNNER_TEMP
        if (-not $tempRoot) { $tempRoot = $env:TEMP }
        $installDir = Join-Path $tempRoot "cc-switch-install"
        if (Test-Path $installDir) { Remove-Item $installDir -Recurse -Force }
        $install = Start-Process -FilePath $setup.FullName -Wait -PassThru `
            -ArgumentList @("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART",
                            "/DIR=`"$installDir`"")
        if ($install.ExitCode -ne 0) {
            throw "installer failed with exit code $($install.ExitCode)"
        }
        $installedExe = Join-Path $installDir "CC-Switch.exe"
        if (-not (Test-Path $installedExe)) { throw "installed exe not found" }
        $installedTest = Start-Process -FilePath $installedExe `
            -ArgumentList "--selftest" -Wait -PassThru
        if ($installedTest.ExitCode -ne 0) {
            throw "installed app self-test failed"
        }
        $uninstaller = Get-ChildItem $installDir -Filter "unins*.exe" |
            Select-Object -First 1
        if ($uninstaller) {
            Start-Process -FilePath $uninstaller.FullName -Wait `
                -ArgumentList @("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART")
        }
    }
} else {
    Write-Warning "未找到 Inno Setup，跳过 Setup.exe"
}

Write-Host "==> 完成"
Get-ChildItem $Out | Format-Table Name, Length