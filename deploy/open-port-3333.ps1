# Run in PowerShell as Administrator:
#   powershell -ExecutionPolicy Bypass -File d:\miniERP\deploy\open-port-3333.ps1

$ErrorActionPreference = 'Stop'

$principal = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Please run PowerShell as Administrator to open Windows Firewall port 3333.'
}

if (-not (Get-NetFirewallRule -DisplayName 'MiniERP HTTP 3333 in' -ErrorAction SilentlyContinue)) {
    New-NetFirewallRule -DisplayName 'MiniERP HTTP 3333 in' -Direction Inbound -Action Allow -Protocol TCP -LocalPort 3333 -Profile Any | Out-Null
    Write-Host '[OK] Added Windows Firewall rule: MiniERP HTTP 3333 in (TCP 3333)'
} else {
    Set-NetFirewallRule -DisplayName 'MiniERP HTTP 3333 in' -Enabled True -Action Allow | Out-Null
    Write-Host '[OK] Enabled existing Windows Firewall rule: MiniERP HTTP 3333 in'
}

$hv = Get-NetFirewallHyperVVMSetting -PolicyStore ActiveStore -ErrorAction SilentlyContinue | Select-Object -First 1
if ($hv) {
    Set-NetFirewallHyperVVMSetting -Name $hv.Name -DefaultInboundAction Allow
    Write-Host '[OK] Hyper-V WSL firewall DefaultInboundAction = Allow'
}

Write-Host 'Done! Port 3333 is now open in Windows Firewall.'
