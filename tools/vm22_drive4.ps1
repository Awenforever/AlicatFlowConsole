
$ErrorActionPreference = 'Continue'
$base = 'C:\Users\Public\alicat'
$log  = Join-Path $base 'drive4.log'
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
$homeDir = Join-Path $base 'home'
$cfgPath = Join-Path $homeDir 'config.json'
$o = [IO.File]::ReadAllText($cfgPath) | ConvertFrom-Json
$o.ui_view_mode = 'grid'
$o | Add-Member -NotePropertyName ui_view_mode_manual -NotePropertyValue $true -Force
foreach ($d in $o.devices) { if ($d.id -eq 'ch4_main') { $d.gas = 'N2'; $d.unit = 'SLPM' } }
[IO.File]::WriteAllText($cfgPath, ($o | ConvertTo-Json -Depth 20), (New-Object System.Text.UTF8Encoding($false)))
L 'config ch4_main=gas:N2 unit:SLPM, grid'
$exe = Join-Path $base 'app\AlicatFlowConsole\AlicatFlowConsole.exe'
$xl  = Join-Path $base 'data\table.xlsx'
$env:ALICAT_FLOW_CONSOLE_HOME = $homeDir
$env:ALICAT_SIM_ANOMALY = '0'
Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 700
$p = Start-Process -FilePath $exe -ArgumentList @('--demo','--excel',$xl) -PassThru
L ('pid=' + $p.Id)
Start-Sleep -Seconds 14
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
Shot 'v3-0-launch.png'
$mkv = Join-Path $base 'rec30.mkv'
if (Test-Path -LiteralPath $mkv) { Remove-Item -LiteralPath $mkv -Force }
$ff = Join-Path $base 'ffmpeg.exe'
$rec = Start-Process -FilePath $ff -ArgumentList @('-y','-f','gdigrab','-framerate','30','-t','42','-i','desktop','-c:v','mjpeg','-q:v','5',$mkv) -PassThru -WindowStyle Hidden
L ('recorder=' + $rec.Id)
Start-Sleep -Seconds 2
L 'a-bind-to-own-column'
[Inp22]::Click(1281, 264)
Start-Sleep -Milliseconds 700
[Inp22]::Click(760, 205)
Start-Sleep -Milliseconds 1500
Shot 'v3-1-bound.png'
L 'b-apply'
[Inp22]::Double(600, 300)
Start-Sleep -Seconds 4
Shot 'v3-2-applied.png'
L 'c-alarm'
Start-Sleep -Seconds 13
Shot 'v3-3-alarm.png'
L 'd-apply-again'
[Inp22]::Click(1378, 901)
Start-Sleep -Seconds 2
Shot 'v3-4-apply2.png'
L 'tail-5s'
Start-Sleep -Seconds 6
$rec.Refresh(); L ('recorder-alive=' + (-not $rec.HasExited))
try { $rec.WaitForExit(25000) | Out-Null } catch {}
L ('mkv=' + (Test-Path -LiteralPath $mkv) + ' bytes=' + (Get-Item $mkv -ErrorAction SilentlyContinue).Length)
$probe = Join-Path $base 'ffprobe.exe'
if ((Test-Path -LiteralPath $probe) -and (Test-Path -LiteralPath $mkv)) {
  $info = & $probe -v error -select_streams v:0 -show_entries stream=nb_frames,avg_frame_rate -of default=noprint_wrappers=1 $mkv
  L ('probe ' + ($info -join ' '))
}
$runs = Get-ChildItem (Join-Path $homeDir 'logs') -Directory -ErrorAction SilentlyContinue | Sort-Object Name -Descending
foreach ($dir in $runs) {
  $ui = Join-Path $dir.FullName 'ui.log'
  if (Test-Path -LiteralPath $ui) {
    L ('--- ui.log ' + $dir.Name + ' ---')
    Get-Content -LiteralPath $ui -Tail 45 | ForEach-Object { L ('| ' + $_) }
    break
  }
}
L 'done'
