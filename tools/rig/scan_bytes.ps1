param([string]$Path, [string]$Needle, [int]$Context = 40, [int]$Max = 60)
$bytes = [IO.File]::ReadAllBytes($Path)
$pat = [Text.Encoding]::ASCII.GetBytes($Needle)
$hits = 0
for ($i = 0; $i -le $bytes.Length - $pat.Length; $i++) {
  $match = $true
  for ($k = 0; $k -lt $pat.Length; $k++) {
    if ($bytes[$i + $k] -ne $pat[$k]) { $match = $false; break }
  }
  if (-not $match) { continue }
  $start = [Math]::Max(0, $i - $Context)
  $len = [Math]::Min($Context * 2, $bytes.Length - $start)
  $sb = New-Object System.Text.StringBuilder
  for ($k = 0; $k -lt $len; $k++) {
    $b = $bytes[$start + $k]
    if ($b -ge 32 -and $b -le 126) { [void]$sb.Append([char]$b) } else { [void]$sb.Append(".") }
  }
  Write-Output ("@" + $i + "  " + $sb.ToString())
  $hits++
  if ($hits -ge $Max) { break }
}
Write-Output ("TOTAL=" + $hits)
