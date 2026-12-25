# Local two-card Windows build (unofficial)

> This branch is a **personal, unsupported fork** of
> [windows-GPU-UNLOCK/Windows-GPU-UNLOCK](https://github.com/windows-GPU-UNLOCK/Windows-GPU-UNLOCK),
> based on upstream commit `88961cc`. It is not reviewed or endorsed by the upstream maintainers.
> Use at your own risk. License: GPL-2.0-only, same as upstream.

Background and logs: upstream issue
[#357](https://github.com/windows-GPU-UNLOCK/Windows-GPU-UNLOCK/issues/357).

## What it does

On one machine it unlocks **two RTX 3090 cards in the same boot** and hands off to Windows:

| | Card | Slot / bus | Role |
|---|---|---|---|
| child 1 | RTX 3090 Founders Edition (`10de:2204 / 10de:147d`) | CPU x16, bus `0x0C` | display |
| child 2 | Zotac RTX 3090 (`10de:2204 / 19da:1613`) | chipset x4, bus `0x04` | headless |

Machine: ASRock B550 Taichi (BIOS P2.00), Ryzen 9 5950X (no iGPU), Windows 10 22H2, driver 616.92.

Result in Windows (2026-12-03 onward): both cards read `SS0=0x88888888 SS1=0x00000008`;
BF16 dense matmul about 121 TFLOPS (FE) and 125 TFLOPS (Zotac), against about 71 stock.

## Changes against `88961cc`

- **Stop beacon** (`internal-boot/boot/handoff.c`): on any stop after the display release it
  writes `STOPnnnnnn.TXT` (stage, status, current driver graph) and blinks keyboard LEDs,
  instead of hanging silently.
- **USB-tolerant final verify** (`full-release.c`, `handoff.c`): ignores UsbIo/Usb2Hc edges and
  waits 30 s for USB to settle. Root cause on this machine: the monitor's USB hub drops out when
  the display is released, which changed the UEFI driver graph and failed the verify.
- **USB-tolerant child graph check** (`headless-policy.h`, `GU_USB_MEDIA` builds only): the
  child's own pre-transaction graph check (`GuHeadlessCheck`) now skips the same USB edges
  (UsbIo/Usb2Hc edges and every edge on a handle carrying UsbIo). Without it, the second card's
  child failed with `FINAL status=0x8000000000000006 stage=final-cold attempted=0` whenever the
  monitor USB hub was plugged in: the hub vanished while that child ran, after the first card
  had released the display, and the child stopped before any write (black screen until power off).
  GPU-handle and console checks are unchanged; a GPU handle carrying UsbIo is rejected.
- **Internal FAT32 partition** instead of a USB stick (`app_io.c`, `handoff.c`,
  `research/headless/build-usb.ps1`). The partition GUID is read from the untracked file
  `internal-boot/boot/local-internal-partition.txt`.
- **Two NVIDIA cards:**
  - `GU_LOCAL_MULTI_NVIDIA=1`: probe and make-profile filter to one card by PCI bus.
  - `GU_LOCAL_CHILD_ONLY`: child-only profile for the second card; the child itself disconnects
    that card's own GOP driver edge, and the headless policy tolerates that one pending edge.
  - `GU_LOCAL_SECOND_CHILD` / `GU_LOCAL_SECOND_BUS`: the wrapper starts child 1, then child 2
    (pinned by SHA-256), and the final verify ignores edges of the second card.
- Host tests updated for all of the above.

## `local-tools/`

Helper scripts used on this machine. Paths are hard-coded to `C:\AI\gpu-unlock\...`; edit them.

- `build-two-card.ps1 [-Install]`: builds both children and the wrapper from two saved local
  profiles, runs host tests, and with `-Install` copies them to the internal partition.
- `make_unlock_partition.ps1`, `install_internal_unlock.ps1`, `set_uefi_os_first.ps1`:
  create the FAT32 partition, install the EFI files, put the unlock first in the firmware boot order.
- `unlock_autotest.ps1`, `install_autotest_task.ps1`: after each logon, check both cards'
  reports, selectors and BF16 speed, and show a notification.
- `read_selectors.py` / `.bat`: read SS0/SS1 from BAR0 (admin, read-only).
- `tensor_bench.py`: BF16/FP16/TF32/FP32/INT8 matmul benchmark (PyTorch).
- `beacon-runs/graph_diff.py`, `handle_paths.py`: diff the UEFI driver graph dumps.
- `patch_*.py`: the scripts that produced the two-card source changes (already applied here).
- `FE_new_machine.bat`, `stage-zotac-probe-20261203.ps1`, `shrink_check.ps1`: one-off setup steps.

Local profiles, captures and build outputs are **not** included (they are machine-specific and
git-ignored upstream). You need your own probe captures for your own cards.

## Update 2026-12-25: both cards in CPU slots (x8/x8)

The table above describes the first layout (x16 + chipset x4). The cards were then moved:

| | Card | Slot / bus | Role |
|---|---|---|---|
| child 1 | RTX 3090 Founders Edition | CPU x8, bus `0x0B`, root port 3.1 | display |
| child 2 | Zotac RTX 3090 | CPU x8, bus `0x0C`, root port 3.2 | headless |

- **Moving a card needs new profiles.** The old build found no card on its pinned bus, stopped at
  `pre-release-cold-check` before releasing any driver, and Windows booted normally with both
  cards locked. After two fresh probe captures per card, only `GU_TARGET_BUS` differed in each
  generated profile (besides the capture hashes).
- **Result:** on the first boot of the rebuilt package both cards read `SS0=0x88888888
  SS1=0x00000008` in Windows (driver 621.47). BF16 has not been re-measured in this layout.
- **The read-only probe can run from the internal partition.** Set
  `GU_LOCAL_PROBE_INTERNAL=1` (with `GU_LOCAL_MULTI_NVIDIA=1`) and run
  `build-probe.ps1 -TargetBus <bus>`; the probe then also accepts the partition from
  `local-internal-partition.txt`, so no USB stick or boot menu is needed. If it fails, it returns
  to the firmware boot order instead of halting. Here a plain Windows Restart was enough
  between captures; the generator still refuses a capture that was not in the power-on state.
- **`unlock_autotest.ps1` fix:** old reports are now pruned by time, not by name. The child takes
  the first free `AUTOnnnnnn` number, so after pruning the newest report got a low number and was
  deleted before it was read. The script then reported that no unlock had happened.
- `local-tools/build-two-card.ps1` and `unlock_autotest.ps1` now use the x8/x8 buses.
