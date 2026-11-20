$ErrorActionPreference = 'Continue'
$log = 'C:\Users\lc\fmt-probe.log'
$out = New-Object System.Collections.Generic.List[string]
$sp = New-Object System.IO.Ports.SerialPort 'COM13', 19200, 'None', 8, 'One'
$sp.ReadTimeout = 400; $sp.WriteTimeout = 400
try { $sp.Open() } catch { $out.Add('open failed: ' + $_.Exception.Message); [IO.File]::WriteAllLines($log, $out, (New-Object System.Text.UTF8Encoding($false))); exit }
Start-Sleep -Milliseconds 200
function Ask($cmd, $waitMs) {
  $sp.DiscardInBuffer()
  try { $sp.Write($cmd + "`r") } catch { return '<txerr>' }
  Start-Sleep -Milliseconds $waitMs
  $buf = New-Object byte[] 512
  $res = ''
  for ($i = 0; $i -lt 4; $i++) {
    try { $n = $sp.Read($buf, 0, 512) } catch { break }
    if ($n -le 0) { break }
    $res += [Text.Encoding]::ASCII.GetString($buf, 0, $n)
    Start-Sleep -Milliseconds 80
  }
  return ($res -replace "`r",'|' -replace "`n",'')
}
$out.Add('baseline A: ' + (Ask 'A' 200))
$cands = @('AS0.100','AS00.100','AS+0.100','A S0.100','AS0.1','AS*0.100','AS 0.100','A??D*','AS?','A??')
foreach ($c in $cands) {
  $r = Ask $c 900
  $out.Add(('TX ' + $c + '  ->  ' + $r))
  Start-Sleep -Milliseconds 200
}
$out.Add('after attempts A: ' + (Ask 'A' 200))
$out.Add('zero A: ' + (Ask 'AS0' 900))
$out.Add('final A: ' + (Ask 'A' 200))
$sp.Close()
[IO.File]::WriteAllLines($log, $out, (New-Object System.Text.UTF8Encoding($false)))