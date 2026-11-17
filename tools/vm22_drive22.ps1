
$ErrorActionPreference = 'Continue'
$base = 'C:\Users\Public\alicat'
$log  = Join-Path $base 'drive22.log'
function L($m) { Add-Content -LiteralPath $log -Value ("[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss.fff'), $m) -Encoding UTF8 }
Set-Content -LiteralPath $log -Value 'start' -Encoding UTF8
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -TypeDefinition @'
using System; using System.Runtime.InteropServices; using System.Text;
public class Wi {
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool BringWindowToTop(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint flags);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetClassNameW(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint x, uint y, uint d, IntPtr e);
  public static void Click(int x,int y){ SetCursorPos(x,y); System.Threading.Thread.Sleep(120); mouse_event(0x0002,0,0,0,IntPtr.Zero); System.Threading.Thread.Sleep(80); mouse_event(0x0004,0,0,0,IntPtr.Zero); }
  public static void Raise(IntPtr h){ ShowWindow(h, 3); SetWindowPos(h, (IntPtr)(-1), 0,0,0,0, 0x0002|0x0001); BringWindowToTop(h); SetForegroundWindow(h); }
  public static string Cls(IntPtr h){ var sb = new StringBuilder(256); GetClassNameW(h, sb, 256); return sb.ToString(); }
}
'@
$s = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
function Shot($name) {
  $bmp = New-Object System.Drawing.Bitmap $s.Width, $s.Height
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $g.CopyFromScreen($s.Location, [System.Drawing.Point]::Empty, $s.Size)
  $bmp.Save((Join-Path $base $name), [System.Drawing.Imaging.ImageFormat]::Png)
  $g.Dispose(); $bmp.Dispose()
}
$app = Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $app) { L 'app-not-running'; exit }
# every console/terminal window that could sit on top of the app
foreach ($proc in Get-Process) {
  if ($proc.MainWindowHandle -eq 0) { continue }
  $cls = [Wi]::Cls($proc.MainWindowHandle)
  if ($cls -eq 'ConsoleWindowClass' -or $cls -eq 'CASCADIA_HOSTING_WINDOW_CLASS') {
    [void][Wi]::ShowWindow($proc.MainWindowHandle, 6)
    L ('minimized ' + $proc.ProcessName + ' ' + $cls)
  }
}
Start-Sleep -Milliseconds 800
[void][Wi]::Raise($app.MainWindowHandle)
Start-Sleep -Milliseconds 900
Shot 'e-0-app.png'
L 'open-settings-gear'
[Wi]::Click(1252, 264)
Start-Sleep -Seconds 2
Shot 'e-1-dialog.png'
L 'switch-chip'
[Wi]::Click(1180, 190)
Start-Sleep -Seconds 1
Shot 'e-2-chip.png'
L 'scroll-body'
[Wi]::Click(1200, 640)
Start-Sleep -Milliseconds 400
Shot 'e-3-body.png'
L 'done'
