param([string]$Root='C:\alicat-test')
$ErrorActionPreference='Continue'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$exe = Join-Path $Root 'AlicatFlowConsole\AlicatFlowConsole.exe'
$dataDir = Join-Path $Root 'AlicatFlowConsole\AlicatFlowConsole-data'
$cfg = Join-Path $dataDir 'config.json'
$log = Join-Path $Root 'grid3.log'
function L($m) { Add-Content -Path $log -Value $m -Encoding ASCII }
Set-Content -Path $log -Value 'start' -Encoding ASCII
Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 500
if (-not (Test-Path $cfg)) {
  $p1 = Start-Process -FilePath $exe -ArgumentList @('--demo') -PassThru
  Start-Sleep -Seconds 10
  Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
  Start-Sleep -Seconds 1
  L 'seeded'
}
if (Test-Path $cfg) {
  $txt = [IO.File]::ReadAllText($cfg) -replace [char]0xFEFF,''
  $c = $txt | ConvertFrom-Json
  $c.ui_view_mode = 'grid'
  $c | Add-Member -NotePropertyName ui_view_mode_manual -NotePropertyValue $true -Force
  $json = $c | ConvertTo-Json -Depth 20
  [IO.File]::WriteAllText($cfg, $json, (New-Object System.Text.UTF8Encoding($false)))
  L ('cfg mode=' + ((([IO.File]::ReadAllText($cfg)) | ConvertFrom-Json).ui_view_mode))
} else { L 'no-config' }
$p = Start-Process -FilePath $exe -ArgumentList @('--demo','--excel','C:\alicat-test\data\table.xlsx') -PassThru
Start-Sleep -Seconds 20
try { [Microsoft.VisualBasic.Interaction]::AppActivate($p.Id) | Out-Null } catch {}
Start-Sleep -Milliseconds 800
try { [Microsoft.VisualBasic.Interaction]::SendWait('{ENTER}') } catch {}
Start-Sleep -Seconds 7
$screen = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$bmp = New-Object System.Drawing.Bitmap $screen.Width,$screen.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($screen.Location,[System.Drawing.Point]::Empty,$screen.Size)
$bmp.Save((Join-Path $Root 'grid3.png'),[System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
L 'END'
