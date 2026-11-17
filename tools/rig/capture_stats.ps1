param(
  [string]$Port,
  [string]$Unit,
  [int]$Count = 200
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

$lines = New-Object "System.Collections.Generic.List[string]"
for ($i = 0; $i -lt $Count; $i++) {
  $ok = $false
  for ($t = 0; $t -lt 2 -and -not $ok; $t++) {
    try {
      $sp.DiscardInBuffer()
      $sp.Write($Unit + [char]13)
      $line = $sp.ReadLine()
      if ($line -and $line.Trim().Length -gt 0) {
        $lines.Add($line.Trim())
        $ok = $true
      }
    } catch { }
  }
}
try { $sp.Close() } catch { }
$sp.Dispose()

$lens = $lines | ForEach-Object { $_.Length }
$distinct = ($lines | Sort-Object -Unique).Count
$cols = @{}
foreach ($ln in $lines) {
  $tok = $ln.Split(" ", [StringSplitOptions]::RemoveEmptyEntries)
  for ($k = 1; $k -lt $tok.Length; $k++) {
    $v = 0.0
    if ([double]::TryParse($tok[$k], [ref]$v)) {
      if (-not $cols.ContainsKey($k)) { $cols[$k] = New-Object "System.Collections.Generic.List[double]" }
      $cols[$k].Add($v)
    }
  }
}
$fields = @()
foreach ($k in ($cols.Keys | Sort-Object)) {
  $vals = $cols[$k].ToArray()
  $stat = $vals | Measure-Object -Minimum -Maximum -Average
  $mean = $stat.Average
  $sum = 0.0
  foreach ($v in $vals) { $sum += ($v - $mean) * ($v - $mean) }
  $sd = if ($vals.Length -gt 1) { [Math]::Sqrt($sum / ($vals.Length - 1)) } else { 0 }
  $fields += [ordered]@{
    field = $k
    n     = $vals.Length
    min   = [Math]::Round($stat.Minimum, 4)
    max   = [Math]::Round($stat.Maximum, 4)
    mean  = [Math]::Round($mean, 4)
    sd    = [Math]::Round($sd, 4)
  }
}
[ordered]@{
  port        = $Port
  unit        = $Unit
  samples     = $lines.Count
  distinct    = $distinct
  len_min     = if ($lens) { ($lens | Measure-Object -Minimum).Minimum } else { $null }
  len_max     = if ($lens) { ($lens | Measure-Object -Maximum).Maximum } else { $null }
  sample      = if ($lines.Count) { $lines[0] } else { $null }
  last        = if ($lines.Count) { $lines[$lines.Count - 1] } else { $null }
  fields      = $fields
} | ConvertTo-Json -Compress -Depth 4
