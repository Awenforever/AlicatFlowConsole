
$log = 'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime\drag-resize.log'
"start $(Get-Date -Format HH:mm:ss)" | Out-File -LiteralPath $log -Encoding utf8
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class DR4 {
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint x, uint y, uint d, IntPtr e);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  public struct RECT { public int Left, Top, Right, Bottom; }
  public static void Down() { mouse_event(2, 0, 0, 0, IntPtr.Zero); }
  public static void Up() { mouse_event(4, 0, 0, 0, IntPtr.Zero); }
  public static void Click() { Down(); Up(); }
}
"@
$proc = Get-Process pythonw -ErrorAction SilentlyContinue |
        Where-Object { $_.MainWindowHandle -ne 0 } |
        Sort-Object StartTime -Descending | Select-Object -First 1
if (-not $proc) { "no window" | Out-File -LiteralPath $log -Append -Encoding utf8; exit }
$h = $proc.MainWindowHandle
[DR4]::SetForegroundWindow($h) | Out-Null
Start-Sleep -Milliseconds 800
$r = New-Object DR4+RECT
[DR4]::GetWindowRect($h, [ref]$r) | Out-Null
"before=$($r.Left),$($r.Top),$($r.Right),$($r.Bottom)" | Out-File -LiteralPath $log -Append -Encoding utf8
if (($r.Right - $r.Left) -gt 2000) {
  $greenX = $r.Left + 60
  $greenY = $r.Top + 22
  [DR4]::SetCursorPos($greenX, $greenY) | Out-Null
  Start-Sleep -Milliseconds 400
  [DR4]::Click()
  Start-Sleep -Seconds 2
  [DR4]::GetWindowRect($h, [ref]$r) | Out-Null
  "restored=$($r.Left),$($r.Top),$($r.Right),$($r.Bottom)" | Out-File -LiteralPath $log -Append -Encoding utf8
}
$edgeX = $r.Right - 3
$edgeY = [int](($r.Top + $r.Bottom) / 2)
[DR4]::SetCursorPos($edgeX, $edgeY) | Out-Null
Start-Sleep -Milliseconds 600
[DR4]::Down()
for ($i = 1; $i -le 12; $i++) { [DR4]::SetCursorPos($edgeX - 10 * $i, $edgeY); Start-Sleep -Milliseconds 35 }
[DR4]::Up()
Start-Sleep -Seconds 1
$r2 = New-Object DR4+RECT
[DR4]::GetWindowRect($h, [ref]$r2) | Out-Null
"after_resize=$($r2.Left),$($r2.Top),$($r2.Right),$($r2.Bottom)" | Out-File -LiteralPath $log -Append -Encoding utf8
