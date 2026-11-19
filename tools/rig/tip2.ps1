$ErrorActionPreference = 'Continue'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class Cur4 {
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
}
"@
[void][Cur4]::SetProcessDPIAware()
function Capture($name) {
  $b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
  $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
  $bmp.Save(("C:\Users\lc\tip-$name.png"), [System.Drawing.Imaging.ImageFormat]::Png)
  $g.Dispose(); $bmp.Dispose()
}
# walk in small steps to the CH4 reading number, then hold
$startX = 600; $startY = 660
$endX = 1136; $endY = 442
[void][Cur4]::SetCursorPos($startX, $startY)
Start-Sleep -Milliseconds 300
for ($i = 1; $i -le 24; $i++) {
  $x = [int]($startX + (($endX - $startX) * $i / 24.0))
  $y = [int]($startY + (($endY - $startY) * $i / 24.0))
  [void][Cur4]::SetCursorPos($x, $y)
  Start-Sleep -Milliseconds 45
}
Start-Sleep -Milliseconds 2200
Capture 'gauge'
# nudge the pointer a pixel to force another move event
[void][Cur4]::SetCursorPos($endX + 1, $endY + 1)
Start-Sleep -Milliseconds 1800
Capture 'gauge2'