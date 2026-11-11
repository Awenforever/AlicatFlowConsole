param([string]$Root='C:\alicat-test')
$ErrorActionPreference='Continue'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -AssemblyName Microsoft.VisualBasic
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public class M {
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint x, uint y, uint d, IntPtr e);
}
'@
$log = Join-Path $Root 'scan2.log'
function L($m) { Add-Content -Path $log -Value $m -Encoding ASCII }
Set-Content -Path $log -Value 'start' -Encoding ASCII
$exe = Join-Path $Root 'AlicatFlowConsole\AlicatFlowConsole.exe'
Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 500
$out = Join-Path $Root 'scan2'
if (Test-Path $out) { Remove-Item $out -Recurse -Force -ErrorAction SilentlyContinue }
New-Item -ItemType Directory -Path $out | Out-Null
$p = Start-Process -FilePath $exe -ArgumentList @('--demo','--excel','C:\alicat-test\data\table.xlsx') -PassThru
Start-Sleep -Seconds 18
try { [Microsoft.VisualBasic.Interaction]::AppActivate($p.Id) | Out-Null; L 'activated' } catch { L 'activate-fail' }
Start-Sleep -Milliseconds 800
$screen = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$w=$screen.Width; $h=$screen.Height
$cw=120; $ch=68; $cell=4
$sw=$cw*$cell; $sh=$ch*$cell
$small = New-Object System.Drawing.Bitmap $sw,$sh
$gs = [System.Drawing.Graphics]::FromImage($small)
$gs.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBilinear
$full = New-Object System.Drawing.Bitmap $w,$h
$gf = [System.Drawing.Graphics]::FromImage($full)
$rect = New-Object System.Drawing.Rectangle 0,0,$sw,$sh
$N = 480
$ref = $null
$boxes = 0
for ($i=0; $i -lt $N; $i++) {
  $gf.CopyFromScreen($screen.Location,[System.Drawing.Point]::Empty,$screen.Size)
  $gs.DrawImage($full,$rect)
  $bd = $small.LockBits($rect,[System.Drawing.Imaging.ImageLockMode]::ReadOnly,[System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
  $stride = [math]::Abs($bd.Stride)
  $buf = New-Object byte[] ($stride*$sh)
  [System.Runtime.InteropServices.Marshal]::Copy($bd.Scan0,$buf,0,$buf.Length)
  $small.UnlockBits($bd)
  $cells = New-Object byte[] ($cw*$ch)
  for ($cy=0; $cy -lt $ch; $cy++) { for ($cx=0; $cx -lt $cw; $cx++) { $cells[$cy*$cw+$cx] = $buf[($cy*$cell)*$stride + ($cx*$cell)*4 + 1] } }
  if ($null -eq $ref) { $ref = $cells }
  else {
    $minX=$cw; $minY=$ch; $maxX=-1; $maxY=-1; $cnt=0
    for ($cy=0; $cy -lt $ch; $cy++) {
      for ($cx=0; $cx -lt $cw; $cx++) {
        if ([math]::Abs([int]$cells[$cy*$cw+$cx] - [int]$ref[$cy*$cw+$cx]) -gt 18) {
          $cnt++; if($cx -lt $minX){$minX=$cx}; if($cy -lt $minY){$minY=$cy}; if($cx -gt $maxX){$maxX=$cx}; if($cy -gt $maxY){$maxY=$cy}
        }
      }
    }
    if ($cnt -gt 4 -and $cnt -lt 400) {
      $px0 = $minX*$cell; $py0 = $minY*$cell
      $bw = ($maxX-$minX+1)*$cell; $bh = ($maxY-$minY+1)*$cell
      $area = [double]$bw*$bh / ($w*$h)
      if ($area -lt 0.12 -and $py0 -ge 120) {
        $boxes++
        $full.Save((Join-Path $out ('q{0:d3}.png' -f $i)),[System.Drawing.Imaging.ImageFormat]::Png)
        L ('BOX i={0} cells={1} box=({2},{3}) {4}x{5} area={6:N4}' -f $i,$cnt,$px0,$py0,$bw,$bh,$area)
      }
    }
  }
  if ($i -eq 30) {
    [void][M]::SetCursorPos(1200,300)
    [void][M]::mouse_event(0x0002,0,0,0,[IntPtr]::Zero)
    Start-Sleep -Milliseconds 120
    [void][M]::SetCursorPos(950,240)
    Start-Sleep -Milliseconds 140
    [void][M]::SetCursorPos(800,240)
    Start-Sleep -Milliseconds 160
    [void][M]::mouse_event(0x0004,0,0,0,[IntPtr]::Zero)
    L ('DRAG i=' + $i)
  }
  if ($i -eq 130) { try { [Microsoft.VisualBasic.Interaction]::SendWait('{ENTER}') } catch {}; L ('APPLY i=' + $i) }
  if ($i -eq 250) { try { [Microsoft.VisualBasic.Interaction]::SendWait('{DOWN}') } catch {}; Start-Sleep -Milliseconds 250; try { [Microsoft.VisualBasic.Interaction]::SendWait('{ENTER}') } catch {}; L ('NEXTAPPLY i=' + $i) }
  Start-Sleep -Milliseconds 33
}
$gf.Dispose(); $gs.Dispose(); $full.Dispose(); $small.Dispose()
Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
L ('END boxes=' + $boxes)
