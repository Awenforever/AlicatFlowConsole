param(
  [string]$Port,
  [string]$Units = "B",
  [double]$Seconds = 6,
  [switch]$NoDiscard
)
$ErrorActionPreference = "Stop"
$sp = New-Object System.IO.Ports.SerialPort $Port, 19200, "None", 8, "One"
$sp.ReadTimeout = 600
$sp.WriteTimeout = 600
$sp.NewLine = [string][char]13
$sp.DtrEnable = $true
$sp.RtsEnable = $true
$sp.Open()
Start-Sleep -Milliseconds 250

$sw = [Diagnostics.Stopwatch]::StartNew()
$lat = New-Object "System.Collections.Generic.List[double]"
$reads = 0
$errors = 0
$ulist = $Units.ToCharArray()
$i = 0
while ($sw.Elapsed.TotalSeconds -lt $Seconds) {
  $u = [string]$ulist[$i % $ulist.Count]
  $i++
  $t0 = $sw.Elapsed.TotalMilliseconds
  try {
    if (-not $NoDiscard) { $sp.DiscardInBuffer() }
    $sp.Write($u + [char]13)
    $line = $sp.ReadLine()
    if ($line -and $line.Trim().Length -gt 0) {
      $reads++
      $lat.Add($sw.Elapsed.TotalMilliseconds - $t0)
    } else { $errors++ }
  } catch { $errors++ }
}
$sw.Stop()
try { $sp.Close() } catch { }
$sp.Dispose()

$arr = $lat.ToArray()
[Array]::Sort($arr)
$n = $arr.Length
$hz = if ($sw.Elapsed.TotalSeconds -gt 0) { $n / $sw.Elapsed.TotalSeconds } else { 0 }
$out = [ordered]@{
  port        = $Port
  units       = $Units
  discard     = (-not $NoDiscard)
  seconds     = [Math]::Round($sw.Elapsed.TotalSeconds, 2)
  reads       = $n
  errors      = $errors
  hz          = [Math]::Round($hz, 1)
  ms_min      = if ($n) { [Math]::Round($arr[0], 1) } else { $null }
  ms_p50      = if ($n) { [Math]::Round($arr[[int]($n * 0.50)], 1) } else { $null }
  ms_p95      = if ($n) { [Math]::Round($arr[[Math]::Min($n - 1, [int]($n * 0.95))], 1) } else { $null }
  ms_max      = if ($n) { [Math]::Round($arr[$n - 1], 1) } else { $null }
  ms_avg      = if ($n) { [Math]::Round(($arr | Measure-Object -Average).Average, 1) } else { $null }
}
$out | ConvertTo-Json -Compress
