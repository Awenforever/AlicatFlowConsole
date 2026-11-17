
$ErrorActionPreference = 'Continue'
$base = 'C:\Users\Public\alicat'
$log  = Join-Path $base 'drive7.log'
function L($m) { Add-Content -LiteralPath $log -Value ("[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss.fff'), $m) -Encoding UTF8 }
Set-Content -LiteralPath $log -Value 'start' -Encoding UTF8
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -TypeDefinition @'
using System; using System.Runtime.InteropServices;
public class Inp22 {
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint x, uint y, uint d, IntPtr e);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  public static void Move(int x,int y){ SetCursorPos(x,y); System.Threading.Thread.Sleep(120); }
  public static void Down(){ mouse_event(0x0002,0,0,0,IntPtr.Zero); }
  public static void Up(){ mouse_event(0x0004,0,0,0,IntPtr.Zero); }
  public static void Click(int x,int y){ Move(x,y); Down(); System.Threading.Thread.Sleep(70); Up(); }
  public static void Double(int x,int y){ Move(x,y); Down(); System.Threading.Thread.Sleep(40); Up(); System.Threading.Thread.Sleep(120); Down(); System.Threading.Thread.Sleep(40); Up(); }
}
'@
$exe = Join-Path $base 'app\AlicatFlowConsole\AlicatFlowConsole.exe'
$xl  = Join-Path $base 'data\table.xlsx'
$homeDir = Join-Path $base 'home'
$env:ALICAT_FLOW_CONSOLE_HOME = $homeDir
$env:ALICAT_SIM_ANOMALY = '0'
Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 700
$p = Start-Process -FilePath $exe -ArgumentList @('--demo','--excel',$xl) -PassThru
L ('pid=' + $p.Id)
Start-Sleep -Seconds 14
[void][Inp22]::SetForegroundWindow($p.MainWindowHandle)
Start-Sleep -Milliseconds 600
$probe = Start-Process -FilePath 'powershell.exe' -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',(Join-Path $base 'probe.ps1')) -PassThru -WindowStyle Hidden
L ('probe=' + $probe.Id)
$mkv = Join-Path $base 'rec-ok.mkv'
if (Test-Path -LiteralPath $mkv) { Remove-Item -LiteralPath $mkv -Force }
$rec = Start-Process -FilePath (Join-Path $base 'ffmpeg.exe') -ArgumentList @('-y','-f','gdigrab','-framerate','30','-t','42','-i','desktop','-c:v','mjpeg','-q:v','4',$mkv) -PassThru -WindowStyle Hidden
L ('rec=' + $rec.Id)
Start-Sleep -Seconds 2
$s = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
function Shot($name) {
  $bmp = New-Object System.Drawing.Bitmap $s.Width, $s.Height
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $g.CopyFromScreen($s.Location, [System.Drawing.Point]::Empty, $s.Size)
  $bmp.Save((Join-Path $base $name), [System.Drawing.Imaging.ImageFormat]::Png)
  $g.Dispose(); $bmp.Dispose(); L ('shot ' + $name)
}
L 'bind'
[Inp22]::Click(1281, 264); Start-Sleep -Milliseconds 700; [Inp22]::Click(760, 205); Start-Sleep -Milliseconds 1200
Shot 'x-1-bound.png'
L 'apply'
[Inp22]::Double(600, 300)
Start-Sleep -Seconds 4
Shot 'x-2-applied.png'
L 'alarm-wait'
Start-Sleep -Seconds 12
Shot 'x-3-alarm.png'
L 'apply-again-corrected'
[Inp22]::Click(1378, 878)
Start-Sleep -Seconds 3
Shot 'x-4-apply2.png'
L 'tail'
Start-Sleep -Seconds 7
try { $rec.WaitForExit(25000) | Out-Null } catch {}
try { $probe.WaitForExit(20000) | Out-Null } catch {}
L ('mkv-bytes=' + (Get-Item $mkv -ErrorAction SilentlyContinue).Length)
L 'done'
