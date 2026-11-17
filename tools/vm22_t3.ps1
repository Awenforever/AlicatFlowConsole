
$base='C:\Users\Public\alicat'
$ff = Join-Path $base 'ffmpeg.exe'
$out = Join-Path $base 't3.mkv'
if (Test-Path -LiteralPath $out) { Remove-Item -LiteralPath $out -Force }
& $ff -y -hide_banner -f gdigrab -framerate 30 -t 6 -offset_x 265 -offset_y 30 -video_size 1390x950 -i desktop -c:v mjpeg -q:v 5 $out 2>&1 | Out-File (Join-Path $base 't3.log') -Encoding utf8
$probe = Join-Path $base 'ffprobe.exe'
& $probe -v error -count_frames -select_streams v:0 -show_entries stream=nb_read_frames -of default=noprint_wrappers=1 $out | Out-File (Join-Path $base 't3.log') -Append -Encoding utf8
