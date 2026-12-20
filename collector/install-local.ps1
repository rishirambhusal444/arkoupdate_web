param([string]$Python=(Join-Path $PSScriptRoot '..\backend\.venv\Scripts\pythonw.exe'))
$ErrorActionPreference='Stop'
$exe=(Resolve-Path -LiteralPath $Python).Path
$action=New-ScheduledTaskAction -Execute $exe -Argument ('-B "' + (Join-Path $PSScriptRoot 'local.py') + '"') -WorkingDirectory $PSScriptRoot
$trigger=New-ScheduledTaskTrigger -Daily -At '6:00AM'
$settings=New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 15)
Register-ScheduledTask -TaskName 'Arko local notice board' -Action $action -Trigger $trigger -Settings $settings -Description 'Update the local seven-day PHP notice board once daily for the signed-in user'
