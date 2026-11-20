$ErrorActionPreference = 'Continue'
$log = 'C:\Users\lc\ls-base.log'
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
foreach ($d in @(@{id='SN66740';n='A'},@{id='SN565229';n='B'},@{id='SN61953';n='E'},@{id='scan_f';n='F'})) {
  $out.Add($d.n + ' LS: ' + (Send-Cmd @{ cmd='ls'; device=$d.id }))
}
[IO.File]::WriteAllLines($log, $out, (New-Object System.Text.UTF8Encoding($false)))