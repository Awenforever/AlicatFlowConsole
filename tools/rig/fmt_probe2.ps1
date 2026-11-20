$ErrorActionPreference = 'Continue'
$log = 'C:\Users\lc\fmt-probe2.log'
$out = New-Object System.Collections.Generic.List[string]
$sp = New-Object System.IO.Ports.SerialPort 'COM13', 19200, 'None', 8, 'One'
$sp.ReadTimeout = 500; $sp.WriteTimeout = 500
try { $sp.Open() } catch { $out.Add('open failed: ' + $_.Exception.Message); [IO.File]::WriteAllLines($log, $out, (New-Object System.Text.UTF8Encoding($false))); exit }
Start-Sleep -Milliseconds 200
function AskBytes($bytes, $waitMs) {
  $sp.DiscardInBuffer()
  try { $sp.Write($bytes, 0, $bytes.Length) } catch { return '<txerr>' }
  Start-Sleep -Milliseconds $waitMs
  $buf = New-Object byte[] 512
  $res = ''
  for ($i = 0; $i -lt 5; $i++) {
    try { $n = $sp.Read($buf, 0, 512) } catch { break }
    if ($n -le 0) { break }
    $res += [Text.Encoding]::ASCII.GetString($buf, 0, $n)
    Start-Sleep -Milliseconds 100
  }
  return ($res -replace "`r",'|' -replace "`n",'`n')
}
function B($s) { return [Text.Encoding]::ASCII.GetBytes($s) }
$out.Add('poll A: ' + (AskBytes (B "A`r") 300))
$out.Add('AHLD : ' + (AskBytes (B "AHLD`r") 900))
$out.Add('poll A: ' + (AskBytes (B "A`r") 300))
$out.Add('AS0.100 CRLF : ' + (AskBytes (B "AS0.100`r`n") 1200))
$out.Add('AS0.100 semi : ' + (AskBytes (B 'AS0.100;') 1200))
$out.Add('AS0.100 space: ' + (AskBytes (B 'AS0.100 ') 1200))
$out.Add('space AS0.100: ' + (AskBytes (B ' AS0.100') 1200))
$out.Add('poll A after CRLF set: ' + (AskBytes (B "A`r") 300))
$out.Add('AS000100     : ' + (AskBytes (B "AS000100`r") 1200))
$out.Add('poll A: ' + (AskBytes (B "A`r") 300))
$out.Add('AS0.1 CR     : ' + (AskBytes (B "AS0.1`r") 2000))
$out.Add('poll A: ' + (AskBytes (B "A`r") 300))
$out.Add('zero AS0 CR  : ' + (AskBytes (B "AS0`r") 900))
$out.Add('poll A final : ' + (AskBytes (B "A`r") 300))
$sp.Close()
[IO.File]::WriteAllLines($log, $out, (New-Object System.Text.UTF8Encoding($false)))