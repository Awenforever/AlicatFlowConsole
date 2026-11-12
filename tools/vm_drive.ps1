
param([string]$Action='shot', [string]$TextFile='', [string]$Out='C:\Users\king_\AppData\Local\Temp\vm-shot.png', [int]$WaitMs=8000)
$ErrorActionPreference='Continue'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -TypeDefinition @'
using System; using System.Runtime.InteropServices;
public class VmIo {
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint x, uint y, uint d, IntPtr e);
  [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte scan, uint flags, IntPtr extra);
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L,T,R,B; }
  public static void Combo(byte a, byte b) { keybd_event(a,0,0,IntPtr.Zero); System.Threading.Thread.Sleep(60); keybd_event(b,0,0,IntPtr.Zero); System.Threading.Thread.Sleep(60); keybd_event(b,0,2,IntPtr.Zero); keybd_event(a,0,2,IntPtr.Zero); }
  public static void Click(int x, int y) { SetCursorPos(x,y); System.Threading.Thread.Sleep(80); mouse_event(0x0002,0,0,0,IntPtr.Zero); System.Threading.Thread.Sleep(80); mouse_event(0x0004,0,0,0,IntPtr.Zero); }
  public static IntPtr VmHandle() { foreach (var p in System.Diagnostics.Process.GetProcessesByName("vmware")) { if (p.MainWindowHandle != IntPtr.Zero) return p.MainWindowHandle; } return IntPtr.Zero; }
  public static void MinDsh() {
    foreach (var p in System.Diagnostics.Process.GetProcesses()) {
      if (p.MainWindowHandle == IntPtr.Zero) continue;
      try { if (p.MainWindowTitle != null && p.MainWindowTitle.Contains("DeepSeek Harness")) ShowWindow(p.MainWindowHandle, 6); } catch {}
    }
    System.Threading.Thread.Sleep(400);
  }
}
'@
$h = [VmIo]::VmHandle()
if ($h -eq [IntPtr]::Zero) { Write-Output 'NO_VM_WINDOW'; exit 7 }

if ($Action -eq 'run') {
  [VmIo]::MinDsh()
  [void][VmIo]::ShowWindow($h, 3)
  Start-Sleep -Milliseconds 400
  [void][VmIo]::SetForegroundWindow($h)
  Start-Sleep -Milliseconds 600
  $r = New-Object VmIo+RECT
  [void][VmIo]::GetWindowRect($h, [ref]$r)
  $w = $r.R - $r.L; $hh = $r.B - $r.T
  Write-Output ('RECT=' + $r.L + ',' + $r.T + ' ' + $w + 'x' + $hh)
  [VmIo]::Click($r.L + [int]($w/2), $r.T + [int]($hh * 0.62))
  Start-Sleep -Milliseconds 700
  [VmIo]::Combo(0x11, 0x47)
  Start-Sleep -Milliseconds 900
  [VmIo]::Combo(0x5B, 0x52)
  Start-Sleep -Milliseconds 1500
  $cmdText = (Get-Content -LiteralPath $TextFile -Raw).Trim()
  Write-Output ('LEN=' + $cmdText.Length)
  [System.Windows.Forms.SendKeys]::SendWait($cmdText)
  Start-Sleep -Milliseconds 800
  [System.Windows.Forms.SendKeys]::SendWait('{ENTER}')
  Write-Output 'SENT'
  Start-Sleep -Milliseconds $WaitMs
  $bmp = New-Object System.Drawing.Bitmap $w, $hh
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $g.CopyFromScreen($r.L, $r.T, 0, 0, (New-Object System.Drawing.Size $w, $hh))
  $bmp.Save($Out, [System.Drawing.Imaging.ImageFormat]::Png)
  $g.Dispose(); $bmp.Dispose()
  Write-Output ('SHOT=' + $Out)
}
elseif ($Action -eq 'shot') {
  [void][VmIo]::ShowWindow($h, 3)
  Start-Sleep -Milliseconds 400
  $r = New-Object VmIo+RECT
  [void][VmIo]::GetWindowRect($h, [ref]$r)
  $w = $r.R - $r.L; $hh = $r.B - $r.T
  $bmp = New-Object System.Drawing.Bitmap $w, $hh
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $g.CopyFromScreen($r.L, $r.T, 0, 0, (New-Object System.Drawing.Size $w, $hh))
  $bmp.Save($Out, [System.Drawing.Imaging.ImageFormat]::Png)
  $g.Dispose(); $bmp.Dispose()
  Write-Output ('SHOT=' + $Out)
}
