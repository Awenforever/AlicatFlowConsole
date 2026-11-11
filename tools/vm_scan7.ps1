param([string]$Root='C:\alicat-test')
$ErrorActionPreference='Continue'
Add-Type -TypeDefinition @'
using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
public class Fast {
  [DllImport("user32.dll")] public static extern IntPtr GetDC(IntPtr h);
  [DllImport("user32.dll")] public static extern int ReleaseDC(IntPtr h, IntPtr dc);
  [DllImport("gdi32.dll")] public static extern IntPtr CreateCompatibleDC(IntPtr dc);
  [DllImport("gdi32.dll")] public static extern IntPtr CreateCompatibleBitmap(IntPtr dc, int w, int h);
  [DllImport("gdi32.dll")] public static extern IntPtr SelectObject(IntPtr dc, IntPtr obj);
  [DllImport("gdi32.dll")] public static extern bool DeleteObject(IntPtr obj);
  [DllImport("gdi32.dll")] public static extern bool DeleteDC(IntPtr dc);
  [DllImport("gdi32.dll")] public static extern bool StretchBlt(IntPtr d, int dx, int dy, int dw, int dh, IntPtr s, int sx, int sy, int sw, int sh, uint rop);
  [DllImport("gdi32.dll")] public static extern int SetStretchBltMode(IntPtr dc, int mode);
  public int SW, SH, DW, DH;
  public int Stride;
  private Bitmap bmp;
  private IntPtr screenDc, memDc, dib;
  public Fast(int sw, int sh, int dw, int dh) {
    SW=sw; SH=sh; DW=dw; DH=dh;
    screenDc = GetDC(IntPtr.Zero);
    memDc = CreateCompatibleDC(screenDc);
    dib = CreateCompatibleBitmap(screenDc, dw, dh);
    SelectObject(memDc, dib);
    SetStretchBltMode(memDc, 4);
    bmp = new Bitmap(dw, dh, PixelFormat.Format32bppArgb);
  }
  public byte[] Grab() {
    StretchBlt(memDc, 0,0,DW,DH, screenDc, 0,0,SW,SH, 0x00CC0020);
    using (var g = Graphics.FromImage(bmp)) {
      var hdc = g.GetHdc();
      try { StretchBlt(hdc, 0,0,DW,DH, memDc, 0,0,DW,DH, 0x00CC0020); }
      finally { g.ReleaseHdc(hdc); }
    }
    var bd = bmp.LockBits(new Rectangle(0,0,DW,DH), ImageLockMode.ReadOnly, PixelFormat.Format32bppArgb);
    Stride = Math.Abs(bd.Stride);
    var buf = new byte[Stride*DH];
    Marshal.Copy(bd.Scan0, buf, 0, buf.Length);
    bmp.UnlockBits(bd);
    return buf;
  }
  public int[] Diff(byte[] a, byte[] b) {
    int minX=DW, minY=DH, maxX=-1, maxY=-1, cnt=0;
    for (int y=0; y<DH; y++) {
      int row = y*Stride;
      for (int x=0; x<DW; x++) {
        int i = row + x*4;
        int d = Math.Abs((int)a[i+1] - (int)b[i+1]) + Math.Abs((int)a[i+2] - (int)b[i+2]);
        if (d > 40) { cnt++; if (x<minX) minX=x; if (y<minY) minY=y; if (x>maxX) maxX=x; if (y>maxY) maxY=y; }
      }
    }
    double sx = (double)SW/DW, sy = (double)SH/DH;
    return new int[]{cnt,(int)(minX*sx),(int)(minY*sy),(int)((maxX-minX+1)*sx),(int)((maxY-minY+1)*sy)};
  }
  public void Close() { DeleteObject(dib); DeleteDC(memDc); ReleaseDC(IntPtr.Zero, screenDc); bmp.Dispose(); }
}
'@ -ReferencedAssemblies System.Drawing
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$s = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$f = New-Object Fast($s.Width, $s.Height, 480, 270)
$log = Join-Path $Root 'scan7.log'
function L($m) { Add-Content -Path $log -Value $m -Encoding ASCII }
Set-Content -Path $log -Value 'start' -Encoding ASCII
$out = Join-Path $Root 'scan7'
if (Test-Path $out) { Remove-Item $out -Recurse -Force -ErrorAction SilentlyContinue }
New-Item -ItemType Directory -Path $out | Out-Null
$t0 = Get-Date; $null = $f.Grab(); L ('GRAB_MS=' + [int](((Get-Date)-$t0).TotalMilliseconds))
$exe = Join-Path $Root 'AlicatFlowConsole\AlicatFlowConsole.exe'
$p = Start-Process -FilePath $exe -ArgumentList @('--demo','--excel','C:\alicat-test\data\table.xlsx') -PassThru
Start-Sleep -Seconds 20
$ref = $f.Grab()
$N = 900; $boxes = 0
$sw = [Diagnostics.Stopwatch]::StartNew()
for ($i=0; $i -lt $N; $i++) {
  $cur = $f.Grab()
  $d = $f.Diff($ref, $cur)
  if ($d[0] -gt 20 -and $d[0] -lt 9000) {
    $area = [double]$d[3]*$d[4]/($s.Width*$s.Height)
    if ($area -lt 0.12 -and $d[2] -ge 120) {
      $boxes++
      L ('BOX i={0} px={1} box=({2},{3}) {4}x{5}' -f $i,$d[0],$d[1],$d[2],$d[3],$d[4])
      $bmp2 = New-Object System.Drawing.Bitmap $s.Width,$s.Height
      $g2 = [System.Drawing.Graphics]::FromImage($bmp2)
      $g2.CopyFromScreen($s.Location,[System.Drawing.Point]::Empty,$s.Size)
      $bmp2.Save((Join-Path $out ('w{0:d4}.png' -f $i)),[System.Drawing.Imaging.ImageFormat]::Png)
      $g2.Dispose(); $bmp2.Dispose()
    }
  }
  if ($i -eq 60) { try { [System.Windows.Forms.SendKeys]::SendWait('{ENTER}') } catch {}; L 'APPLY_ENTER i=60' }
  Start-Sleep -Milliseconds 3
}
$sw.Stop()
L ('FPS=' + [math]::Round($N / $sw.Elapsed.TotalSeconds, 1))
$f.Close()
Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
L ('END boxes=' + $boxes)
