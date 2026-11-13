
$ErrorActionPreference = 'Continue'
$base = 'C:\Users\Public\alicat'
$log  = Join-Path $base 'drive8.log'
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
  public static void Click(int x,int y){ Move(x,y); Down(); System.Threading.Thread.Sleep(70); Up(); }
  public static void Double(int x,int y){ Move(x,y); Down(); System.Threading.Thread.Sleep(40); Up(); System.Threading.Thread.Sleep(120); Down(); System.Threading.Thread.Sleep(40); Up(); }
  public static void Raise(IntPtr h){ ShowWindow(h, 9); BringWindowToTop(h); SetForegroundWindow(h); }
  public static string Cls(IntPtr h){ var sb = new StringBuilder(256); GetClassNameW(h, sb, 256); return sb.ToString(); }
}
'@
Get-Process | Where-Object { $_.MainWindowHandle -ne 0 -and [Wi]::Cls($_.MainWindowHandle) -eq 'ConsoleWindowClass' } | ForEach-Object {
  [void][Wi]::ShowWindow($_.MainWindowHandle, 6)
  L ('minimized console pid=' + $_.Id)
}
$exe = Join-Path $base 'app\AlicatFlowConsole\AlicatFlowConsole.exe'
$xl  = Join-Path $base 'data\table.xlsx'
$homeDir = Join-Path $base 'home'
$env:ALICAT_FLOW_CONSOLE_HOME = $homeDir
$env:ALICAT_SIM_ANOMALY = '0'
Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 700
$p = Start-Process -FilePath $exe -ArgumentList @('--demo','--excel',$xl) -PassThru
L ('pid=' + $p.Id)
$deadline = (Get-Date).AddSeconds(45)
while ((Get-Date) -lt $deadline) {
  Start-Sleep -Milliseconds 500
  $p.Refresh()
  if ($p.MainWindowHandle -ne 0) { break }
}
L ('hwnd=' + $p.MainWindowHandle)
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
Shot 'y-0-launch.png'
$probe = Start-Process -FilePath 'powershell.exe' -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',(Join-Path $base 'probe.ps1')) -PassThru -WindowStyle Hidden
L ('probe=' + $probe.Id)
$mkv = Join-Path $base 'rec-ok2.mkv'
if (Test-Path -LiteralPath $mkv) { Remove-Item -LiteralPath $mkv -Force }
$rec = Start-Process -FilePath (Join-Path $base 'ffmpeg.exe') -ArgumentList @('-y','-f','gdigrab','-framerate','30','-t','40','-i','desktop','-c:v','mjpeg','-q:v','4',$mkv) -PassThru -WindowStyle Hidden
L ('rec=' + $rec.Id)
Start-Sleep -Seconds 2
L 'bind'
[Wi]::Click(1281, 264); Start-Sleep -Milliseconds 700; [Wi]::Click(760, 205); Start-Sleep -Milliseconds 1500
Shot 'y-1-bound.png'
L 'apply'
[Wi]::Double(600, 300); Start-Sleep -Seconds 4
Shot 'y-2-applied.png'
L 'alarm'
Start-Sleep -Seconds 12
Shot 'y-3-alarm.png'
L 'apply-again'
[Wi]::Click(1378, 878); Start-Sleep -Seconds 3
Shot 'y-4-apply2.png'
L 'tail'
Start-Sleep -Seconds 6
try { $rec.WaitForExit(25000) | Out-Null } catch {}
try { $probe.WaitForExit(20000) | Out-Null } catch {}
L ('mkv=' + (Get-Item $mkv -ErrorAction SilentlyContinue).Length)
L 'done'
