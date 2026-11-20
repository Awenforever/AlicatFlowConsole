$ErrorActionPreference = 'Continue'
$log = 'C:\Users\lc\table-check.log'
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
foreach ($d in @('SN565229','scan_f','SN66740')) {
  $t = (Send-Cmd @{ cmd='table'; device=$d }) | ConvertFrom-Json
  $m = [regex]::Match($t.table, 'Mass\s+signed\s+\S+\s+\S+\s+(\S+)')
  $out.Add($d + ' table Mass units = ' + $m.Groups[1].Value)
  $out.Add('   full row: ' + ([regex]::Match($t.table, 'Mass\s+signed[^|]*').Value))
}
[IO.File]::WriteAllLines($log, $out, (New-Object System.Text.UTF8Encoding($false)))