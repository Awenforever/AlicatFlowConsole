
param([int]$Seconds=34, [int]$Fps=30, [string]$Out='E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.r22-rec')
$ErrorActionPreference='Continue'
Add-Type -TypeDefinition @'
using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using System.Threading;
public class Cap {
  [DllImport("user32.dll")] public static extern IntPtr GetDC(IntPtr h);
  [DllImport("user32.dll")] public static extern int ReleaseDC(IntPtr h, IntPtr dc);
  [DllImport("gdi32.dll")] public static extern IntPtr CreateCompatibleDC(IntPtr dc);
  [DllImport("gdi32.dll")] public static extern IntPtr CreateCompatibleBitmap(IntPtr dc, int w, int h);
  [DllImport("gdi32.dll")] public static extern IntPtr SelectObject(IntPtr dc, IntPtr obj);
  [DllImport("gdi32.dll")] public static extern bool DeleteObject(IntPtr obj);
  [DllImport("gdi32.dll")] public static extern bool DeleteDC(IntPtr dc);
  [DllImport("gdi32.dll")] public static extern bool SetStretchBltMode(IntPtr dc, int mode);
  [DllImport("gdi32.dll")] public static extern bool StretchBlt(IntPtr d,int dx,int dy,int dw,int dh,IntPtr s,int sx,int sy,int sw,int sh,uint rop);
  private IntPtr screenDc, memDc, dib;
  public int DW, DH;
  public Cap(int sw, int sh, int dw, int dh) {
    DW = dw; DH = dh;
    screenDc = GetDC(IntPtr.Zero);
    memDc = CreateCompatibleDC(screenDc);
    dib = CreateCompatibleBitmap(screenDc, dw, dh);
    SelectObject(memDc, dib);
    SetStretchBltMode(memDc, 4);
    SW = sw; SH = sh;
  }
  public int SW, SH;
  public void GrabTo(Bitmap bmp) {
    StretchBlt(memDc, 0,0,DW,DH, screenDc, 0,0,SW,SH, 0x00CC0020);
    using (var g = Graphics.FromImage(bmp)) {
      var hdc = g.GetHdc();
      try { StretchBlt(hdc, 0,0,DW,DH, memDc, 0,0,DW,DH, 0x00CC0020); }
      finally { g.ReleaseHdc(hdc); }
    }
  }
  public void Close() { DeleteObject(dib); DeleteDC(memDc); ReleaseDC(IntPtr.Zero, screenDc); }
}
'@ -ReferencedAssemblies System.Drawing
Add-Type -AssemblyName System.Windows.Forms
$s = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
if (-not (Test-Path -LiteralPath $Out)) { New-Item -ItemType Directory -Path $Out -Force | Out-Null }
$cap = New-Object Cap($s.Width, $s.Height, 1280, 720)
$bmp = New-Object System.Drawing.Bitmap 1280, 720
$codec = [System.Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | Where-Object { $_.MimeType -eq 'image/jpeg' }
$params = New-Object System.Drawing.Imaging.EncoderParameters 1
$params.Param[0] = New-Object System.Drawing.Imaging.EncoderParameter ([System.Drawing.Imaging.Encoder]::Quality, 60L)
$sw = [Diagnostics.Stopwatch]::StartNew()
$n = 0
$lag = 0
while ($sw.Elapsed.TotalSeconds -lt $Seconds) {
  $started = $sw.Elapsed.TotalMilliseconds
  $cap.GrabTo($bmp)
  $file = Join-Path $Out ('f{0:d4}.jpg' -f $n)
  $bmp.Save($file, $codec, $params)
  $n++
  $worked = $sw.Elapsed.TotalMilliseconds - $started
  $due = $n * (1000.0 / $Fps)
  $sleep = [int]($due - $sw.Elapsed.TotalMilliseconds)
  if ($sleep -gt 0) { Start-Sleep -Milliseconds $sleep } else { $lag++ }
}
$sw.Stop()
$cap.Close(); $bmp.Dispose()
$fps = [math]::Round($n / $sw.Elapsed.TotalSeconds, 1)
"FRAMES=$n FPS=$fps LATE=$lag" | Set-Content -LiteralPath (Join-Path $Out 'summary.txt') -Encoding UTF8
Write-Output ("FRAMES=$n FPS=$fps LATE=$lag")

