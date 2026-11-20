
$log = 'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime\actions.log'
"start $(Get-Date -Format HH:mm:ss)" | Out-File -LiteralPath $log -Encoding utf8
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class W3 {
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint x, uint y, uint d, IntPtr e);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  public struct RECT { public int Left, Top, Right, Bottom; }
  public static void Click() { mouse_event(0x02, 0, 0, 0, IntPtr.Zero); mouse_event(0x04, 0, 0, 0, IntPtr.Zero); }
  public static void DblClick() { Click(); System.Threading.Thread.Sleep(60); Click(); }
}
"@
$proc = Get-Process pythonw -ErrorAction SilentlyContinue |
        Where-Object { $_.MainWindowHandle -ne 0 } |
        Sort-Object StartTime -Descending | Select-Object -First 1
if (-not $proc) { "no window" | Out-File -LiteralPath $log -Append -Encoding utf8; exit }
$h = $proc.MainWindowHandle
[W3]::SetForegroundWindow($h) | Out-Null
Start-Sleep -Milliseconds 800
$r = New-Object W3+RECT
[W3]::GetWindowRect($h, [ref]$r) | Out-Null
"rect=$($r.Left),$($r.Top),$($r.Right),$($r.Bottom)" | Out-File -LiteralPath $log -Append -Encoding utf8
$cx = [int](($r.Left + $r.Right) / 2)
$cy = [int]($r.Top + 22)
"title centre=$cx,$cy" | Out-File -LiteralPath $log -Append -Encoding utf8
for ($i = 1; $i -le 20; $i++) {
  [W3]::SetCursorPos($cx, $cy) | Out-Null
  Start-Sleep -Milliseconds 20
}
Start-Sleep -Milliseconds 300
[W3]::DblClick()
Start-Sleep -Seconds 2
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
$out = 'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime\maximized.png'
$bmp.Save($out, [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
"max saved=$(Test-Path -LiteralPath $out)" | Out-File -LiteralPath $log -Append -Encoding utf8
