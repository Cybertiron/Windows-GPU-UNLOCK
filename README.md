# Two RTX 3090 cards unlocked in one boot on Windows

[![Buy Me A Coffee](https://img.buymeacoffee.com/button-api/?text=Buy%20me%20a%20coffee&emoji=%E2%98%95&slug=cybertiron&button_colour=FFDD00&font_colour=000000&font_family=Cookie&outline_colour=000000&coffee_colour=ffffff)](https://buymeacoffee.com/cybertiron)

*Nobody has bought me a coffee yet. Be the first to change that!* ☕

An **unofficial fork** of
[windows-GPU-UNLOCK/Windows-GPU-UNLOCK](https://github.com/windows-GPU-UNLOCK/Windows-GPU-UNLOCK)
that unlocks the full tensor rate of **two RTX 3090 cards in the same boot** and then starts Windows.
Upstream generates a profile only for a machine with exactly one NVIDIA card; this fork adds the
local changes that make two cards work, plus fixes for a monitor USB hub that broke the handoff.

> Personal, unsupported build. It is not reviewed or endorsed by the upstream maintainers.
> It runs before Windows and talks to the GPUs directly: use it at your own risk, on your own
> hardware, and only after reading the upstream documentation.

## Result

| Card | Slot | BF16 dense matmul, stock | BF16 after unlock |
|---|---|---|---|
| RTX 3090 Founders Edition (display) | CPU x16 | ~71 TFLOPS | **~121 TFLOPS** |
| Zotac RTX 3090 (headless) | chipset x4 | ~71 TFLOPS | **~125 TFLOPS** |

FP16 and TF32 gain about the same (+60–70 %); FP32 is unchanged. In Windows both cards read
`SS0=0x88888888 SS1=0x00000008`. Measured with `local-tools/tensor_bench.py` (PyTorch).

Tested machine: ASRock B550 Taichi (BIOS P2.00), Ryzen 9 5950X (no integrated GPU),
Windows 10 22H2, NVIDIA driver 616.92. Running on every boot since 2026-12-03.

## How it works

1. The firmware boots `BOOTX64.EFI` (the wrapper) from a small FAT32 partition on the system disk,
   first in the boot order.
2. The wrapper starts **child 1** for the display card, then **child 2** for the second card
   (child 2 is pinned by its SHA-256).
3. Each child checks its card (PCI identity, PROM hash, cold state), runs one guarded unlock
   transaction and writes a report to the partition.
4. The wrapper waits 30 s for USB to settle, verifies the UEFI driver graph and starts
   Windows Boot Manager.
5. After logon, `unlock_autotest.ps1` checks both reports, selectors and BF16 speed and shows
   a notification.

A normal Windows **restart** unlocks again. Sleep or hibernation loses the unlock.

## Changes against upstream

Based on upstream commit `88961cc`. In short:

- **Two NVIDIA cards:** the probe and profile tools pick one card by PCI bus; a child-only profile
  for the second card; the wrapper runs two children in a row.
- **Monitor USB hub fix:** the monitor's USB hub powers down when the display is released. The
  final verify and the children's graph checks now ignore USB edges, so a plugged-in monitor hub
  should no longer stop the boot on a black screen (child-check part added 2026-12-21, host tests
  pass, boot with the hub plugged in not yet confirmed).
- **Internal FAT32 partition** instead of a USB stick.
- **Stop beacon:** a stop after the display release writes `STOPnnnnnn.TXT` with the stage, status
  and driver graph instead of hanging silently.

Details, file by file: [LOCAL-TWO-CARD.md](LOCAL-TWO-CARD.md).
Background, logs and the full diff: upstream issue
[#357](https://github.com/windows-GPU-UNLOCK/Windows-GPU-UNLOCK/issues/357).

## Using it on your own machine

This is not a download-and-run package. You need:

- your **own probe captures and local profile** for each card (made with the upstream
  `research/profile/new-machine.ps1` flow; profiles are machine-specific and not included);
- Secure Boot off, Fast Startup off;
- the build tools from the upstream docs (LLVM/clang, Python).

Helper scripts used on the tested machine are in [`local-tools/`](local-tools/) (paths are
hard-coded, edit them first):

- `build-two-card.ps1 [-Install]`: build both children and the wrapper, run host tests,
  install to the partition (old files are backed up);
- `make_unlock_partition.ps1`, `install_internal_unlock.ps1`, `set_uefi_os_first.ps1`:
  create the partition, install the EFI files, set the boot order;
- `unlock_autotest.ps1`, `install_autotest_task.ps1`, `read_selectors.py`, `tensor_bench.py`:
  check the result in Windows.

**Undo:** put Windows Boot Manager first again in the BIOS boot order (or with `bcdedit`).
The cards return to stock on the next boot.

## Branches and upstream

- `two-card-windows` (default): this build.
- `main`: upstream code from when the fork was made (not kept in sync).
- The upstream README is kept as [README.upstream.md](README.upstream.md).

All credit for the unlock itself goes to the upstream project and its contributors.

## License

GPL-2.0-only, same as upstream. See [LICENSE](LICENSE) and
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Support

If this saved you time, consider [**buying me a coffee**](https://buymeacoffee.com/cybertiron) — it fuels more open-source fixes and tooling. Thank you!

