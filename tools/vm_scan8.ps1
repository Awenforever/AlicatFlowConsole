param([string]$Root='C:\alicat-test')
$ErrorActionPreference='Continue'
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public class DIB {
  [DllImport("user32.dll")] public static extern IntPtr GetDC(IntPtr h);
  [DllImport("user32.dll")] public static extern int ReleaseDC(IntPtr h, IntPtr dc);
  [DllImport("gdi32.dll")] public static extern IntPtr CreateCompatibleDC(IntPtr dc);
  [DllImport("gdi32.dll")] public static extern IntPtr SelectObject(IntPtr dc, IntPtr o);
  [DllImport("gdi32.dll")] public static extern bool DeleteObject(IntPtr o);
  [DllImport("gdi32.dll")] public static extern bool DeleteDC(IntPtr d);
  [DllImport("gdi32.dll")] public static extern bool StretchBlt(IntPtr d,int dx,int dy,int dw,int dh,IntPtr s,int sx,int sy,int sw,int sh,uint rop);
  [DllImport("gdi32.dll")] public static extern int SetStretchBltMode(IntPtr dc,int m);
  [StructLayout(LayoutKind.Sequential)] public struct BIH { public uint biSize; public int biWidth; public int biHeight; public ushort biPlanes; public ushort biBitCount; public uint biCompression; public uint biSizeImage; public int biXPels; public int biYPels; public uint biClrUsed; public uint biClrImportant; }
  [DllImport("gdi32.dll")] public static extern IntPtr CreateDIBSection(IntPtr dc, ref BIH bmi, uint usage, out IntPtr bits, IntPtr hSection, uint offset);
  public int SW,SH,DW,DH,Stride;
  private IntPtr sdc, mdc, dib, bits;
  private byte[] buf;
  public DIB(int sw,int sh,int dw,int dh) {
    SW=sw; SH=sh; DW=dw; DH=dh; Stride=dw*4;
    sdc = GetDC(IntPtr.Zero);
    mdc = CreateCompatibleDC(sdc);
    BIH bi = new BIH();
    bi.biSize = 40; bi.biWidth = dw; bi.biHeight = -dh; bi.biPlanes = 1; bi.biBitCount = 32; bi.biCompression = 0;
    dib = CreateDIBSection(sdc, ref bi, 0, out bits, IntPtr.Zero, 0);
    SelectObject(mdc, dib);
    SetStretchBltMode(mdc, 4);
    buf = new byte[Stride*dh];
  }
  public byte[] Grab() {
    StretchBlt(mdc,0,0,DW,DH,sdc,0,0,SW,SH,0x00CC0020);
    Marshal.Copy(bits, buf, 0, buf.Length);
    return buf;
  }
  public int[] Diff(byte[] a, byte[] b) {
    int minX=DW,minY=DH,maxX=-1,maxY=-1,cnt=0;
    for (int y=0;y<DH;y++) { int row=y*Stride;
      for (int x=0;x<DW;x++) { int i=row+x*4;
        int d=Math.Abs((int)a[i+1]-(int)b[i+1])+Math.Abs((int)a[i+2]-(int)b[i+2]);
        if (d>40) { cnt++; if(x<minX)minX=x; if(y<minY)minY=y; if(x>maxX)maxX=x; if(y>maxY)maxY=y; }
      } }
    double sx=(double)SW/DW, sy=(double)SH/DH;
    return new int[]{cnt,(int)(minX*sx),(int)(minY*sy),(int)((maxX-minX+1)*sx),(int)((maxY-minY+1)*sy)};
  }
  public void Close(){ DeleteObject(dib); DeleteDC(mdc); ReleaseDC(IntPtr.Zero,sdc); }
}
'@
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$s = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$d = New-Object DIB($s.Width, $s.Height, 480, 270)
$log = Join-Path $Root 'scan8.log'
function L($m) { Add-Content -Path $log -Value $m -Encoding ASCII }
Set-Content -Path $log -Value 'start' -Encoding ASCII
$out = Join-Path $Root 'scan8'
if (Test-Path $out) { Remove-Item $out -Recurse -Force -ErrorAction SilentlyContinue }
New-Item -ItemType Directory -Path $out | Out-Null
$null = $d.Grab()
$t0=[Diagnostics.Stopwatch]::StartNew(); for ($k=0;$k -lt 20;$k++){ $null=$d.Grab() }; $t0.Stop()
L ('GRAB_MS=' + [math]::Round($t0.Elapsed.TotalMilliseconds/20,1))
$exe = Join-Path $Root 'AlicatFlowConsole\AlicatFlowConsole.exe'
$p = Start-Process -FilePath $exe -ArgumentList @('--demo','--excel','C:\alicat-test\data\table.xlsx') -PassThru
Start-Sleep -Seconds 20
$ref = ($d.Grab()).Clone()
$N=900; $boxes=0; $fps=0
$sw=[Diagnostics.Stopwatch]::StartNew()
for ($i=0;$i -lt $N;$i++){
  $cur=$d.Grab()
  $r=$d.Diff($ref,$cur)
  if ($r[0] -gt 20 -and $r[0] -lt 9000) {
    $area=[double]$r[3]*$r[4]/($s.Width*$s.Height)
    if ($area -lt 0.12 -and $r[2] -ge 120) { $boxes++; L ('BOX i={0} px={1} box=({2},{3}) {4}x{5}' -f $i,$r[0],$r[1],$r[2],$r[3],$r[4])
      $b=New-Object System.Drawing.Bitmap $s.Width,$s.Height; $g=[System.Drawing.Graphics]::FromImage($b)
      $g.CopyFromScreen($s.Location,[System.Drawing.Point]::Empty,$s.Size)
      $b.Save((Join-Path $out ('x{0:d4}.png' -f $i)),[System.Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $b.Dispose() }
  }
  if ($i -eq 60) { try { [System.Windows.Forms.SendKeys]::SendWait('{ENTER}') } catch {}; L 'APPLY i=60' }
  if ($i -eq 200) { try { [System.Windows.Forms.SendKeys]::SendWait('{DOWN}') } catch {}; Start-Sleep -Milliseconds 150; try { [System.Windows.Forms.SendKeys]::SendWait('{ENTER}') } catch {}; L 'NEXTAPPLY i=200' }
  Start-Sleep -Milliseconds 2
}
$sw.Stop(); $fps=[math]::Round($N/$sw.Elapsed.TotalSeconds,1)
L ('FPS=' + $fps)
$d.Close()
Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
L ('END boxes=' + $boxes)
