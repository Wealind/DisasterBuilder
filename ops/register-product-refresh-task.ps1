param([string]$ValidationPackage, [switch]$UpdateScheduleOnly)

$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$runner = Join-Path $PSScriptRoot 'run-product-refresh.ps1'
$arguments = '-NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "{0}"' -f $runner
$name = 'Disaster Builder Product Refresh'

function Set-MonthlySchedule {
    $scheduler = New-Object -ComObject 'Schedule.Service'
    $scheduler.Connect()
    $folder = $scheduler.GetFolder('\')
    $task = $folder.GetTask($name)
    $definition = $task.Definition

    $nowJst = [datetime]::UtcNow.AddHours(9)
    $first = [datetime]::new($nowJst.Year, $nowJst.Month, 1, 10, 0, 0)
    $offset = (8 - [int]$first.DayOfWeek) % 7
    $start = $first.AddDays(7 + $offset)
    if ($start -le $nowJst) {
        $first = $first.AddMonths(1)
        $offset = (8 - [int]$first.DayOfWeek) % 7
        $start = $first.AddDays(7 + $offset)
    }

    $definition.Triggers.Clear()
    $trigger = $definition.Triggers.Create(5) # TASK_TRIGGER_MONTHLYDOW
    $trigger.StartBoundary = $start.ToString("yyyy-MM-dd'T'HH:mm:ss'+09:00'")
    $trigger.DaysOfWeek = 2   # Monday
    $trigger.WeeksOfMonth = 2 # Second
    $trigger.MonthsOfYear = 4095 # All twelve months
    $trigger.Enabled = $true

    $principal = $definition.Principal
    if ($principal.LogonType -ne 3) { throw 'Expected the existing interactive logon type.' }
    $folder.RegisterTaskDefinition($name, $definition, 4, $principal.UserId, $null, $principal.LogonType, $null) | Out-Null
}

if ($UpdateScheduleOnly) {
    if ($ValidationPackage) { throw 'A verification task has no schedule.' }
    Set-MonthlySchedule
    Get-ScheduledTaskInfo -TaskName $name
    return
}

if ($ValidationPackage) {
    $name += ' Verification'
    $arguments += ' -Package "{0}"' -f (Resolve-Path -LiteralPath $ValidationPackage).Path
}
$account = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$action = New-ScheduledTaskAction -Execute "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -Argument $arguments -WorkingDirectory $repo
$principal = New-ScheduledTaskPrincipal -UserId $account -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 12)
$registration = @{
    TaskName = $name
    Description = 'Refresh Disaster Builder product information from the development PC.'
    Action = $action
    Principal = $principal
    Settings = $settings
}
Register-ScheduledTask @registration -Force | Out-Null
if (!$ValidationPackage) { Set-MonthlySchedule }
Get-ScheduledTask -TaskName $name
