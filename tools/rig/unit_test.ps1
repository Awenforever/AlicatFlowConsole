$ErrorActionPreference = 'Continue'
$log = 'C:\Users\lc\unit-test.log'
$out = New-Object System.Collections.Generic.List[string]
$sp = New-Object System.IO.Ports.SerialPort 'COM13', 19200, 'None', 8, 'One'
$sp.ReadTimeout = 500; $sp.WriteTimeout = 500
try { $sp.Open() } catch { $out.Add('open failed: ' + $_.Exception.Message); [IO.File]::WriteAllLines($log, $out, (New-Object System.Text.UTF8Encoding($false))); exit }
Start-Sleep -Milliseconds 250
function AskLines($cmd, $waitMs) {
  $sp.DiscardInBuffer()
  try { $sp.Write($cmd + "`r") } catch { return '<txerr>' }
  Start-Sleep -Milliseconds $waitMs
  $buf = New-Object byte[] 4096
  $res = ''
  for ($i = 0; $i -lt 12; $i++) {
    try { $n = $sp.Read($buf, 0, 4096) } catch { break }
    if ($n -le 0) { break }
    $res += [Text.Encoding]::ASCII.GetString($buf, 0, $n)
    Start-Sleep -Milliseconds 60
  }
  return ($res -replace "`r", ' | ')
}
function MassUnits($table) {
  $m = [regex]::Match($table, 'Mass\s+signed\s+\S+\s+\S+\s+(\S+)')
  if ($m.Success) { return $m.Groups[1].Value }
  return '?'
}
$out.Add('--- before ---')
$t0 = AskLines 'A??D*' 900
$out.Add('A mass units before: ' + (MassUnits $t0))
$out.Add('frame before: ' + (AskLines 'A' 250))
$out.Add('--- switch to SCCM ---')
$out.Add('reply: ' + (AskLines 'A$$SCCM' 900))
Start-Sleep -Milliseconds 400
$t1 = AskLines 'A??D*' 900
$out.Add('A mass units after SCCM: ' + (MassUnits $t1))
$out.Add('frame after: ' + (AskLines 'A' 250))
$out.Add('--- restore to SLPM ---')
$out.Add('reply: ' + (AskLines 'A$$SLPM' 900))
Start-Sleep -Milliseconds 400
$t2 = AskLines 'A??D*' 900
$out.Add('A mass units restored: ' + (MassUnits $t2))
$out.Add('frame final: ' + (AskLines 'A' 250))
$sp.Close()
[IO.File]::WriteAllLines($log, $out, (New-Object System.Text.UTF8Encoding($false)))