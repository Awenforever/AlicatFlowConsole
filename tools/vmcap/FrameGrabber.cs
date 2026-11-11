using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Runtime.InteropServices;
using System.Threading;

public class FrameGrabber
{
    [StructLayout(LayoutKind.Sequential)]
    public struct RECT { public int L, T, R, B; }

    [StructLayout(LayoutKind.Sequential)]
    public struct BIH
    {
        public uint biSize; public int biWidth; public int biHeight;
        public ushort biPlanes; public ushort biBitCount; public uint biCompression;
        public uint biSizeImage; public int biXPels; public int biYPels;
        public uint biClrUsed; public uint biClrImportant;
    }

    [DllImport("winmm.dll", EntryPoint = "timeBeginPeriod")] public static extern uint TimeBeginPeriod(uint ms);
    [DllImport("winmm.dll", EntryPoint = "timeEndPeriod")] public static extern uint TimeEndPeriod(uint ms);

    [DllImport("user32.dll")] static extern IntPtr GetDC(IntPtr h);
    [DllImport("user32.dll")] static extern int ReleaseDC(IntPtr h, IntPtr dc);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("gdi32.dll")] static extern IntPtr CreateCompatibleDC(IntPtr dc);
    [DllImport("gdi32.dll")] static extern IntPtr SelectObject(IntPtr dc, IntPtr o);
    [DllImport("gdi32.dll")] static extern bool DeleteObject(IntPtr o);
    [DllImport("gdi32.dll")] static extern bool DeleteDC(IntPtr d);
    [DllImport("gdi32.dll")] static extern bool BitBlt(IntPtr d, int x, int y, int w, int h, IntPtr s, int sx, int sy, uint rop);
    [DllImport("gdi32.dll")] static extern IntPtr CreateDIBSection(IntPtr dc, ref BIH bmi, uint usage, out IntPtr bits, IntPtr hSection, uint offset);

    public int X, Y, W, H;
    IntPtr sdc, mdc, dib, bits;
    int[] prevHash, curHash;
    int rows, cols, step;

    public FrameGrabber(int x, int y, int w, int h, int sampleStep)
    {
        X = x; Y = y; W = w; H = h; step = sampleStep < 1 ? 1 : sampleStep;
        sdc = GetDC(IntPtr.Zero);
        mdc = CreateCompatibleDC(sdc);
        BIH bi = new BIH();
        bi.biSize = 40; bi.biWidth = w; bi.biHeight = -h;
        bi.biPlanes = 1; bi.biBitCount = 32; bi.biCompression = 0;
        dib = CreateDIBSection(sdc, ref bi, 0, out bits, IntPtr.Zero, 0);
        SelectObject(mdc, dib);
        cols = (w + step - 1) / step;
        rows = (h + step - 1) / step;
        int n = cols * rows;
        prevHash = new int[n];
        curHash = new int[n];
        Grab();
        CurHash();
        Array.Copy(curHash, prevHash, n);
    }

    void Blit() { BitBlt(mdc, 0, 0, W, H, sdc, X, Y, 0x00CC0020); }

    // Fast per-cell intensity signature read straight from the DIB pointer.
    // Writes into a reused buffer: allocating 1.5 MB per frame dominated the
    // frame time through GC alone.
    unsafe void CurHash()
    {
        int[] h = curHash;
        byte* p = (byte*)bits;
        int stride = W * 4;
        for (int ry = 0; ry < rows; ry++)
        {
            byte* rowp = p + (long)ry * step * stride;
            for (int rx = 0; rx < cols; rx++)
            {
                byte* q = rowp + rx * step * 4;
                h[ry * cols + rx] = q[1] + (q[2] << 8);
            }
        }
    }

    public void Grab() { Blit(); }

    // Pure blit cost, for tuning only.
    public void BlitOnly() { Blit(); }

    public int[] Diff(int threshold)
    {
        CurHash();
        int[] cur = curHash;
        int minX = cols, minY = rows, maxX = -1, maxY = -1, cnt = 0;
        for (int ry = 0; ry < rows; ry++)
        {
            int r0 = ry * cols;
            for (int rx = 0; rx < cols; rx++)
            {
                int a = prevHash[r0 + rx], b = cur[r0 + rx];
                if (a == b) continue;
                int dg = Math.Abs((a & 0xFF) - (b & 0xFF));
                int dr = Math.Abs((a >> 8) - (b >> 8));
                if (dg + dr > threshold)
                {
                    cnt++;
                    if (rx < minX) minX = rx; if (ry < minY) minY = ry;
                    if (rx > maxX) maxX = rx; if (ry > maxY) maxY = ry;
                }
            }
        }
        Array.Copy(cur, prevHash, cur.Length);
        if (maxX < 0) return new int[] { 0, 0, 0, 0, 0 };
        return new int[] { cnt, minX * step, minY * step, (maxX - minX + 1) * step, (maxY - minY + 1) * step };
    }

    public void SaveScreen(string path)
    {
        using (Bitmap bmp = new Bitmap(W, H))
        {
            using (Graphics g = Graphics.FromImage(bmp))
                g.CopyFromScreen(X, Y, 0, 0, new Size(W, H));
            bmp.Save(path, ImageFormat.Png);
        }
    }

    public void Close()
    {
        if (dib != IntPtr.Zero) DeleteObject(dib);
        if (mdc != IntPtr.Zero) DeleteDC(mdc);
        if (sdc != IntPtr.Zero) ReleaseDC(IntPtr.Zero, sdc);
    }
}

