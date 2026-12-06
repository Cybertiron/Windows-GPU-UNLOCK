# Sukuria 300 MB FAT32 skaidini GPU unlock'ui NVMe diske (disk 3): sumazina C: 300 MB ir
# laisvoje vietoje (tarp C: ir Recovery) sukuria Basic Data FAT32 "GPUUNLOCK" su raide U:.
# ESP tipas priskiriamas veliau, kai failai jau nukopijuoti. Paleisti su admin teisemis.
$log = Join-Path $PSScriptRoot 'make_unlock_partition.log'
Start-Transcript -Path $log -Force | Out-Null
try {
    $c = Get-Partition -DriveLetter C
    $disk = Get-Disk -Number $c.DiskNumber
    if ($disk.Number -ne 3 -or $disk.FriendlyName -notmatch 'CT2000T705' -or $disk.PartitionStyle -ne 'GPT') { throw "C: is not on the expected NVMe disk 3 ($($disk.FriendlyName))" }
    if (Get-Volume -DriveLetter U -ErrorAction SilentlyContinue) { throw 'Drive letter U: is already in use' }
    if (Get-Partition -DiskNumber 3 | Where-Object { $_.GptType -eq '{c12a7328-f81f-11d2-ba4b-00a0c93ec93b}' -and -not $_.IsSystem }) { throw 'A second ESP already exists on disk 3' }
    $shrink = 300MB
    $sup = Get-PartitionSupportedSize -DriveLetter C
    $newSize = $c.Size - $shrink
    if ($newSize -lt $sup.SizeMin) { throw "Cannot shrink C: by 300 MB (min size $($sup.SizeMin))" }
    "C: size before: $($c.Size)"
    Resize-Partition -DriveLetter C -Size $newSize -ErrorAction Stop
    "C: size after:  $((Get-Partition -DriveLetter C).Size)"
    $p = New-Partition -DiskNumber 3 -Size $shrink -DriveLetter U -GptType '{ebd0a0a2-b9e5-4433-87c0-68b6b72699c7}' -ErrorAction Stop
    Format-Volume -Partition $p -FileSystem FAT32 -NewFileSystemLabel 'GPUUNLOCK' -Confirm:$false -ErrorAction Stop | Out-Null
    Get-Partition -DiskNumber 3 | Sort-Object Offset | Format-Table PartitionNumber, DriveLetter, Type, GptType, Size, Offset, Guid -AutoSize | Out-String -Width 250
    Get-Volume -DriveLetter U | Format-List DriveLetter, FileSystem, FileSystemLabel, Size, SizeRemaining | Out-String
    'RESULT OK'
} catch { "RESULT FAIL: $_" }
Stop-Transcript | Out-Null
