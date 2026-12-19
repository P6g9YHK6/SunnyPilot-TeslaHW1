> **Fork notice:** This repository is a fork of [sunnypilot/sunnypilot](https://github.com/sunnypilot/sunnypilot), which is a fork of [commaai/openpilot](https://github.com/commaai/openpilot). Built for the purpose of adding **Tesla Hardware 1** support to sunnypilot. The HW1/AP1 work is based on [xnor](https://github.com/xnor-tech/openpilot), is the successor of [Tinkla (Unity)](https://github.com/BogGyver/openpilot).
## Background
This project was initially meant to support StarPilot, but due to the time it took to swap between OS even with the new [`op fork`](tools/op.sh) tool, sunnypilot with its recent update [v2026.001.000](https://github.com/sunnypilot/sunnypilot/releases/tag/v2026.001.000) (2026-05-06) adding support for both comma 3X & 4 became an easy target for porting.
## Installation
### Prerequisites
- **Device:** comma 3X or comma 4
- **Harness:** [xnor harness](https://xnor.shop) 
- **Vehicle:** Tesla HW1/AP1 (Model S 2015, Model X 2016 tested). HW2 may work, untested. Pre-AP unsupported until AP1/AP2 reach feature parity with other cars.

### Install
#### comma UI
When requested for a custom install URL, use:
```
P6g9YHK6/master
```

#### SSH
Generate an SSH key (`ssh-keygen -t ed25519`), add it to GitHub, then on the device go to **Settings > Developer > SSH Keys** and enter your GitHub username.

SSH into the device (`ssh comma@<device-ip>`) and run:
```bash
cd /data && rm -rf openpilot
git clone --depth 1 --shallow-submodules --recurse-submodules -b master https://github.com/P6g9YHK6/SunnyPilot-TeslaHW1.git openpilot
cd openpilot
op setup
op build -j2 2>&1 | tee /data/build.log
sudo reboot
```
If AGNOS versions differ, `op fork <N>` updates the OS automatically before reboot. No `fork` after swap? Run `/data/forks/P6g9YHK6_SunnyPilot-TeslaHW1/tools/op.sh fork list`.


## Upstream Updates
| Upstream | Branch | Last Commit |
|----------|--------|-------------|
| [sunnypilot/sunnypilot](https://github.com/sunnypilot/sunnypilot) | `master` | `5e47de5df2` (2026-12-18) |
| [sunnypilot/opendbc](https://github.com/sunnypilot/opendbc) | `master` | `4cae2ae0` (2026-12-18) |
| [xnor-tech/openpilot](https://github.com/xnor-tech/openpilot) | `xnor-dev` | `eae878da2` (2026-04-25) |
| [xnor-tech/opendbc](https://github.com/xnor-tech/opendbc) | `master-xnor` | `78039539` (2026-04-25) |
| [xnor-tech/panda](https://github.com/xnor-tech/panda) | `master-xnor` | `56920ec6` (2026-04-11) |

Needs AGNOS 20.8-sunnypilot.1 since the 2026-12-18 sync. The device updates itself on the first boot.

## Features
### Tesla HW1
- **Steering and cruise on HW1/AP1**, through the xnor harness.
- **Cruise stalk switching:** a pull of the stalk while cruising or its side button turns steering on, pushing the stalk away turns everything off, a firm wheel turn ends steering only and cruise stays. Full MADS settings work on HW1.
- **Set speed follows the speed limit (optional):** openpilot moves the car's own cruise set speed with stalk presses once a new limit has held for 1.5 s. Needs Speed Limit Mode on Assist.
- **Follow distance dial** on the stalk picks the driving personality.
- **Blind spots from the parking sensors:** the corner and rear side sensors feed openpilot's blind spot checks, so lane changes wait for a clear side and the "Car in Blindspot" warning works.
- **Car GPS fallback:** maps and navigation use the car's own GPS when the device has no fix.

### Device
- **PitStop:** a local web UI on the device (port 80), independent from sunnylink. Settings, diagnostics and system health, offline map downloads, navigation, model management, backups, updates and a CAN API.
- **Navigation without comma prime:** set a destination from PitStop, routed from the car's position (OSRM, or Mapbox with your own token).
- **Chestnut (USB GPU):** a big driving model picked in PitStop runs on the chestnut accessory, with its status, link speed and GPU telemetry in PitStop.
- **Network streaming (optional):** stream the car's messages to Cabana or PlotJuggler on a computer without SSH.
- **`op fork`:** switch between forks from the device.

### Planned
- [ ] Feature parity with other openpilot-supported cars
- [ ] HW2/AP2 support
- [ ] Pre-AP support
- [x] Local web UI independent from SunnyLink (PitStop)
- [ ] Prototype replacement of Tesla app

<h3>GitHub Sponsor</h3>

## Other Documentation
- [commaai/openpilot wiki - Tesla](https://github.com/commaai/openpilot/wiki/Tesla): official commaai documentation on Tesla hardware compatibility, flashing, and general openpilot/Tesla usage. Useful reference for HW1/HW2 support setup and troubleshooting.
- [CARS.md](https://github.com/commaai/openpilot/blob/master/docs/CARS.md): official list of supported vehicles and their feature coverage in openpilot.
