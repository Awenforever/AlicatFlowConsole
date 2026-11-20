
$log = 'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime\drag-resize.log'
"start $(Get-Date -Format HH:mm:ss)" | Out-File -LiteralPath $log -Encoding utf8
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class DR5 {
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint x, uint y, uint d, IntPtr e);
  [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte scan, uint flags, IntPtr extra);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  public struct RECT { public int Left, Top, Right, Bottom; }
  public static void Down() { mouse_event(2, 0, 0, 0, IntPtr.Zero); }
  public static void Up() { mouse_event(4, 0, 0, 0, IntPtr.Zero); }
  public static void WinDown() {
    keybd_event(0x5B, 0, 0, IntPtr.Zero);
    keybd_event(0x28, 0, 0, IntPtr.Zero);
    keybd_event(0x28, 0, 2, IntPtr.Zero);
    keybd_event(0x5B, 0, 2, IntPtr.Zero);
  }
}
"@
$proc = Get-Process pythonw -ErrorAction SilentlyContinue |
        Where-Object { $_.MainWindowHandle -ne 0 } |
        Sort-Object StartTime -Descending | Select-Object -First 1
if (-not $proc) { "no window" | Out-File -LiteralPath $log -Append -Encoding utf8; exit }
$h = $proc.MainWindowHandle
[DR5]::SetForegroundWindow($h) | Out-Null
Start-Sleep -Milliseconds 900
[DR5]::WinDown()
Start-Sleep -Seconds 2
$r = New-Object DR5+RECT
[DR5]::GetWindowRect($h, [ref]$r) | Out-Null
"after_win_down=$($r.Left),$($r.Top),$($r.Right),$($r.Bottom)" | Out-File -LiteralPath $log -Append -Encoding utf8
$edgeX = $r.Right - 3
$edgeY = [int](($r.Top + $r.Bottom) / 2)
[DR5]::SetCursorPos($edgeX, $edgeY) | Out-Null
Start-Sleep -Milliseconds 600
[DR5]::Down()
for ($i = 1; $i -le 12; $i++) { [DR5]::SetCursorPos($edgeX - 10 * $i, $edgeY); Start-Sleep -Milliseconds 35 }
[DR5]::Up()
Start-Sleep -Seconds 1
$r2 = New-Object DR5+RECT
[DR5]::GetWindowRect($h, [ref]$r2) | Out-Null
"after_resize=$($r2.Left),$($r2.Top),$($r2.Right),$($r2.Bottom)" | Out-File -LiteralPath $log -Append -Encoding utf8
