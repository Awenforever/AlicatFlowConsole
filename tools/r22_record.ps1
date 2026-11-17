
param([int]$Seconds=32, [int]$Fps=30, [string]$Out='C:\Users\king_\AppData\Local\Temp\r22-rec')
$ErrorActionPreference='Continue'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$dir = $Out
if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
$log = Join-Path $dir 'capture.log'
Set-Content -LiteralPath $log -Value 'start' -Encoding UTF8
$s = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$w = $s.Width; $h = $s.Height
$bmp = New-Object System.Drawing.Bitmap $w, $h
$g = [System.Drawing.Graphics]::FromImage($bmp)
$interval = [int](1000 / $Fps)
$total = $Seconds * $Fps
$prev = $null
$saved = 0
$sw = [Diagnostics.Stopwatch]::StartNew()
for ($i = 0; $i -lt $total; $i++) {
  $g.CopyFromScreen($s.Location, [System.Drawing.Point]::Empty, $s.Size)
  $cur = $bmp.Clone()
  if ($null -eq $prev) { $prev = $cur }
  else {
    $bd1 = $prev.LockBits((New-Object System.Drawing.Rectangle 0,0,$w,$h), [System.Drawing.Imaging.ImageLockMode]::ReadOnly, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $bd2 = $cur.LockBits((New-Object System.Drawing.Rectangle 0,0,$w,$h), [System.Drawing.Imaging.ImageLockMode]::ReadOnly, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $stride = $bd1.Stride
    $buf1 = New-Object byte[] ($stride*$h)
    $buf2 = New-Object byte[] ($stride*$h)
    [System.Runtime.InteropServices.Marshal]::Copy($bd1.Scan0,$buf1,0,$buf1.Length)
    [System.Runtime.InteropServices.Marshal]::Copy($bd2.Scan0,$buf2,0,$buf2.Length)
    $prev.UnlockBits($bd1); $cur.UnlockBits($bd2)
    $count = 0; $minX = $w; $minY = $h; $maxX = -1; $maxY = -1
    for ($y = 0; $y -lt $h; $y += 4) {
      $row = $y * $stride
      for ($x = 0; $x -lt $w; $x += 4) {
        $o = $row + $x*4
        $d = [math]::Abs([int]$buf1[$o] - [int]$buf2[$o]) + [math]::Abs([int]$buf1[$o+1] - [int]$buf2[$o+1]) + [math]::Abs([int]$buf1[$o+2] - [int]$buf2[$o+2])
        if ($d -gt 40) { $count++; if ($x -lt $minX){$minX=$x}; if ($y -lt $minY){$minY=$y}; if ($x -gt $maxX){$maxX=$x}; if ($y -gt $maxY){$maxY=$y} }
      }
    }
    if ($count -gt 40) {
      $cur.Save((Join-Path $dir ('f{0:d4}.png' -f $i)), [System.Drawing.Imaging.ImageFormat]::Png)
      Add-Content -LiteralPath $log -Value ('CHG i={0} px={1} box=({2},{3}) {4}x{5}' -f $i,$count,$minX,$minY,($maxX-$minX),($maxY-$minY)) -Encoding UTF8
      $saved++
      $prev.Dispose(); $prev = $cur
    } else { $cur.Dispose() }
  }
  $elapsed = $sw.Elapsed.TotalMilliseconds
  $due = ($i+1) * $interval
  if ($due -gt $elapsed) { Start-Sleep -Milliseconds ([int]($due - $elapsed)) }
}
$sw.Stop()
if ($prev) { $prev.Dispose() }
$g.Dispose(); $bmp.Dispose()
Add-Content -LiteralPath $log -Value ('END frames={0} saved={1} actualFps={2}' -f $total,$saved,[math]::Round($total/$sw.Elapsed.TotalSeconds,1)) -Encoding UTF8
Write-Output ('SAVED=' + $saved + ' FPS=' + [math]::Round($total/$sw.Elapsed.TotalSeconds,1))
