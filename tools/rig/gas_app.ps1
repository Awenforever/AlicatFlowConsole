$ErrorActionPreference = 'Continue'
$log = 'C:\Users\lc\gas-app-test.log'
$out = New-Object System.Collections.Generic.List[string]
function Send-Cmd($obj) {
  $c = New-Object System.Net.Sockets.TcpClient
  $c.Connect('127.0.0.1', 8765)
  $s = $c.GetStream()
  $w = New-Object System.IO.StreamWriter($s)
  $r = New-Object System.IO.StreamReader($s)
  $w.WriteLine((ConvertTo-Json $obj -Compress)); $w.Flush()
  $line = $r.ReadLine()
  $w.Close(); $r.Close(); $c.Close()
  return $line
}
function GasOf($id) {
  $st = (Send-Cmd @{ cmd='state' }) | ConvertFrom-Json
  return (($st.devices | Where-Object { $_.id -eq $id }).gas)
}
$out.Add('=== app-driven gas change on E: Air -> N2 -> Air ===')
$out.Add('gas before : ' + (GasOf 'SN61953'))
$out.Add('request N2 : ' + (Send-Cmd @{ cmd='gas'; device='SN61953'; gas='N2' }))
Start-Sleep -Seconds 3
$out.Add('gas now    : ' + (GasOf 'SN61953'))
$out.Add('request Air: ' + (Send-Cmd @{ cmd='gas'; device='SN61953'; gas='Air' }))
Start-Sleep -Seconds 3
$out.Add('gas final  : ' + (GasOf 'SN61953'))
[IO.File]::WriteAllLines($log, $out, (New-Object System.Text.UTF8Encoding($false)))