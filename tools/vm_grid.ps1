param([string]$Root='C:\alicat-test')
$ErrorActionPreference='Continue'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -AssemblyName Microsoft.VisualBasic
$exe = Join-Path $Root 'AlicatFlowConsole\AlicatFlowConsole.exe'
Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 500
$p = Start-Process -FilePath $exe -ArgumentList @('--demo','--excel','C:\alicat-test\data\table.xlsx') -PassThru
Start-Sleep -Seconds 20
try { [Microsoft.VisualBasic.Interaction]::AppActivate($p.Id) | Out-Null } catch {}
Start-Sleep -Milliseconds 700
try { [Microsoft.VisualBasic.Interaction]::SendWait('{ENTER}') } catch {}
Start-Sleep -Seconds 6
$screen = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$bmp = New-Object System.Drawing.Bitmap $screen.Width,$screen.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($screen.Location,[System.Drawing.Point]::Empty,$screen.Size)
$bmp.Save((Join-Path $Root 'grid-proof.png'),[System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
Write-Output 'GRID_PROOF_OK'
