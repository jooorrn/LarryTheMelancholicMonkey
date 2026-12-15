$d = Split-Path -Parent $MyInvocation.MyCommand.Path
$w = New-Object -ComObject WScript.Shell
$s = $w.CreateShortcut("$d\Agent.lnk")
$s.TargetPath = $env:ComSpec
$s.Arguments = "/c `"$d\start-agent.bat`""
$s.WorkingDirectory = $d
$s.IconLocation = "$d\agent.ico"
$s.WindowStyle = 7
$s.Save()
