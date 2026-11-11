param([string]$Root='C:\alicat-test', [int]$Fps=30, [int]$Seconds=6)
$ErrorActionPreference='Continue'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -AssemblyName Microsoft.VisualBasic
$exe = Join-Path $Root 'AlicatFlowConsole\AlicatFlowConsole.exe'
Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 400
$frames = Join-Path $Root 'frames2'
if (Test-Path $frames) { Remove-Item $frames -Recurse -Force -ErrorAction SilentlyContinue }
New-Item -ItemType Directory -Path $frames | Out-Null
$log = Join-Path $Root 'capture2.log'
Set-Content -Path $log -Value 'start' -Encoding ASCII
$p = Start-Process -FilePath $exe -ArgumentList '--demo' -PassThru
Start-Sleep -Seconds 7
[Microsoft.VisualBasic.Interaction]::AppActivate($p.Id) | Out-Null
Start-Sleep -Milliseconds 300
$screen = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$w = $screen.Width; $h = $screen.Height
$bmp = New-Object System.Drawing.Bitmap $w, $h
$gfx = [System.Drawing.Graphics]::FromImage($bmp)
$interval = [int](1000 / $Fps)
$total = $Seconds * $Fps
$prev = $null
$changed = 0
$sent = 0
for ($i = 0; $i -lt $total; $i++) {
  $gfx.CopyFromScreen($screen.Location, [System.Drawing.Point]::Empty, $screen.Size)
  $cur = $bmp.Clone()
  if ($i -eq 12 -or $i -eq 70) {
    [System.Windows.Forms.SendKeys]::SendWait('{ENTER}')
    Add-Content -Path $log -Value ('ACTION enter i=' + $i) -Encoding ASCII
    $sent++
  }
  if ($null -ne $prev) {
    $minX=$w; $minY=$h; $maxX=-1; $maxY=-1; $count=0
    for ($y=0; $y -lt $h; $y+=3) { for ($x=0; $x -lt $w; $x+=3) {
      $a=$prev.GetPixel($x,$y); $b=$cur.GetPixel($x,$y)
      if ([math]::Abs($a.R-$b.R)+[math]::Abs($a.G-$b.G)+[math]::Abs($a.B-$b.B) -gt 45) { $count++; if($x -lt $minX){$minX=$x}; if($y -lt $minY){$minY=$y}; if($x -gt $maxX){$maxX=$x}; if($y -gt $maxY){$maxY=$y} }
    } }
    if ($count -gt 60) {
      $changed++
      $cur.Save((Join-Path $frames ('g{0:d3}.png' -f $i)), [System.Drawing.Imaging.ImageFormat]::Png)
      Add-Content -Path $log -Value ('CHG i={0} px={1} box=({2},{3}) {4}x{5}' -f $i,$count,$minX,$minY,($maxX-$minX),($maxY-$minY)) -Encoding ASCII
      $prev.Dispose(); $prev = $cur
    } else { $cur.Dispose() }
  } else { $prev = $cur }
  Start-Sleep -Milliseconds $interval
}
if ($prev) { $prev.Dispose() }
$gfx.Dispose(); $bmp.Dispose()
Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
Add-Content -Path $log -Value ('END frames=' + $total + ' changed=' + $changed + ' sent=' + $sent) -Encoding ASCII
Write-Output 'CAP2_DONE'
