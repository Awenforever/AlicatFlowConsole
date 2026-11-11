param([string]$Root='C:\alicat-test')
$ErrorActionPreference='Continue'
Get-Process powershell -ErrorAction SilentlyContinue | Where-Object { $_.Id -ne $PID -and $_.StartTime -gt (Get-Date).AddMinutes(-15) } | Stop-Process -Force -ErrorAction SilentlyContinue
Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 600
Add-Type -TypeDefinition @'
using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using System.Threading;
public class Cap {
  public int W = 1920, H = 1080, CW = 120, CH = 68, Cell = 4;
  private Bitmap full, small;
  private Graphics gf, gs;
  private Rectangle rect;
  private int stride;
  public Cap(int w, int h) {
    W = w; H = h;
    full = new Bitmap(W, H, PixelFormat.Format32bppArgb);
    small = new Bitmap(CW*Cell, CH*Cell, PixelFormat.Format32bppArgb);
    gf = Graphics.FromImage(full);
    gs = Graphics.FromImage(small);
    gs.InterpolationMode = System.Drawing.Drawing2D.InterpolationMode.Bilinear;
    rect = new Rectangle(0,0,CW*Cell,CH*Cell);
  }
  public byte[] Grab() {
    gf.CopyFromScreen(0,0,0,0,new Size(W,H),CopyPixelOperation.SourceCopy);
    gs.DrawImage(full, rect);
    var bd = small.LockBits(rect, ImageLockMode.ReadOnly, PixelFormat.Format32bppArgb);
    stride = Math.Abs(bd.Stride);
    var buf = new byte[stride*CH*Cell];
    Marshal.Copy(bd.Scan0, buf, 0, buf.Length);
    small.UnlockBits(bd);
    var cells = new byte[CW*CH];
    for (int cy=0; cy<CH; cy++)
      for (int cx=0; cx<CW; cx++)
        cells[cy*CW+cx] = buf[(cy*Cell)*stride + (cx*Cell)*4 + 1];
    return cells;
  }
  public int[] Diff(byte[] a, byte[] b) {
    int minX=CW, minY=CH, maxX=-1, maxY=-1, cnt=0;
    for (int cy=0; cy<CH; cy++)
      for (int cx=0; cx<CW; cx++) {
        int d = Math.Abs((int)a[cy*CW+cx] - (int)b[cy*CW+cx]);
        if (d > 18) { cnt++; if (cx<minX) minX=cx; if (cy<minY) minY=cy; if (cx>maxX) maxX=cx; if (cy>maxY) maxY=cy; }
      }
    return new int[]{cnt,minX*Cell,minY*Cell,(maxX-minX+1)*Cell,(maxY-minY+1)*Cell};
  }
  public void Save(string path) { full.Save(path, ImageFormat.Png); }
  public void Close() { gf.Dispose(); gs.Dispose(); full.Dispose(); small.Dispose(); }
}
'@ -ReferencedAssemblies System.Drawing, System.Windows.Forms
Add-Type -AssemblyName System.Windows.Forms
$screen = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$cap = New-Object Cap($screen.Width, $screen.Height)
$log = Join-Path $Root 'scan6.log'
function L($m) { Add-Content -Path $log -Value $m -Encoding ASCII }
Set-Content -Path $log -Value 'start' -Encoding ASCII
$out = Join-Path $Root 'scan6'
if (Test-Path $out) { Remove-Item $out -Recurse -Force -ErrorAction SilentlyContinue }
New-Item -ItemType Directory -Path $out | Out-Null
# measure raw capture rate first
$t0 = Get-Date
$tmp = $cap.Grab()
$dt = ((Get-Date) - $t0).TotalMilliseconds
L ('GRAB_MS=' + [int]$dt)
$exe = Join-Path $Root 'AlicatFlowConsole\AlicatFlowConsole.exe'
$p = Start-Process -FilePath $exe -ArgumentList @('--demo','--excel','C:\alicat-test\data\table.xlsx') -PassThru
Start-Sleep -Seconds 20
$ref = $cap.Grab()
$N = 900
$frames = 0; $boxes = 0
$sw = [Diagnostics.Stopwatch]::StartNew()
for ($i=0; $i -lt $N; $i++) {
  $cur = $cap.Grab()
  $frames++
  $d = $cap.Diff($ref, $cur)
  if ($d[0] -gt 4 -and $d[0] -lt 400) {
    $area = [double]$d[3]*$d[4]/($screen.Width*$screen.Height)
    if ($area -lt 0.12 -and $d[2] -ge 120) { $boxes++; $cap.Save((Join-Path $out ('v{0:d4}.png' -f $i))); L ('BOX i={0} cells={1} box=({2},{3}) {4}x{5}' -f $i,$d[0],$d[1],$d[2],$d[3],$d[4]) }
  }
  if ($i -eq 60) { try { [System.Windows.Forms.SendKeys]::SendWait('{ENTER}') } catch {}; L 'APPLY_ENTER i=60' }
  Start-Sleep -Milliseconds 5
}
$sw.Stop()
L ('FPS=' + [math]::Round($frames / $sw.Elapsed.TotalSeconds, 1))
$cap.Save((Join-Path $out 'final.png'))
$cap.Close()
Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
L ('END boxes=' + $boxes)
