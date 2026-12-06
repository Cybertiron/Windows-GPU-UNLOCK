# Tik skaitymas: kiek galima sumazinti kiekviena toma (admin). Nieko nekeicia.
$log = Join-Path $PSScriptRoot 'shrink_check.log'
$out = foreach ($l in 'C','X','S','F') {
    try {
        $p = Get-Partition -DriveLetter $l; $s = Get-PartitionSupportedSize -DriveLetter $l -ErrorAction Stop
        "{0}: disk {1}  size {2:N2} GB  min {3:N2} GB  shrinkable {4:N2} GB" -f $l, $p.DiskNumber, ($p.Size/1GB), ($s.SizeMin/1GB), (($p.Size-$s.SizeMin)/1GB)
    } catch { "${l}: $_" }
}
$out += '-- shadow storage:'
$out += (vssadmin list shadowstorage 2>&1 | Out-String)
$out += '-- C: last unmovable file (defrag analysis):'
$out += (defrag C: /A /V 2>&1 | Select-String -Pattern 'free space|Largest|fragment' | Out-String)
$out | Set-Content -Encoding utf8 $log
