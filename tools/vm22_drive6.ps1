
$ErrorActionPreference = 'Continue'
$base = 'C:\Users\Public\alicat'
$log  = Join-Path $base 'drive6.log'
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
  public static void Double(int x,int y){ Move(x,y); Down(); System.Threading.Thread.Sleep(40); Up(); System.Threading.Thread.Sleep(120); Down(); System.Threading.Thread.Sleep(40); Up(); }
}
'@
$homeDir = Join-Path $base 'home'
$cfgPath = Join-Path $homeDir 'config.json'
$o = [IO.File]::ReadAllText($cfgPath) | ConvertFrom-Json
$o.ui_view_mode = 'grid'
$o | Add-Member -NotePropertyName ui_view_mode_manual -NotePropertyValue $true -Force
foreach ($d in $o.devices) { if ($d.id -eq 'ch4_main') { $d.gas = 'CH4'; $d.unit = 'SCCM' } }
[IO.File]::WriteAllText($cfgPath, ($o | ConvertTo-Json -Depth 20), (New-Object System.Text.UTF8Encoding($false)))
L 'config restored ch4_main=CH4/SCCM'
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
$probe = Start-Process -FilePath 'powershell.exe' -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',(Join-Path $base 'probe.ps1')) -PassThru -WindowStyle Hidden
L ('probe=' + $probe.Id)
$s = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
function Shot($name) {
  $bmp = New-Object System.Drawing.Bitmap $s.Width, $s.Height
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $g.CopyFromScreen($s.Location, [System.Drawing.Point]::Empty, $s.Size)
  $bmp.Save((Join-Path $base $name), [System.Drawing.Imaging.ImageFormat]::Png)
  $g.Dispose(); $bmp.Dispose()
}
Shot 'w-0-launch.png'; L 'shot w-0'
L 'apply-row3'
[Inp22]::Double(600, 300)
Start-Sleep -Seconds 3
for ($i = 1; $i -le 10; $i++) { Shot ("w-flow-{0:d2}.png" -f $i); Start-Sleep -Milliseconds 130 }
L 'shots flow'
Shot 'w-1-applied.png'
L 'alarm-wait'
Start-Sleep -Seconds 10
Shot 'w-2-alarm.png'
for ($i = 1; $i -le 6; $i++) { Shot ("w-alarm-{0:d2}.png" -f $i); Start-Sleep -Milliseconds 200 }
L 'alarm shots'
try { $probe.WaitForExit(25000) | Out-Null } catch {}
L 'done'
