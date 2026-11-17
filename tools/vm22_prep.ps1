
$ErrorActionPreference = 'Continue'
$base = 'C:\Users\Public\alicat'
$log  = Join-Path $base 'prep.log'
function L($m) { Add-Content -LiteralPath $log -Value ("[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $m) -Encoding UTF8 }
Set-Content -LiteralPath $log -Value 'start' -Encoding UTF8
try {
  Add-Type -AssemblyName System.Windows.Forms, System.Drawing
  $app = Join-Path $base 'app'
  $exe = Join-Path $app 'AlicatFlowConsole\AlicatFlowConsole.exe'
  L ('exe=' + (Test-Path -LiteralPath $exe))
  $homeDir = Join-Path $base 'home'
  if (-not (Test-Path -LiteralPath (Join-Path $homeDir 'config.json'))) { L 'NO_CONFIG'; }
  $env:ALICAT_FLOW_CONSOLE_HOME = $homeDir
  $env:ALICAT_SIM_ANOMALY = '0'
  Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
  Start-Sleep -Milliseconds 500
  $xl = Join-Path $base 'data\table.xlsx'
  L ('excel=' + (Test-Path -LiteralPath $xl))
  $p = Start-Process -FilePath $exe -ArgumentList @('--demo', '--excel', $xl) -PassThru
  L ('pid=' + $p.Id + ' session=' + $p.SessionId)
  Start-Sleep -Seconds 14
  $p.Refresh()
  L ('alive=' + (-not $p.HasExited) + ' title=' + $p.MainWindowTitle)
  $s = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
  L ('screen=' + $s.Width + 'x' + $s.Height)
  $bmp = New-Object System.Drawing.Bitmap $s.Width, $s.Height
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $g.CopyFromScreen($s.Location, [System.Drawing.Point]::Empty, $s.Size)
  $shot = Join-Path $base 'shot-launch.png'
  $bmp.Save($shot, [System.Drawing.Imaging.ImageFormat]::Png)
  $g.Dispose(); $bmp.Dispose()
  L ('shot=' + $shot)
} catch {
  L ('ERROR ' + $_.Exception.Message)
}
L 'done'
