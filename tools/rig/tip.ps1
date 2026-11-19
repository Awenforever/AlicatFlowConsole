$ErrorActionPreference = 'Continue'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class Cur3 {
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
}
"@
[void][Cur3]::SetProcessDPIAware()
$points = @(@(1130, 440), @(1135, 455), @(1500, 440), @(1160, 770))
$i = 0
foreach ($p in $points) {
  $i++
  [void][Cur3]::SetCursorPos($p[0] - 40, $p[1])
  Start-Sleep -Milliseconds 400
  [void][Cur3]::SetCursorPos($p[0], $p[1])
  Start-Sleep -Milliseconds 2000
  $b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
  $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  try {
    $g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
    $bmp.Save(("C:\Users\lc\tip-$i.png"), [System.Drawing.Imaging.ImageFormat]::Png)
  } finally {
    $g.Dispose(); $bmp.Dispose()
  }
}