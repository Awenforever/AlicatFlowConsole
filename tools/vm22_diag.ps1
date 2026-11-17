
$ErrorActionPreference = 'Continue'
$base = 'C:\Users\Public\alicat'
$log  = Join-Path $base 'drive2.log'
function L($m) { Add-Content -LiteralPath $log -Value ("[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss.fff'), $m) -Encoding UTF8 }
Set-Content -LiteralPath $log -Value 'start' -Encoding UTF8
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -TypeDefinition @'
using System; using System.Runtime.InteropServices;
public class Inp22 {
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint x, uint y, uint d, IntPtr e);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  public static void Move(int x,int y){ SetCursorPos(x,y); System.Threading.Thread.Sleep(140); }
  public static void Down(){ mouse_event(0x0002,0,0,0,IntPtr.Zero); }
  public static void Up(){ mouse_event(0x0004,0,0,0,IntPtr.Zero); }
  public static void Click(int x,int y){ Move(x,y); Down(); System.Threading.Thread.Sleep(70); Up(); }
  public static void Double(int x,int y){ Move(x,y); Down(); System.Threading.Thread.Sleep(40); Up(); System.Threading.Thread.Sleep(120); Down(); System.Threading.Thread.Sleep(40); Up(); }
}
'@
$p = Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $p) { L 'app-not-running'; exit }
[void][Inp22]::SetForegroundWindow($p.MainWindowHandle)
Start-Sleep -Milliseconds 600
$s = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
function Shot($name) {
  $bmp = New-Object System.Drawing.Bitmap $s.Width, $s.Height
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $g.CopyFromScreen($s.Location, [System.Drawing.Point]::Empty, $s.Size)
  $bmp.Save((Join-Path $base $name), [System.Drawing.Imaging.ImageFormat]::Png)
  $g.Dispose(); $bmp.Dispose()
  L ('shot ' + $name)
}
L ('alive=' + (-not $p.HasExited))
# 1) click the source button of the first card: pick mode should engage
[Inp22]::Click(1281, 264)
Start-Sleep -Milliseconds 700
Shot 'shot-a-pick.png'
# 2) click the CH4 MFC column header to bind
[Inp22]::Click(737, 205)
Start-Sleep -Milliseconds 900
Shot 'shot-b-bound.png'
L 'done'
