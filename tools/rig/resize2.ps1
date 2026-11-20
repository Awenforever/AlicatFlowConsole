
$log = 'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime\resize2.log'
"start $(Get-Date -Format HH:mm:ss)" | Out-File -LiteralPath $log -Encoding utf8
Add-Type @'
using System;
using System.Runtime.InteropServices;
public class RZ3 {
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern bool GetCursorPos(out POINT p);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint x, uint y, uint d, IntPtr e);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] public static extern bool IsZoomed(IntPtr h);
  [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
  public struct POINT { public int X, Y; }
  public struct RECT { public int Left, Top, Right, Bottom; }
  public static string Cursor() { POINT p; GetCursorPos(out p); return p.X + "," + p.Y; }
  public static void Down() { mouse_event(2, 0, 0, 0, IntPtr.Zero); }
  public static void Up() { mouse_event(4, 0, 0, 0, IntPtr.Zero); }
}
'@
$proc = Get-Process pythonw -ErrorAction SilentlyContinue |
        Where-Object { $_.MainWindowHandle -ne 0 } |
        Sort-Object StartTime -Descending | Select-Object -First 1
if (-not $proc) { "no window" | Out-File -LiteralPath $log -Append -Encoding utf8; exit }
$h = $proc.MainWindowHandle
[RZ3]::SetForegroundWindow($h) | Out-Null
Start-Sleep -Milliseconds 800
"iconic=$([RZ3]::IsIconic($h)) zoomed=$([RZ3]::IsZoomed($h))" | Out-File -LiteralPath $log -Append -Encoding utf8
if ([RZ3]::IsIconic($h)) { [RZ3]::ShowWindow($h, 9) | Out-Null; Start-Sleep -Seconds 1 }
if ([RZ3]::IsZoomed($h)) { [RZ3]::ShowWindow($h, 9) | Out-Null; Start-Sleep -Seconds 1 }
$r = New-Object RZ3+RECT
[RZ3]::GetWindowRect($h, [ref]$r) | Out-Null
"normal_rect=$($r.Left),$($r.Top),$($r.Right),$($r.Bottom)" | Out-File -LiteralPath $log -Append -Encoding utf8
$ex = $r.Right - 4
$ey = [int](($r.Top + $r.Bottom) / 2)
[RZ3]::SetCursorPos($ex, $ey) | Out-Null
Start-Sleep -Milliseconds 500
"at_edge=$([RZ3]::Cursor()) target=$ex,$ey" | Out-File -LiteralPath $log -Append -Encoding utf8
[RZ3]::Down()
Start-Sleep -Milliseconds 250
for ($i = 1; $i -le 10; $i++) { [RZ3]::SetCursorPos($ex - 15 * $i, $ey); Start-Sleep -Milliseconds 70 }
[RZ3]::Up()
Start-Sleep -Milliseconds 800
$r2 = New-Object RZ3+RECT
[RZ3]::GetWindowRect($h, [ref]$r2) | Out-Null
"after=$($r2.Left),$($r2.Top),$($r2.Right),$($r2.Bottom) cursor=$([RZ3]::Cursor())" | Out-File -LiteralPath $log -Append -Encoding utf8
