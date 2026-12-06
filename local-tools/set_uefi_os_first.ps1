# Elevated: put firmware entry "UEFI OS" (U:\EFI\BOOT\BOOTX64.EFI, GPU unlock wrapper) first in {fwbootmgr}.
$out = 'C:\AI\gpu-unlock\fw-bootorder-20261203.txt'
$id = '{34ae46ed-e658-11f1-9984-806e6f6e6963}'
"== before" | Out-File $out -Encoding utf8
bcdedit /enum '{fwbootmgr}' | Out-File $out -Append -Encoding utf8
bcdedit /enum $id | Out-File $out -Append -Encoding utf8
"== set" | Out-File $out -Append -Encoding utf8
bcdedit /set '{fwbootmgr}' displayorder $id /addfirst 2>&1 | Out-File $out -Append -Encoding utf8
"== after" | Out-File $out -Append -Encoding utf8
bcdedit /enum '{fwbootmgr}' | Out-File $out -Append -Encoding utf8
