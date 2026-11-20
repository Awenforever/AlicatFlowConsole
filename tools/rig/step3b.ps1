$ErrorActionPreference = 'Continue'
$log = 'C:\Users\lc\step3b.log'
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
$out.Add('=== B: LS before ===')
$out.Add((Send-Cmd @{ cmd='ls'; device='SN565229' }))
$out.Add('=== write reg18 = 32768 (expect 33792) ===')
$out.Add((Send-Cmd @{ cmd='reg_write'; device='SN565229'; reg=18; value=32768; expect_current=33792 }))
Start-Sleep -Milliseconds 800
$out.Add('=== LS after ===')
$out.Add((Send-Cmd @{ cmd='ls'; device='SN565229' }))
$out.Add('=== restore reg18 = 33792 (expect 32768) ===')
$out.Add((Send-Cmd @{ cmd='reg_write'; device='SN565229'; reg=18; value=33792; expect_current=32768 }))
Start-Sleep -Milliseconds 800
$out.Add('=== LS final ===')
$out.Add((Send-Cmd @{ cmd='ls'; device='SN565229' }))
[IO.File]::WriteAllLines($log, $out, (New-Object System.Text.UTF8Encoding($false)))