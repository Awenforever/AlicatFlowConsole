
$log = 'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime\force-max.log'
"start $(Get-Date -Format HH:mm:ss)" | Out-File -LiteralPath $log -Encoding utf8
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class WM {
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
}
"@
$proc = Get-Process pythonw -ErrorAction SilentlyContinue |
        Where-Object { $_.MainWindowHandle -ne 0 } |
        Sort-Object StartTime -Descending | Select-Object -First 1
"pid=$($proc.Id) hwnd=$($proc.MainWindowHandle)" | Out-File -LiteralPath $log -Append -Encoding utf8
if ($proc) {
  [WM]::ShowWindow($proc.MainWindowHandle, 3) | Out-Null   # SW_MAXIMIZE
  Start-Sleep -Seconds 3
  [WM]::SetForegroundWindow($proc.MainWindowHandle) | Out-Null
  Start-Sleep -Seconds 2
}
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
$out = 'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime\forced-max.png'
$bmp.Save($out, [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
"saved $(Test-Path -LiteralPath $out)" | Out-File -LiteralPath $log -Append -Encoding utf8
