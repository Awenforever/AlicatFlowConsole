$ErrorActionPreference = 'Continue'
Add-Type @"
using System;
using System.Text;
using System.Collections.Generic;
using System.Runtime.InteropServices;
public class Win {
  public delegate bool EnumProc(IntPtr hWnd, IntPtr lParam);
  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr lParam);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetClassName(IntPtr hWnd, StringBuilder sb, int max);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr hWnd, StringBuilder sb, int max);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hWnd, out RECT r);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
  public struct RECT { public int L, T, R, B; }
  public static List<string> Dump() {
    var list = new List<string>();
    EnumWindows((h, l) => {
      if (!IsWindowVisible(h)) return true;
      var cls = new StringBuilder(256); GetClassName(h, cls, 256);
      var txt = new StringBuilder(256); GetWindowText(h, txt, 256);
      RECT r; GetWindowRect(h, out r);
      int w = r.R - r.L, hh = r.B - r.T;
      if (w > 20 && hh > 10) {
        list.Add(cls.ToString() + '|' + txt.ToString() + '|' + r.L + ',' + r.T + ',' + w + 'x' + hh);
      }
      return true;
    }, IntPtr.Zero);
    return list;
  }
}
"@
[void][Win]::SetProcessDPIAware()
$sx = 600; $sy = 660; $ex = 1136; $ey = 442
[void][Win]::SetCursorPos($sx, $sy)
Start-Sleep -Milliseconds 300
for ($i = 1; $i -le 24; $i++) {
  $x = [int]($sx + (($ex - $sx) * $i / 24.0))
  $y = [int]($sy + (($ey - $sy) * $i / 24.0))
  [void][Win]::SetCursorPos($x, $y)
  Start-Sleep -Milliseconds 45
}
Start-Sleep -Milliseconds 2200
[Win]::Dump() | Out-File -FilePath 'C:\Users\lc\windows.txt' -Encoding utf8
'done'