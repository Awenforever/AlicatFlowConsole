param([string]$Root='C:\alicat-test')
$ErrorActionPreference='Continue'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -AssemblyName Microsoft.VisualBasic
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public class MM {
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint x, uint y, uint d, IntPtr e);
}
'@
$log = Join-Path $Root 'grid2.log'
function L($m) { Add-Content -Path $log -Value $m -Encoding ASCII }
Set-Content -Path $log -Value 'start' -Encoding ASCII
$exe = Join-Path $Root 'AlicatFlowConsole\AlicatFlowConsole.exe'
Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 600
$p = Start-Process -FilePath $exe -ArgumentList @('--demo','--excel','C:\alicat-test\data\table.xlsx') -PassThru
Start-Sleep -Seconds 20
try { [Microsoft.VisualBasic.Interaction]::AppActivate($p.Id) | Out-Null; L 'activated' } catch { L 'activate-fail' }
Start-Sleep -Milliseconds 800
# drag the vertical splitter left to narrow the device panel
[void][MM]::SetCursorPos(1000, 500)
Start-Sleep -Milliseconds 250
[void][MM]::mouse_event(0x0002,0,0,0,[IntPtr]::Zero)
Start-Sleep -Milliseconds 200
foreach ($x in 960,900,850,800,760) { [void][MM]::SetCursorPos($x,500); Start-Sleep -Milliseconds 90 }
[void][MM]::mouse_event(0x0004,0,0,0,[IntPtr]::Zero)
L 'splitter-dragged'
Start-Sleep -Seconds 3
try { [Microsoft.VisualBasic.Interaction]::SendWait('{ENTER}') } catch {}
Start-Sleep -Seconds 7
$screen = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$bmp = New-Object System.Drawing.Bitmap $screen.Width,$screen.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($screen.Location,[System.Drawing.Point]::Empty,$screen.Size)
$bmp.Save((Join-Path $Root 'grid2.png'),[System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
L 'END'
