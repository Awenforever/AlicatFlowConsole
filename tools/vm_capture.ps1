param([string]$Root='C:\alicat-test',[int]$Fps=30)
$ErrorActionPreference='Continue'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -AssemblyName Microsoft.VisualBasic
$exe = Join-Path $Root 'AlicatFlowConsole\AlicatFlowConsole.exe'
Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 400
$frames = Join-Path $Root 'framesB'
if (Test-Path $frames) { Remove-Item $frames -Recurse -Force -ErrorAction SilentlyContinue }
New-Item -ItemType Directory -Path $frames | Out-Null
$log = Join-Path $Root 'captureB.log'
Set-Content -Path $log -Value 'start' -Encoding ASCII
$args2 = @('--demo','--excel','C:\alicat-test\data\table.xlsx')
$p = Start-Process -FilePath $exe -ArgumentList $args2 -PassThru
Add-Content -Path $log -Value ('launched ' + $p.Id) -Encoding ASCII
Start-Sleep -Seconds 10
try { [Microsoft.VisualBasic.Interaction]::AppActivate($p.Id) | Out-Null } catch { Add-Content -Path $log -Value 'activate-failed' -Encoding ASCII }
Start-Sleep -Milliseconds 500
$screen = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$w=$screen.Width; $h=$screen.Height; $sw=480; $sh=270
$full = New-Object System.Drawing.Bitmap $w,$h
$gfx = [System.Drawing.Graphics]::FromImage($full)
$small = New-Object System.Drawing.Bitmap $sw,$sh
$gs = [System.Drawing.Graphics]::FromImage($small)
$gs.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBilinear
$rect = New-Object System.Drawing.Rectangle 0,0,$sw,$sh
function Shot() {
  $gfx.CopyFromScreen($screen.Location,[System.Drawing.Point]::Empty,$screen.Size)
  $gs.DrawImage($full,$rect)
  $bd = $small.LockBits($rect,[System.Drawing.Imaging.ImageLockMode]::ReadOnly,[System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
  $len = [math]::Abs($bd.Stride)*$sh
  $buf = New-Object byte[] $len
  [System.Runtime.InteropServices.Marshal]::Copy($bd.Scan0,$buf,0,$len)
  $small.UnlockBits($bd)
  $md5=[System.Security.Cryptography.MD5]::Create()
  return [BitConverter]::ToString($md5.ComputeHash($buf))
}
$prevHash=$null; $changed=0
for ($i=0; $i -lt 150; $i++) {
  $hash = Shot
  if ($i -eq 20) { try { [System.Windows.Forms.SendKeys]::SendWait('{ENTER}') } catch {}; Add-Content -Path $log -Value ('ACTION apply i=' + $i) -Encoding ASCII }
  if ($i -eq 90) { try { [System.Windows.Forms.SendKeys]::SendWait('{DOWN}') } catch {}; try { [System.Windows.Forms.SendKeys]::SendWait('{ENTER}') } catch {}; Add-Content -Path $log -Value ('ACTION next+apply i=' + $i) -Encoding ASCII }
  if ($prevHash -and $hash -ne $prevHash) {
    $changed++
    $full.Save((Join-Path $frames ('k{0:d3}.png' -f $i)),[System.Drawing.Imaging.ImageFormat]::Png)
    Add-Content -Path $log -Value ('CHG i=' + $i) -Encoding ASCII
  }
  $prevHash=$hash
  Start-Sleep -Milliseconds 33
}
$gfx.Dispose(); $gs.Dispose(); $full.Dispose(); $small.Dispose()
Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
Add-Content -Path $log -Value ('END changed=' + $changed) -Encoding ASCII
