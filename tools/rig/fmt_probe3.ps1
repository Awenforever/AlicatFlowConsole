$ErrorActionPreference = 'Continue'
$log = 'C:\Users\lc\fmt-probe3.log'
$out = New-Object System.Collections.Generic.List[string]
$sp = New-Object System.IO.Ports.SerialPort 'COM13', 19200, 'None', 8, 'One'
$sp.ReadTimeout = 500; $sp.WriteTimeout = 500
$sp.Open(); Start-Sleep -Milliseconds 200
function Crc($s) {
  $sum = 0
  foreach ($ch in $s.ToCharArray()) { $sum = ($sum + [int][char]$ch) -band 0xFF }
  $c = (256 - $sum) -band 0xFF
  return ('{0:X2}' -f $c)
}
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
  return ($res -replace "`r",'|' -replace "`n",'')
}
function B($s) { return [Text.Encoding]::ASCII.GetBytes($s) }
$base = 'AS0.100'
foreach ($variant in @(
  ($base + '*' + (Crc $base)),
  ($base + '*' + (Crc $base).ToLower()),
  ($base + '*' + ('{0:X2}' -f (([int][char]'A' + [int][char]'S' + [int][char]'0' + [int][char]'.' + [int][char]'1' + [int][char]'0' + [int][char]'0') -band 0xFF))),
  ('A' + 'S' + '00.100' + '*' + (Crc 'AS00.100'))
)) {
  $out.Add(('TX ' + $variant + '  ->  ' + (AskBytes (B ($variant + "`r")) 900)))
  Start-Sleep -Milliseconds 200
}
$out.Add('poll A: ' + (AskBytes (B "A`r") 300))
$out.Add('zero with crc: ' + (AskBytes (B ((('AS0') + '*' + (Crc 'AS0')) + "`r")) 900))
$out.Add('poll A: ' + (AskBytes (B "A`r") 300))
$sp.Close()
[IO.File]::WriteAllLines($log, $out, (New-Object System.Text.UTF8Encoding($false)))