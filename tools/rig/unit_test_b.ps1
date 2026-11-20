$ErrorActionPreference = 'Continue'
$log = 'C:\Users\lc\unit-test-b.log'
$out = New-Object System.Collections.Generic.List[string]
$sp = New-Object System.IO.Ports.SerialPort 'COM12', 19200, 'None', 8, 'One'
$sp.ReadTimeout = 600; $sp.WriteTimeout = 600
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
$out.Add('LS before : ' + (AskLines 'BLS' 700))
$out.Add('frame befor: ' + (AskLines 'B' 250))
$out.Add('--- B$$SLPM ---')
$out.Add('reply      : ' + (AskLines 'B$$SLPM' 900))
Start-Sleep -Milliseconds 500
$out.Add('LS after   : ' + (AskLines 'BLS' 700))
$out.Add('frame after: ' + (AskLines 'B' 250))
$out.Add('--- restore B$$SCCM ---')
$out.Add('reply      : ' + (AskLines 'B$$SCCM' 900))
Start-Sleep -Milliseconds 500
$out.Add('LS restored: ' + (AskLines 'BLS' 700))
$out.Add('frame final: ' + (AskLines 'B' 250))
$sp.Close()
[IO.File]::WriteAllLines($log, $out, (New-Object System.Text.UTF8Encoding($false)))