public class Recorder
{
    public List<string> Events = new List<string>();
    public int Frames;
    public double Seconds;
    public double WorstFrameMs;
    public double AvgFrameMs;
    public double TotalBlitMs;
    public double TotalDiffMs;
    public string Note = "";

    public void Run(IntPtr hwnd, int seconds, int fps, string outDir, int step, int threshold,
                    double maxArea, int applyFrame, Action applyAction)
    {
        FrameGrabber.RECT r;
        if (!FrameGrabber.GetWindowRect(hwnd, out r)) { Note = "GetWindowRect failed"; return; }
        int w = r.R - r.L, h = r.B - r.T;
        if (w <= 0 || h <= 0) { Note = "bad rect"; return; }

        if (!Directory.Exists(outDir)) Directory.CreateDirectory(outDir);
        FrameGrabber g = new FrameGrabber(r.L, r.T, w, h, step);
        // Without this the default 15.6 ms timer makes every Sleep overshoot
        // and the loop tops out around 21 fps no matter how fast the blit is.
        FrameGrabber.TimeBeginPeriod(1);
        double budget = 1000.0 / fps;
        Stopwatch sw = Stopwatch.StartNew();
        bool applied = false;
        int overruns = 0;
        double totalMs = 0;

        while (sw.Elapsed.TotalSeconds < seconds)
        {
            double t0 = sw.Elapsed.TotalMilliseconds;
            g.Grab();
            double tBlit = sw.Elapsed.TotalMilliseconds - t0;
            int[] d = g.Diff(threshold);
            double tDiff = sw.Elapsed.TotalMilliseconds - t0 - tBlit;
            TotalBlitMs += tBlit;
            TotalDiffMs += tDiff;
            Frames++;

            if (d[0] > 20 && d[0] < 400000)
            {
                int bw = d[3], bh = d[4];
                double area = (double)bw * bh / ((double)w * h);
                if (area < maxArea)
                {
                    string name = "f" + Frames.ToString("D4") + ".png";
                    g.SaveScreen(Path.Combine(outDir, name));
                    Events.Add(string.Format("t={0:F2} px={1} box=({2},{3}) {4}x{5} {6}",
                        sw.Elapsed.TotalSeconds, d[0], d[1], d[2], bw, bh, name));
                }
            }

            if (!applied && Frames == applyFrame && applyAction != null) { applied = true; applyAction(); }

            double used = sw.Elapsed.TotalMilliseconds - t0;
            totalMs += used;
            if (used > WorstFrameMs) WorstFrameMs = used;
            if (used > budget * 1.4) overruns++;
            // Sleep to just before the deadline, then spin the last stretch:
            // Sleep alone still rounds up by up to a millisecond.
            double remaining = budget - (sw.Elapsed.TotalMilliseconds - t0);
            if (remaining > 2.0) Thread.Sleep((int)(remaining - 1.5));
            while (budget - (sw.Elapsed.TotalMilliseconds - t0) > 0.2) Thread.SpinWait(200);
        }
        sw.Stop();
        FrameGrabber.TimeEndPeriod(1);
        Seconds = sw.Elapsed.TotalSeconds;
        AvgFrameMs = Frames > 0 ? totalMs / Frames : 0;
        g.Close();
        Note = "overruns=" + overruns;
    }
}
