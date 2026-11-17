
param([int]$Seconds = 40, [string]$Out = 'C:\Users\Public\alicat\rec')
$ErrorActionPreference = 'Continue'
Add-Type -TypeDefinition @'
using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
public class Cap22 {
  [DllImport("user32.dll")] public static extern IntPtr GetDC(IntPtr h);
  [DllImport("user32.dll")] public static extern int ReleaseDC(IntPtr h, IntPtr dc);
  [DllImport("gdi32.dll")] public static extern IntPtr CreateCompatibleDC(IntPtr dc);
  [DllImport("gdi32.dll")] public static extern IntPtr CreateCompatibleBitmap(IntPtr dc, int w, int h);
  [DllImport("gdi32.dll")] public static extern IntPtr SelectObject(IntPtr dc, IntPtr obj);
  [DllImport("gdi32.dll")] public static extern bool DeleteObject(IntPtr obj);
  [DllImport("gdi32.dll")] public static extern bool DeleteDC(IntPtr dc);
  [DllImport("gdi32.dll")] public static extern bool BitBlt(IntPtr d,int dx,int dy,int dw,int dh,IntPtr s,int sx,int sy,uint rop);
  private IntPtr screen, mem, dib;
  public int W, H;
  private Bitmap bmp;
  public Cap22(int w, int h) {
    W = w; H = h;
    screen = GetDC(IntPtr.Zero);
    mem = CreateCompatibleDC(screen);
    dib = CreateCompatibleBitmap(screen, w, h);
    SelectObject(mem, dib);
    bmp = new Bitmap(w, h, PixelFormat.Format24bppRgb);
  }
  public void GrabTo(IntPtr hdc) { BitBlt(hdc, 0,0,W,H, mem, 0,0, 0x00CC0020); }
  public void Grab() { BitBlt(mem, 0,0,W,H, screen, 0,0, 0x00CC0020); }
  public Bitmap Bmp { get { return bmp; } }
  public void BlitToBmp() {
    using (var g = Graphics.FromImage(bmp)) {
      var hdc = g.GetHdc();
      try { BitBlt(hdc, 0,0,W,H, mem, 0,0, 0x00CC0020); } finally { g.ReleaseHdc(hdc); }
    }
  }
  public void Close() { DeleteObject(dib); DeleteDC(mem); ReleaseDC(IntPtr.Zero, screen); bmp.Dispose(); }
}
'@ -ReferencedAssemblies System.Drawing
if (-not (Test-Path -LiteralPath $Out)) { New-Item -ItemType Directory -Path $Out -Force | Out-Null }
Add-Type -AssemblyName System.Windows.Forms
$s = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$cap = New-Object Cap22($s.Width, $s.Height)
$codec = [System.Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | Where-Object { $_.MimeType -eq 'image/jpeg' }
$prm = New-Object System.Drawing.Imaging.EncoderParameters 1
$prm.Param[0] = New-Object System.Drawing.Imaging.EncoderParameter ([System.Drawing.Imaging.Encoder]::Quality, 60L)
$sw = [Diagnostics.Stopwatch]::StartNew()
$n = 0; $late = 0
while ($sw.Elapsed.TotalSeconds -lt $Seconds) {
  $t0 = $sw.Elapsed.TotalMilliseconds
  $cap.Grab()
  $cap.BlitToBmp()
  $cap.Bmp.Save((Join-Path $Out ('f{0:d4}.jpg' -f $n)), $codec, $prm)
  $n++
  $due = $n * (1000.0 / 30.0)
  $sleep = [int]($due - $sw.Elapsed.TotalMilliseconds)
  if ($sleep -gt 0) { Start-Sleep -Milliseconds $sleep } else { $late++ }
}
$sw.Stop()
$cap.Close()
$fps = [math]::Round($n / $sw.Elapsed.TotalSeconds, 1)
("FRAMES=$n FPS=$fps LATE=$late SRC=$($s.Width)x$($s.Height)") | Set-Content -LiteralPath (Join-Path $Out 'summary.txt') -Encoding UTF8
