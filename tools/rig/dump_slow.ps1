param([string]$Port, [string]$Unit, [int]$WindowMs = 2500)
$ErrorActionPreference = "Stop"
$sp = New-Object System.IO.Ports.SerialPort $Port, 19200, "None", 8, "One"
$sp.ReadTimeout = 500
$sp.WriteTimeout = 800
$sp.DtrEnable = $true
$sp.RtsEnable = $true
$sp.Open()
Start-Sleep -Milliseconds 300

function DrainSlow([string]$cmd) {
  $sp.DiscardInBuffer()
  $sp.Write($cmd + [char]13)
  $sb = New-Object System.Text.StringBuilder
  $sw = [Diagnostics.Stopwatch]::StartNew()
  $quiet = 0
  while ($sw.ElapsedMilliseconds -lt $WindowMs) {
    if ($sp.BytesToRead -gt 0) {
      $n = $sp.BytesToRead
      $buf = New-Object byte[] $n
      $read = $sp.Read($buf, 0, $n)
      for ($i = 0; $i -lt $read; $i++) {
        $b = $buf[$i]
        if ($b -ge 32 -and $b -le 126) { [void]$sb.Append([char]$b) }
        elseif ($b -eq 13) { [void]$sb.Append("<CR>") }
        elseif ($b -eq 10) { [void]$sb.Append("<LF>") }
        else { [void]$sb.Append("<" + $b.ToString("X2") + ">") }
      }
      $quiet = 0
    } else {
      Start-Sleep -Milliseconds 50
      $quiet += 50
      if ($quiet -ge 500 -and $sb.Length -gt 0) { break }
    }
  }
  $sw.Stop()
  return $sb.ToString()
}

Write-Output ("### UNIT " + $Unit + " ON " + $Port + " : ??D* slow drain")
$raw = DrainSlow ($Unit + "??D*")
$parts = $raw -split "<CR>"
foreach ($p in $parts) {
  $t = $p.Trim()
  if ($t.Length -gt 0) { Write-Output ("  | " + $t) }
}
Write-Output ""
try { $sp.Close() } catch { }
$sp.Dispose()
