param(
  [string]$Path,
  [string[]]$Patterns
)
$bytes = [IO.File]::ReadAllBytes($Path)
$sb = New-Object System.Text.StringBuilder
$strings = New-Object "System.Collections.Generic.List[string]"
$cur = New-Object System.Text.StringBuilder
foreach ($b in $bytes) {
  if ($b -ge 32 -and $b -le 126) {
    [void]$cur.Append([char]$b)
  } else {
    if ($cur.Length -ge 4) { $strings.Add($cur.ToString()) }
    [void]$cur.Clear()
  }
}
if ($cur.Length -ge 4) { $strings.Add($cur.ToString()) }

Write-Output ("TOTAL_STRINGS=" + $strings.Count)
foreach ($p in $Patterns) {
  $rx = [regex]::Escape($p)
  $hits = $strings | Where-Object { $_ -match $rx } | Sort-Object -Unique
  Write-Output ("### pattern '" + $p + "' hits=" + $hits.Count)
  $hits | Select-Object -First 40 | ForEach-Object { "  " + $_ }
}
