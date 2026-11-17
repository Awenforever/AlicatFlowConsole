param([string]$Path, [string[]]$Patterns, [int]$MinLen = 3)
$bytes = [IO.File]::ReadAllBytes($Path)
$strings = New-Object "System.Collections.Generic.List[string]"
$cur = New-Object System.Text.StringBuilder
$i = 0
while ($i -lt $bytes.Length - 1) {
  $lo = $bytes[$i]
  $hi = $bytes[$i + 1]
  if ($hi -eq 0 -and $lo -ge 32 -and $lo -le 126) {
    [void]$cur.Append([char]$lo)
    $i += 2
  } else {
    if ($cur.Length -ge $MinLen) { $strings.Add($cur.ToString()) }
    [void]$cur.Clear()
    $i += 1
  }
}
if ($cur.Length -ge $MinLen) { $strings.Add($cur.ToString()) }
Write-Output ("UTF16_STRINGS=" + $strings.Count)
foreach ($p in $Patterns) {
  $rx = [regex]::Escape($p)
  $hits = $strings | Where-Object { $_ -match $rx } | Sort-Object -Unique
  Write-Output ("### '" + $p + "' hits=" + $hits.Count)
  $hits | Select-Object -First 30 | ForEach-Object { "  [" + $_ + "]" }
}
