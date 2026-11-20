$ErrorActionPreference = 'Continue'
$log = 'C:\Users\lc\reg-probe.log'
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
$devices = @(@{ id='SN66740'; name='A' }, @{ id='SN565229'; name='B' }, @{ id='SN61953'; name='E' }, @{ id='scan_f'; name='F' })
$regs = 16, 19, 20, 38, 44, 45, 46, 48, 88, 125
foreach ($d in $devices) {
  $out.Add('=== ' + $d.name + ' (' + $d.id + ') ===')
  foreach ($reg in $regs) {
    $reply = Send-Cmd @{ cmd='reg'; device=$d.id; reg=$reg }
    $out.Add('  reg ' + $reg + ' -> ' + $reply)
  }
}
[IO.File]::WriteAllLines($log, $out, (New-Object System.Text.UTF8Encoding($false)))