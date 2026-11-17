param([string]$Root, [string]$Tag = 'shot')
$ErrorActionPreference='Continue'
$homeDir = Join-Path $Root ('home-' + $Tag)
$rootFull = [IO.Path]::GetFullPath($Root).TrimEnd('\') + '\'
$homeFull = [IO.Path]::GetFullPath($homeDir)
if (-not $homeFull.StartsWith($rootFull, [StringComparison]::OrdinalIgnoreCase)) { throw "Refusing to operate outside Root: $homeFull" }
if (Test-Path $homeDir) { Remove-Item $homeDir -Recurse -Force -ErrorAction SilentlyContinue }
New-Item -ItemType Directory -Path $homeDir -Force | Out-Null
$cfg = Join-Path $homeDir 'config.json'
$base = Join-Path $Root 'config.example.json'
$txt = [IO.File]::ReadAllText($base) -replace [char]0xFEFF,''
$o = $txt | ConvertFrom-Json
$o.ui_view_mode = 'grid'
$o | Add-Member -NotePropertyName ui_view_mode_manual -NotePropertyValue $true -Force
[IO.File]::WriteAllText($cfg, ($o | ConvertTo-Json -Depth 20), (New-Object System.Text.UTF8Encoding($false)))
$log = Join-Path $Root ('shot-' + $Tag + '.log')
function L($m) { Add-Content -Path $log -Value $m -Encoding ASCII }
Set-Content -Path $log -Value 'start' -Encoding ASCII
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -TypeDefinition @'
using System; using System.Runtime.InteropServices;
public class Su {
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint x, uint y, uint d, IntPtr e);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L,T,R,B; }
}
'@
$py = Join-Path $Root '.venv\Scripts\python.exe'
Get-Process python -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue }
Start-Sleep -Milliseconds 900
$env:PYTHONIOENCODING='utf-8'
$env:ALICAT_FLOW_CONSOLE_HOME = $homeDir
$env:ALICAT_SIM_ANOMALY = '0'
$xl = Join-Path $Root 'data\实验工况表.xlsx'
$p = Start-Process -FilePath $py -ArgumentList @('run_app.py','--demo','--excel', $xl) -WorkingDirectory $Root -PassThru
L ('pid=' + $p.Id)
Start-Sleep -Seconds 16
$p.Refresh()
$h = $p.MainWindowHandle
L ('hwnd=' + $h)
if ($h -eq [IntPtr]::Zero) { L 'NO_HWND'; exit 6 }
[void][Su]::SetForegroundWindow($h)
Start-Sleep -Milliseconds 700
$r = New-Object Su+RECT
[void][Su]::GetWindowRect($h, [ref]$r)
L ('rect=' + $r.L + ',' + $r.T + ' ' + ($r.R-$r.L) + 'x' + ($r.B-$r.T))
$cx = $r.L + 1128; $cy = $r.T + 843
[void][Su]::SetCursorPos($cx, $cy); Start-Sleep -Milliseconds 150
[void][Su]::mouse_event(0x0002,0,0,0,[IntPtr]::Zero); Start-Sleep -Milliseconds 80
[void][Su]::mouse_event(0x0004,0,0,0,[IntPtr]::Zero)
L 'clicked-apply'
Start-Sleep -Seconds 5
[void][Su]::SetCursorPos($r.L + 300, $r.B + 40)
Start-Sleep -Milliseconds 400
$bmp = New-Object System.Drawing.Bitmap ($r.R-$r.L), ($r.B-$r.T)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($r.L, $r.T, 0, 0, (New-Object System.Drawing.Size ($r.R-$r.L), ($r.B-$r.T)))
$bmp.Save((Join-Path $Root ('shot-' + $Tag + '.png')), [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
L 'saved'
Get-Process python -ErrorAction SilentlyContinue | Stop-Process -Force
L 'END'
