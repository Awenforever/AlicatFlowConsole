
$log = 'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime\shot-task.log'
try {
  $exe = 'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\dist\AlicatFlowConsole\AlicatFlowConsole.exe'
  $out = 'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime\invictus-shot.png'
  $temp = 'C:\Users\king_\AppData\Local\Temp'
  "start $(Get-Date -Format HH:mm:ss)" | Out-File -LiteralPath $log -Encoding utf8
  New-Item -ItemType Directory -Path $temp -Force | Out-Null
  $env:TEMP = $temp
  $env:TMP = $temp
  Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
  Start-Sleep -Seconds 2
  $proc = Start-Process -FilePath $exe -ArgumentList '--demo' -PassThru
  "spawned $($proc.Id)" | Out-File -LiteralPath $log -Append -Encoding utf8
  Start-Sleep -Seconds 20
  $alive = [bool](Get-Process -Id $proc.Id -ErrorAction SilentlyContinue)
  "alive=$alive" | Out-File -LiteralPath $log -Append -Encoding utf8
  Add-Type -AssemblyName System.Windows.Forms, System.Drawing
  $b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
  "screen=$($b.Width)x$($b.Height)" | Out-File -LiteralPath $log -Append -Encoding utf8
  $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
  $bmp.Save($out, [System.Drawing.Imaging.ImageFormat]::Png)
  $g.Dispose(); $bmp.Dispose()
  "saved=$(Test-Path -LiteralPath $out)" | Out-File -LiteralPath $log -Append -Encoding utf8
} catch {
  "ERROR: $($_.Exception.Message)" | Out-File -LiteralPath $log -Append -Encoding utf8
}
