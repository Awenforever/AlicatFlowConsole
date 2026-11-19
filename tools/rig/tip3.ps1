$ErrorActionPreference = 'Continue'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class P3 {
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
}
"@
[void][P3]::SetProcessDPIAware()
function Cap($n) {
  $b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
  $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
  $bmp.Save(("C:\Users\lc\probe-$n.png"), [System.Drawing.Imaging.ImageFormat]::Png)
  $g.Dispose(); $bmp.Dispose()
}
$pts = @(@('diag', 590, 46), @('help', 1101, 46), @('gear', 1381, 228))
foreach ($p in $pts) {
  [void][P3]::SetCursorPos(($p[1] - 60), $p[2])
  Start-Sleep -Milliseconds 250
  for ($k = 1; $k -le 8; $k++) {
    [void][P3]::SetCursorPos(($p[1] - 60 + $k * 8), $p[2])
    Start-Sleep -Milliseconds 40
  }
  Start-Sleep -Milliseconds 1500
  Cap $p[0]
}