
$ErrorActionPreference = 'Continue'
$base = 'C:\Users\Public\alicat'
$log  = Join-Path $base 'drive10.log'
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
  public static void Move(int x,int y){ SetCursorPos(x,y); System.Threading.Thread.Sleep(120); }
  public static void Down(){ mouse_event(0x0002,0,0,0,IntPtr.Zero); }
  public static void Up(){ mouse_event(0x0004,0,0,0,IntPtr.Zero); }
  public static void Double(int x,int y){ Move(x,y); Down(); System.Threading.Thread.Sleep(40); Up(); System.Threading.Thread.Sleep(120); Down(); System.Threading.Thread.Sleep(40); Up(); }
  public static void Click(int x,int y){ Move(x,y); Down(); System.Threading.Thread.Sleep(70); Up(); }
  public static void Raise(IntPtr h){ ShowWindow(h, 9); BringWindowToTop(h); SetForegroundWindow(h); }
  public static string Cls(IntPtr h){ var sb = new StringBuilder(256); GetClassNameW(h, sb, 256); return sb.ToString(); }
}
'@
Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Seconds 2
$app = Join-Path $base 'app'
if (Test-Path -LiteralPath $app) { Remove-Item -LiteralPath $app -Recurse -Force }
Start-Sleep -Milliseconds 500
Expand-Archive -LiteralPath (Join-Path $base 'app.zip') -DestinationPath $app -Force
$exe = Join-Path $app 'AlicatFlowConsole\AlicatFlowConsole.exe'
L ('exe=' + $exe)
$h = (Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash
L ('exe-sha=' + $h)
Get-Process | Where-Object { $_.MainWindowHandle -ne 0 -and [Wi]::Cls($_.MainWindowHandle) -eq 'ConsoleWindowClass' } | ForEach-Object { [void][Wi]::ShowWindow($_.MainWindowHandle, 6) }
$xl = Join-Path $base 'data\table.xlsx'
$env:ALICAT_FLOW_CONSOLE_HOME = (Join-Path $base 'home')
Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 500
$p = Start-Process -FilePath $exe -ArgumentList @('--demo','--excel',$xl) -PassThru
L ('pid=' + $p.Id)
$deadline = (Get-Date).AddSeconds(45)
while ((Get-Date) -lt $deadline) { Start-Sleep -Milliseconds 500; $p.Refresh(); if ($p.MainWindowHandle -ne 0) { break } }
[void][Wi]::Raise($p.MainWindowHandle)
Start-Sleep -Milliseconds 900
[Wi]::Click(820, 45)
Start-Sleep -Milliseconds 900
[void][Wi]::Raise($p.MainWindowHandle)
Start-Sleep -Milliseconds 600
$s = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
function Shot($name) {
  $bmp = New-Object System.Drawing.Bitmap $s.Width, $s.Height
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $g.CopyFromScreen($s.Location, [System.Drawing.Point]::Empty, $s.Size)
  $bmp.Save((Join-Path $base $name), [System.Drawing.Imaging.ImageFormat]::Png)
  $g.Dispose(); $bmp.Dispose(); L ('shot ' + $name)
}
Shot 'q-0-launch.png'
[Wi]::Double(600, 300)
Start-Sleep -Seconds 4
Shot 'q-1-applied.png'
Start-Sleep -Seconds 6
Shot 'q-2-late.png'
L 'done'
