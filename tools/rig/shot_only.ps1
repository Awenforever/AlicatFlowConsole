
$log = 'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime\shot2.log'
"shot start $(Get-Date -Format HH:mm:ss)" | Out-File -LiteralPath $log -Encoding utf8
Start-Sleep -Seconds 12
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
$out = 'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime\invictus-shot.png'
$bmp.Save($out, [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
"shot saved $(Test-Path -LiteralPath $out) $(Get-Date -Format HH:mm:ss)" | Out-File -LiteralPath $log -Append -Encoding utf8
