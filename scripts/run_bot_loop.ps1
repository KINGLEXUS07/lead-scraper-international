param(
    [int]$SleepMinMinutes = 25,
    [int]$SleepMaxMinutes = 55,
    [int]$MapLimit = 10,
    [switch]$DryRun,
    [switch]$Once
)

$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$Python = Join-Path $Root ".venv\Scripts\python.exe"
$LogDir = Join-Path $Root "logs"
$LogFile = Join-Path $LogDir "bot-loop.log"
$DailyLimitReached = $false

New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
Set-Location $Root
$env:DISABLE_BRIGHTDATA_PROXY = "1"

function Write-Log {
    param([string]$Message)
    $line = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $Message"
    Add-Content -Path $LogFile -Value $line -Encoding UTF8
    Write-Output $line
}

function Run-Step {
    param([object[]]$CommandArgs)
    $flatArgs = @()
    foreach ($item in $CommandArgs) {
        if ($item -is [array]) {
            foreach ($subItem in $item) {
                $flatArgs += [string]$subItem
            }
        } else {
            $flatArgs += [string]$item
        }
    }
    Write-Log "RUN $($flatArgs -join ' ')"
    if ($DryRun) {
        return
    }
    & $Python -m src.main @flatArgs 2>&1 | ForEach-Object {
        $line = "$_"
        Write-Log "OUT $line"
        if ($line -like "*daily_action_limit reached*") {
            $script:DailyLimitReached = $true
        }
    }
}

Write-Log "START bot loop"

do {
    Run-Step @("crawl-maps-batch", "--limit", "$MapLimit", "--no-proxy")
    Run-Step @("export-maps-csv", "--no-proxy")
    Run-Step @("status", "--no-proxy")

    if ($DailyLimitReached) {
        Write-Log "STOP daily_action_limit reached"
        break
    }

    if ($Once) {
        Write-Log "STOP after one cycle"
        break
    }

    $sleepMinutes = Get-Random -Minimum $SleepMinMinutes -Maximum ($SleepMaxMinutes + 1)
    Write-Log "SLEEP ${sleepMinutes}m"
    Start-Sleep -Seconds ($sleepMinutes * 60)
} while ($true)
