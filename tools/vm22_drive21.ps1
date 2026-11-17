
$ErrorActionPreference = 'Continue'
$base = 'C:\Users\Public\alicat'
$log  = Join-Path $base 'drive21.log'
function L($m) { Add-Content -LiteralPath $log -Value ("[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss.fff'), $m) -Encoding UTF8 }
Set-Content -LiteralPath $log -Value 'start' -Encoding UTF8
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -TypeDefinition @'
using System; using System.Runtime.InteropServices; using System.Text;
public class Wi {
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool BringWindowToTop(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetClassNameW(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint x, uint y, uint d, IntPtr e);
  public static void Click(int x,int y){ SetCursorPos(x,y); System.Threading.Thread.Sleep(120); mouse_event(0x0002,0,0,0,IntPtr.Zero); System.Threading.Thread.Sleep(80); mouse_event(0x0004,0,0,0,IntPtr.Zero); }
  public static void Raise(IntPtr h){ ShowWindow(h, 9); BringWindowToTop(h); SetForegroundWindow(h); }
  public static string Cls(IntPtr h){ var sb = new StringBuilder(256); GetClassNameW(h, sb, 256); return sb.ToString(); }
}
'@
Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Seconds 2
$app = Join-Path $base 'app'
if (Test-Path -LiteralPath $app) { Remove-Item -LiteralPath $app -Recurse -Force }
Expand-Archive -LiteralPath (Join-Path $base 'app.zip') -DestinationPath $app -Force
$exe = Join-Path $app 'AlicatFlowConsole\AlicatFlowConsole.exe'
L ('exe-sha=' + (Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash)
Get-Process | Where-Object { $_.MainWindowHandle -ne 0 -and [Wi]::Cls($_.MainWindowHandle) -eq 'ConsoleWindowClass' } | ForEach-Object { [void][Wi]::ShowWindow($_.MainWindowHandle, 6) }
$env:ALICAT_FLOW_CONSOLE_HOME = (Join-Path $base 'home')
Remove-Item Env:\ALICAT_SIM_ANOMALY -ErrorAction SilentlyContinue
$p = Start-Process -FilePath $exe -ArgumentList @('--demo','--excel',(Join-Path $base 'data\table.xlsx')) -PassThru
$deadline = (Get-Date).AddSeconds(45)
while ((Get-Date) -lt $deadline) { Start-Sleep -Milliseconds 500; $p.Refresh(); if ($p.MainWindowHandle -ne 0) { break } }
[void][Wi]::Raise($p.MainWindowHandle); Start-Sleep -Milliseconds 800
[Wi]::Click(820, 45); Start-Sleep -Milliseconds 800
[void][Wi]::Raise($p.MainWindowHandle); Start-Sleep -Milliseconds 500
$s = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
function Shot($name) {
  $bmp = New-Object System.Drawing.Bitmap $s.Width, $s.Height
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $g.CopyFromScreen($s.Location, [System.Drawing.Point]::Empty, $s.Size)
  $bmp.Save((Join-Path $base $name), [System.Drawing.Imaging.ImageFormat]::Png)
  $g.Dispose(); $bmp.Dispose()
}
L 'open-card-menu'
[Wi]::Click(1387, 264)
Start-Sleep -Milliseconds 900
Shot 'dlg-0-menu.png'
L 'open-device-settings'
[Wi]::Click(1420, 310)
Start-Sleep -Seconds 2
Shot 'dlg-1-open.png'
L 'switch-device'
[Wi]::Click(1200, 470)
Start-Sleep -Seconds 1
Shot 'dlg-2-chip.png'
L 'validation'
[Wi]::Click(1160, 600)
Start-Sleep -Milliseconds 400
Shot 'dlg-3-focus.png'
L 'done'
