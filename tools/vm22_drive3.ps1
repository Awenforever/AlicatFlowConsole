
$ErrorActionPreference = 'Continue'
$base = 'C:\Users\Public\alicat'
$log  = Join-Path $base 'drive3.log'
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
L ('pid=' + $p.Id + ' session=' + $p.SessionId)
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
Shot 'v2-0-launch.png'
$mp4 = Join-Path $base 'rec30.mp4'
if (Test-Path -LiteralPath $mp4) { Remove-Item -LiteralPath $mp4 -Force }
$ff = Join-Path $base 'ffmpeg.exe'
$rec = Start-Process -FilePath $ff -ArgumentList @('-y','-f','gdigrab','-framerate','30','-t','38','-i','desktop','-c:v','libx264','-preset','ultrafast','-crf','20','-pix_fmt','yuv420p',$mp4) -PassThru -WindowStyle Hidden
L ('recorder=' + $rec.Id)
Start-Sleep -Seconds 2
L 'a-bind'
[Inp22]::Click(1281, 264)          # source button of card 1
Start-Sleep -Milliseconds 700
[Inp22]::Click(825, 205)           # C2H4 MFC (sccm) column header
Start-Sleep -Milliseconds 1200
Shot 'v2-1-bound.png'
L 'b-apply'
[Inp22]::Double(600, 300)          # double-click row 3 -> apply
Start-Sleep -Seconds 4
Shot 'v2-2-applied.png'
L 'c-alarm'
Start-Sleep -Seconds 12
Shot 'v2-3-alarm.png'
L 'd-demo-apply'
[Inp22]::Click(1378, 901)          # 应用
Start-Sleep -Seconds 2
Shot 'v2-4-apply2.png'
L 'tail'
Start-Sleep -Seconds 6
$rec.Refresh(); L ('recorder-alive=' + (-not $rec.HasExited))
try { $rec.WaitForExit(20000) | Out-Null } catch {}
L ('mp4=' + (Test-Path -LiteralPath $mp4) + ' bytes=' + (Get-Item $mp4 -ErrorAction SilentlyContinue).Length)
$uiLog = Get-ChildItem (Join-Path $homeDir 'logs') -Recurse -Filter 'ui.log' -ErrorAction SilentlyContinue | Select-Object -First 1
if ($uiLog) { L '--- ui.log tail ---'; Get-Content -LiteralPath $uiLog.FullName -Tail 40 | ForEach-Object { L ('| ' + $_) } }
L 'done'
