param([string]$Root='C:\alicat-test')
$ErrorActionPreference='Continue'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -AssemblyName Microsoft.VisualBasic
$log = Join-Path $Root 'tips.log'
function L($m) { Add-Content -Path $log -Value $m -Encoding ASCII }
Set-Content -Path $log -Value 'start' -Encoding ASCII
$exe = Join-Path $Root 'AlicatFlowConsole\AlicatFlowConsole.exe'
Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 500
$out = Join-Path $Root 'tips'
if (Test-Path $out) { Remove-Item $out -Recurse -Force -ErrorAction SilentlyContinue }
New-Item -ItemType Directory -Path $out | Out-Null
$p = Start-Process -FilePath $exe -ArgumentList @('--demo','--excel','C:\alicat-test\data\table.xlsx') -PassThru
L ('launched ' + $p.Id)
Start-Sleep -Seconds 18
try { [Microsoft.VisualBasic.Interaction]::AppActivate($p.Id) | Out-Null; L 'activated' } catch { L 'activate-fail' }
Start-Sleep -Milliseconds 900
$screen = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
function Shot([string]$name) {
  $bmp = New-Object System.Drawing.Bitmap $screen.Width,$screen.Height
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $g.CopyFromScreen($screen.Location,[System.Drawing.Point]::Empty,$screen.Size)
  $bmp.Save((Join-Path $out $name),[System.Drawing.Imaging.ImageFormat]::Png)
  $g.Dispose(); $bmp.Dispose()
}
function Hover([int]$x,[int]$y) {
  [System.Windows.Forms.Cursor]::Position = (New-Object System.Drawing.Point(($x-6),($y-6)))
  Start-Sleep -Milliseconds 250
  [System.Windows.Forms.Cursor]::Position = (New-Object System.Drawing.Point($x,$y))
  Start-Sleep -Milliseconds 150
  [System.Windows.Forms.Cursor]::Position = (New-Object System.Drawing.Point(($x+2),$y))
}
$spots = @( @('settings',704,103), @('openexcel',300,103), @('scan',594,103) )
foreach ($s in $spots) {
  Hover ([int]$s[1]) ([int]$s[2])
  Start-Sleep -Milliseconds 2200
  Shot ('tip_' + $s[0] + '.png')
  L ('shot ' + $s[0])
  [System.Windows.Forms.Cursor]::Position = (New-Object System.Drawing.Point(200,950))
  Start-Sleep -Milliseconds 900
}
Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
L 'END'

