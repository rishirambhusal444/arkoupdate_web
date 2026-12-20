param([Parameter(Mandatory=$true)][string]$Python)
$ErrorActionPreference='Stop'
$exe=(Resolve-Path -LiteralPath $Python).Path
if (!$env:ARKO_ENDPOINT.StartsWith('https://') -or $env:ARKO_TOKEN.Length -lt 32) {throw 'Configure ARKO_ENDPOINT and ARKO_TOKEN for your Windows account first.'}
$action=New-ScheduledTaskAction -Execute $exe -Argument ('-B "' + (Join-Path $PSScriptRoot 'collect.py') + '" --send') -WorkingDirectory $PSScriptRoot
$trigger=New-ScheduledTaskTrigger -Daily -At '6:00AM'
$settings=New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName 'Arko daily notices' -Action $action -Trigger $trigger -Settings $settings -Description 'Collect and upload seven days of public notice links'
