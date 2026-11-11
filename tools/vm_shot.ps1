param([string]$Out = 'C:\alicat-test\shot.png', [int]$Wait = 8, [string]$Mode = 'demo')
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$exe = 'C:\alicat-test\AlicatFlowConsole\AlicatFlowConsole.exe'
Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
$args = @(); if ($Mode -eq 'demo') { $args += '--demo' }
$p = Start-Process -FilePath $exe -ArgumentList $args -PassThru
Start-Sleep -Seconds $Wait
$b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
$bmp.Save($Out, [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
$alive = -not $p.HasExited
Write-Output ('ALIVE=' + $alive + ' SIZE=' + (Get-Item $Out).Length)
$proc = Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue
if ($proc) { Write-Output ('WINDOW=' + $proc.MainWindowTitle) }
Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
