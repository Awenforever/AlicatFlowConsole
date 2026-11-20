
$log = 'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime\input-probe.log'
"probe $(Get-Date -Format HH:mm:ss)" | Out-File -LiteralPath $log -Encoding utf8
Add-Type @'
using System;
using System.Runtime.InteropServices;
public class IP3 {
  [DllImport("user32.dll", SetLastError=true)] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll", SetLastError=true)] public static extern bool GetCursorPos(out POINT p);
  public struct POINT { public int X, Y; }
  public static string Probe(int x, int y) {
    try {
      POINT before; bool okb = GetCursorPos(out before);
      bool ok = SetCursorPos(x, y);
      int err = Marshal.GetLastWin32Error();
      System.Threading.Thread.Sleep(300);
      POINT after; bool oka = GetCursorPos(out after);
      return "before=" + before.X + "," + before.Y + " okb=" + okb +
             " set=" + x + "," + y + " ok=" + ok + " err=" + err +
             " after=" + after.X + "," + after.Y + " oka=" + oka;
    } catch (Exception ex) { return "EX " + ex.Message; }
  }
}
'@
[IP3]::Probe(1000, 500) | Out-File -LiteralPath $log -Append -Encoding utf8
"done" | Out-File -LiteralPath $log -Append -Encoding utf8
