param([string]$Port, [string]$Unit)
$ErrorActionPreference = "Stop"
$sp = New-Object System.IO.Ports.SerialPort $Port, 19200, "None", 8, "One"
$sp.ReadTimeout = 700
$sp.WriteTimeout = 700
$sp.NewLine = [string][char]13
$sp.DtrEnable = $true
$sp.RtsEnable = $true
$sp.Open()
Start-Sleep -Milliseconds 250

function AskOne([string]$cmd) {
  for ($t = 0; $t -lt 2; $t++) {
    try {
      $sp.DiscardInBuffer()
      $sp.Write($cmd + [char]13)
      $ln = $sp.ReadLine()
      if ($ln -and $ln.Trim().Length -gt 0) { return $ln.Trim() }
    } catch { }
  }
  return "(no answer)"
}

function AskMulti([string]$cmd, [int]$max) {
  $sp.DiscardInBuffer()
  $sp.Write($cmd + [char]13)
  $out = New-Object "System.Collections.Generic.List[string]"
  for ($i = 0; $i -lt $max; $i++) {
    try {
      $ln = $sp.ReadLine()
      if ($ln -and $ln.Trim().Length -gt 0) { $out.Add($ln.TrimEnd()) }
    } catch { break }
  }
  if ($out.Count -eq 0) { return @("(no answer)") }
  return $out.ToArray()
}

Write-Output ("### UNIT " + $Unit + " ON " + $Port)
Write-Output ("POLL  | " + (AskOne $Unit))
Write-Output ("VE    | " + (AskOne ($Unit + "VE")))
Write-Output ("LV    | " + (AskOne ($Unit + "LV")))
Write-Output ("LS    | " + (AskOne ($Unit + "LS")))
Write-Output ("M*    | " + (AskOne ($Unit + "??M*")))
Write-Output "D*    |"
foreach ($l in (AskMulti ($Unit + "??D*") 30)) { Write-Output ("      | " + $l) }
Write-Output ""

try { $sp.Close() } catch { }
$sp.Dispose()
