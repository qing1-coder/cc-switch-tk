# CC Switch Windows 卸载脚本（保留配置档案）
$ErrorActionPreference = "Stop"

$Install = Join-Path $env:LOCALAPPDATA "cc-switch"

$desktop = [Environment]::GetFolderPath("Desktop")
$programs = [Environment]::GetFolderPath("Programs")
foreach ($dir in @($desktop, $programs)) {
    if ($dir) {
        $link = Join-Path $dir "CC Switch.lnk"
        if (Test-Path $link) { Remove-Item -Force $link }
    }
}

if (Test-Path $Install) { Remove-Item -Recurse -Force $Install }

$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
if ($userPath) {
    $parts = @($userPath -split ";" | Where-Object { $_ -ne "" -and $_ -ne $Install })
    [Environment]::SetEnvironmentVariable("Path", ($parts -join ";"), "User")
}

Write-Host "已卸载 CC Switch。"
Write-Host "配置档案仍保留在: $(Join-Path $env:APPDATA 'cc-switch\profiles.json')"