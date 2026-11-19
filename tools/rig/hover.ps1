$ErrorActionPreference = 'Continue'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class Cur2 {
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
}
"@
[void][Cur2]::SetProcessDPIAware()
$points = @(@(1130, 400), @(1460, 400), @(700, 430), @(1090, 700))
$i = 0
foreach ($p in $points) {
  $i++
  [void][Cur2]::SetCursorPos($p[0], $p[1])
  Start-Sleep -Milliseconds 1700
  $b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
  $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  try {
    $g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
    $bmp.Save(("C:\Users\lc\hover-$i.png"), [System.Drawing.Imaging.ImageFormat]::Png)
  } catch {
    "capture $i failed: " + $_.Exception.Message | Out-File -FilePath 'C:\Users\lc\hover-err.txt' -Append -Encoding utf8
  } finally {
    $g.Dispose(); $bmp.Dispose()
  }
}