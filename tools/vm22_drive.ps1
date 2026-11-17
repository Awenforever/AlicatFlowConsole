
$ErrorActionPreference = 'Continue'
$base = 'C:\Users\Public\alicat'
$log  = Join-Path $base 'drive.log'
function L($m) { Add-Content -LiteralPath $log -Value ("[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss.fff'), $m) -Encoding UTF8 }
Set-Content -LiteralPath $log -Value 'start' -Encoding UTF8
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -TypeDefinition @'
using System; using System.Runtime.InteropServices;
public class Inp22 {
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint x, uint y, uint d, IntPtr e);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L,T,R,B; }
  public static void Move(int x,int y){ SetCursorPos(x,y); System.Threading.Thread.Sleep(120); }
  public static void Down(){ mouse_event(0x0002,0,0,0,IntPtr.Zero); }
  public static void Up(){ mouse_event(0x0004,0,0,0,IntPtr.Zero); }
  public static void Click(int x,int y){ Move(x,y); Down(); System.Threading.Thread.Sleep(60); Up(); }
  public static void Double(int x,int y){ Move(x,y); Down(); System.Threading.Thread.Sleep(40); Up(); System.Threading.Thread.Sleep(60); Down(); System.Threading.Thread.Sleep(40); Up(); }
}
'@
$homeDir = Join-Path $base 'home'
$cfgPath = Join-Path $homeDir 'config.json'
# Deliberately wrong gas/unit on one device, so binding the column proves the
# auto-adopt writes the device definition instead of only a label.
try {
  $o = [IO.File]::ReadAllText($cfgPath) | ConvertFrom-Json
  foreach ($d in $o.devices) {
    if ($d.id -eq 'ch4_main') { $d.gas = 'N2'; $d.unit = 'SLPM' }
  }
  [IO.File]::WriteAllText($cfgPath, ($o | ConvertTo-Json -Depth 20), (New-Object System.Text.UTF8Encoding($false)))
  L 'config-rewritten ch4_main=gas:N2,unit:SLPM'
} catch { L ('cfg-error ' + $_.Exception.Message) }

$exe = Join-Path $base 'app\AlicatFlowConsole\AlicatFlowConsole.exe'
$xl = Join-Path $base 'data\table.xlsx'
$env:ALICAT_FLOW_CONSOLE_HOME = $homeDir
$env:ALICAT_SIM_ANOMALY = '0'
Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 600
$p = Start-Process -FilePath $exe -ArgumentList @('--demo','--excel',$xl) -PassThru
L ('pid=' + $p.Id + ' session=' + $p.SessionId)
Start-Sleep -Seconds 14
$p.Refresh()
L ('alive=' + (-not $p.HasExited) + ' title=' + $p.MainWindowTitle)
[void][Inp22]::SetForegroundWindow($p.MainWindowHandle)
Start-Sleep -Milliseconds 500

# still #1: launch state, wrong gas on CH4 card
$s = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
function Shot($name) {
  $bmp = New-Object System.Drawing.Bitmap $s.Width, $s.Height
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $g.CopyFromScreen($s.Location, [System.Drawing.Point]::Empty, $s.Size)
  $bmp.Save((Join-Path $base $name), [System.Drawing.Imaging.ImageFormat]::Png)
  $g.Dispose(); $bmp.Dispose()
  L ('shot ' + $name)
}
Shot 'shot-1-launch.png'

# start 30 fps recorder (whole screen) before any operation
$recDir = Join-Path $base 'rec'
if (Test-Path -LiteralPath $recDir) { Remove-Item -LiteralPath $recDir -Recurse -Force }
$rec = Start-Process -FilePath 'powershell.exe' -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',(Join-Path $base 'rec.ps1'),'-Seconds','42','-Out',$recDir) -PassThru -WindowStyle Hidden
L ('recorder=' + $rec.Id)
Start-Sleep -Seconds 2

# (a) drag the source button of the CH4 card onto the CH4 MFC column header
L 'a-drag-start'
[Inp22]::Move(1281, 264)
[Inp22]::Down()
Start-Sleep -Milliseconds 250
foreach ($x in 1250, 1150, 1050, 950, 850, 800, 770, 750, 741) { [Inp22]::Move($x, 250); Start-Sleep -Milliseconds 70 }
[Inp22]::Move(741, 205); Start-Sleep -Milliseconds 250
[Inp22]::Up()
L 'a-drag-release'
Start-Sleep -Milliseconds 900
Shot 'shot-2-after-bind.png'

# (b) double-click row 3 to apply the condition
L 'b-double-apply'
[Inp22]::Double(600, 300)
Start-Sleep -Seconds 4
Shot 'shot-3-after-apply.png'

# (c) wait for a simulated alarm to occur
L 'c-wait-alarm'
Start-Sleep -Seconds 10
Shot 'shot-4-alarm.png'

# (d) demo mode -> apply device connection
L 'd-demo-apply'
[Inp22]::Click(886, 95)
Start-Sleep -Milliseconds 800
[Inp22]::Click(1378, 901)
Start-Sleep -Seconds 3
Shot 'shot-5-demo-apply.png'

# keep recording 5 s after the last operation, then wait for the recorder
L 'tail-wait'
Start-Sleep -Seconds 7
$rec.Refresh()
L ('recorder-alive=' + (-not $rec.HasExited))
try { $q = Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue; if ($q) { } else { L 'app-exited' } } catch {}
L 'done'
