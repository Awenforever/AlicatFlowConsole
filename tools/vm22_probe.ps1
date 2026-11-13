
$ErrorActionPreference = 'Continue'
$base = 'C:\Users\Public\alicat'
$out  = Join-Path $base 'windows-probe.log'
Set-Content -LiteralPath $out -Value 'start' -Encoding UTF8
Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;
public class WinProbe {
  delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc cb, IntPtr l);
  [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetWindowTextW(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetClassNameW(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out RECT r);
  public struct RECT { public int L,T,R,B; }
  public static Dictionary<long,string> Snap(uint pid) {
    var map = new Dictionary<long,string>();
    EnumWindows((h, l) => {
      uint p; GetWindowThreadProcessId(h, out p);
      if (p != pid) return true;
      if (!IsWindowVisible(h)) return true;
      var t = new StringBuilder(512); GetWindowTextW(h, t, 512);
      var c = new StringBuilder(256); GetClassNameW(h, c, 256);
      RECT r; GetWindowRect(h, out r);
      map[(long)h] = t.ToString() + "|" + c.ToString() + "|" + r.L + "," + r.T + "," + (r.R-r.L) + "," + (r.B-r.T);
      return true;
    }, IntPtr.Zero);
    return map;
  }
}
'@
$proc = Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $proc) { Add-Content -LiteralPath $out -Value 'app-not-running' -Encoding UTF8; exit }
$pid32 = [uint32]$proc.Id
$known = @{}
$sw = [Diagnostics.Stopwatch]::StartNew()
while ($sw.Elapsed.TotalSeconds -lt 45) {
  $snap = [WinProbe]::Snap($pid32)
  foreach ($k in $snap.Keys) {
    if (-not $known.ContainsKey($k)) {
      $known[$k] = $snap[$k]
      Add-Content -LiteralPath $out -Value ("[{0:0.000}] OPEN {1} {2}" -f $sw.Elapsed.TotalSeconds, $k, $snap[$k]) -Encoding UTF8
    }
  }
  foreach ($k in @($known.Keys)) {
    if (-not $snap.ContainsKey($k)) {
      Add-Content -LiteralPath $out -Value ("[{0:0.000}] CLOSE {1} {2}" -f $sw.Elapsed.TotalSeconds, $k, $known[$k]) -Encoding UTF8
      $known.Remove($k)
    }
  }
  Start-Sleep -Milliseconds 5
}
Add-Content -LiteralPath $out -Value 'done' -Encoding UTF8
