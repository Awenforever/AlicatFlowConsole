
$ErrorActionPreference = 'Continue'
$base = 'C:\Users\Public\alicat'
$log  = Join-Path $base 'drive13.log'
function L($m) { Add-Content -LiteralPath $log -Value ("[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss.fff'), $m) -Encoding UTF8 }
Set-Content -LiteralPath $log -Value 'start' -Encoding UTF8
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -TypeDefinition @'
using System; using System.Runtime.InteropServices; using System.Text;
public class Wi {
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint x, uint y, uint d, IntPtr e);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool BringWindowToTop(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetClassNameW(IntPtr h, StringBuilder s, int n);
  public static void Move(int x,int y){ SetCursorPos(x,y); System.Threading.Thread.Sleep(150); }
  public static void Down(){ mouse_event(0x0002,0,0,0,IntPtr.Zero); }
  public static void Up(){ mouse_event(0x0004,0,0,0,IntPtr.Zero); }
  public static void Click(int x,int y){ Move(x,y); Down(); System.Threading.Thread.Sleep(80); Up(); }
  public static void Raise(IntPtr h){ ShowWindow(h, 9); BringWindowToTop(h); SetForegroundWindow(h); }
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
$p = Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $p) { L 'app-not-running'; exit }
[void][Wi]::Raise($p.MainWindowHandle)
Start-Sleep -Milliseconds 700
L 'open-unit-menu'
[Wi]::Click(1140, 287)
Start-Sleep -Milliseconds 1200
Shot 'w1-menu.png'; L 'shot menu'
L 'pick-slpm-from-menu'
# the popup lists units; SLPM sits below SCCM/NCCM/CCM/MLPM
[Wi]::Click(1150, 420)
Start-Sleep -Seconds 3
Shot 'w2-after-unit.png'; L 'shot after'
Start-Sleep -Seconds 2
Shot 'w3-settled.png'; L 'shot settled'
$ui = Get-ChildItem (Join-Path $base 'home\logs') -Directory | Sort-Object Name -Descending | Select-Object -First 1
if ($ui) { $f = Join-Path $ui.FullName 'ui.log'; if (Test-Path -LiteralPath $f) { L '--- ui.log ---'; Get-Content -LiteralPath $f | ForEach-Object { L ('| ' + $_) } } }
L 'done'
