# SunnyPilot-TeslaHW1

[![Last commit](https://img.shields.io/github/last-commit/P6g9YHK6/SunnyPilot-TeslaHW1/dev)](https://github.com/P6g9YHK6/SunnyPilot-TeslaHW1/commits/dev)
[![Based on sunnypilot](https://img.shields.io/badge/based%20on-sunnypilot-f5a623)](https://github.com/sunnypilot/sunnypilot)
[![Runs on comma 3X and comma 4](https://img.shields.io/badge/runs%20on-comma%203X%20%7C%20comma%204-2b2b2b)](https://comma.ai/shop)
[![Tesla Model S and X with HW1](https://img.shields.io/badge/car-Model%20S%20%2F%20X%20HW1%202014--16-5b9df8)](#good-to-know)
[![License](https://img.shields.io/github/license/P6g9YHK6/SunnyPilot-TeslaHW1)](../LICENSE)

*Sunny with a chance of Autosteer, even on a 2015 Model S.*

sunnypilot fork for the Tesla Model S and X with Autopilot HW1 (AP1), on the comma 3X and comma 4, with PitStop, a web UI on the device.

**[See it on the website](https://p6g9yhk6.github.io/SunnyPilot-TeslaHW1/)**

<p align="center">
  <img src="../graphics/hero.png" alt="PitStop's Cockpit page during a highway drive, in a browser and on a phone: speed 101 km/h with the set speed and the speed limit at 100, steering active, a lead car 42 m ahead, and the Engaged, Lat, Long, MADS and Cruise lights on" />
</p>

> [!NOTE]
> This is a fork of [sunnypilot](https://github.com/sunnypilot/sunnypilot), which is itself a fork of comma.ai's [openpilot](https://github.com/commaai/openpilot). It is not sunnypilot or openpilot, and neither project supports it: report problems here, not to them. The HW1 car support builds on [xnor-tech](https://github.com/xnor-tech/openpilot)'s work and follows on from [Tinkla (Unity)](https://github.com/BogGyver/openpilot).

> [!CAUTION]
> This is driver assistance, not self-driving, and alpha quality software for research. Keep your hands on the wheel and your eyes on the road: you are responsible for the car at all times and for following local laws. No warranty, see [License](#license).

---

## Quick start

1. Fit the [xnor harness](https://xnor.shop) for HW1 and a comma 3X or comma 4 in a Model S or X with Autopilot HW1
2. On the device's setup screen, choose **Custom Software** and enter `P6g9YHK6/master-prebuilt`, or `P6g9YHK6/master` to build it on the device ([the difference](#install))
3. Let it update its OS if it asks, then open **PitStop** from a phone on the same Wi-Fi or on the device's hotspot: `http://<device IP>/`

## Features

What this fork adds to sunnypilot.

**Tesla HW1**
- **Steering and cruise on HW1 (AP1)** through the xnor harness
- **Cruise stalk switching:** a pull of the stalk while cruising turns steering on, the side button toggles it, a firm turn of the wheel ends steering only and cruise stays. Every MADS setting works on HW1
- **Set speed follows the speed limit** (optional): openpilot moves the car's own cruise set speed with stalk presses almost as soon as a new limit shows up
- **Follow distance dial** on the stalk picks the driving personality
- **Blind spots from the parking sensors:** the corner and rear side sensors feed openpilot's blind spot checks, so lane changes wait for a clear side and the "Car in Blindspot" warning works
- **Car GPS fallback:** maps and navigation use the car's own GPS when the device has no fix

**On the device**
- **PitStop:** a web UI on the device (port 80), no account and no cloud. A live Cockpit with drive graphs, settings, the vehicle and its readiness, diagnostics and system health, offline maps, navigation, driving models, backups, updates, the hotspot and a CAN API
- **Navigation without comma prime:** set a destination in PitStop, routed from the car's position (OSRM, or Mapbox with your own token)
- **Chestnut (USB GPU):** driving models run on the chestnut accessory, with its status, link speed and GPU telemetry in PitStop
- **`op fork`:** switch between forks from the device

## Install

**From the device:** on the setup screen, choose **Custom Software** and enter one of these. Both are the same release:

| Enter | What it does |
|---|---|
| `P6g9YHK6/master-prebuilt` | Already built, so the first start is faster |
| `P6g9YHK6/master` | The source code, built on the device at the first start |

**Over SSH** (`master`, built on the device): add your GitHub SSH key under **Settings > Developer > SSH Keys**, then on the device (`ssh comma@<device IP>`):

```bash
cd /data && rm -rf openpilot
git clone --depth 1 --shallow-submodules --recurse-submodules -b master https://github.com/P6g9YHK6/SunnyPilot-TeslaHW1.git openpilot
cd openpilot
op setup
op build -j2 2>&1 | tee /data/build.log
sudo reboot
```

If the OS (AGNOS) version differs, `op fork <N>` updates it before the reboot. No `fork` command after a swap? Run `/data/forks/P6g9YHK6_SunnyPilot-TeslaHW1/tools/op.sh fork list`.

`dev` is where the work happens.

## Good to know

- **Cars:** Tesla Model S and Model X 2014-16 with Autopilot HW1 (AP1). Tested on a 2015 Model S and a 2016 Model X. HW2 may work but is untested; cars without Autopilot hardware (pre-AP) are not supported
- **Hardware:** a comma 3X or comma 4 and the [xnor harness](https://xnor.shop) for HW1
- **OS:** needs AGNOS 20.8-sunnypilot.1 since the 2026-12-18 sync with sunnypilot. The device updates itself on the first boot
- **PitStop** listens on port 80 of the device on every network it is on, with no password: use it on your own Wi-Fi or the device's hotspot, not on a shared network
- **Safety:** the car's own limits still apply, and openpilot's panda safety code checks every command sent to the car. Steering and speed control can still do the wrong thing at any moment, so stay ready to take over
- **Not upstream:** sunnypilot's and comma's docs, Discord and support are for their own software. Questions about this fork go to this repository's issues

<details>
<summary>Upstream versions this fork is synced with</summary>

| Upstream | Branch | Last commit |
|----------|--------|-------------|
| [sunnypilot/sunnypilot](https://github.com/sunnypilot/sunnypilot) | `master` | `5e47de5df2` (2026-12-18) |
| [sunnypilot/opendbc](https://github.com/sunnypilot/opendbc) | `master` | `4cae2ae0` (2026-12-18) |
| [xnor-tech/openpilot](https://github.com/xnor-tech/openpilot) | `xnor-dev` | `eae878da2` (2026-04-25) |
| [xnor-tech/opendbc](https://github.com/xnor-tech/opendbc) | `master-xnor` | `78039539` (2026-04-25) |
| [xnor-tech/panda](https://github.com/xnor-tech/panda) | `master-xnor` | `56920ec6` (2026-04-11) |

</details>

More reading: [Tesla on the openpilot wiki](https://github.com/commaai/openpilot/wiki/Tesla) (hardware, flashing and troubleshooting) and openpilot's [list of supported cars](https://github.com/commaai/openpilot/blob/master/docs/CARS.md).

## To do

- Feature parity with the other cars openpilot supports
- HW2 (AP2) support
- Pre-AP support
- A prototype replacement for the Tesla app

## Contributing

Issues and pull requests are welcome here, against `dev`, for anything about Tesla HW1 or PitStop. Open an issue first for anything bigger than a small fix, and say which car and device you have. A bug that also happens on other cars belongs to [sunnypilot](https://github.com/sunnypilot/sunnypilot/issues). Contributions are under the repository's license.

## License

MIT, as sunnypilot and openpilot: [LICENSE](../LICENSE) is openpilot's (comma.ai) and [LICENSE.md](../LICENSE.md) is sunnypilot's (SUNNYPILOT LLC), both kept as they are. This fork is built on [openpilot](https://github.com/commaai/openpilot) by comma.ai and [sunnypilot](https://github.com/sunnypilot/sunnypilot) by the sunnypilot team, with HW1 work from [xnor-tech](https://github.com/xnor-tech) and [Tinkla](https://github.com/BogGyver/openpilot). Thank you to all of them.

openpilot's license notice, as it requires:

> openpilot is released under the MIT license. Some parts of the software are released under other licenses as specified.
>
> Any user of this software shall indemnify and hold harmless Comma.ai, Inc. and its directors, officers, employees, agents, stockholders, affiliates, subcontractors and customers from and against all allegations, claims, actions, suits, demands, damages, liabilities, obligations, losses, settlements, judgments, costs and expenses (including without limitation attorneys' fees and costs) which arise out of, relate to or result from any use of this software by user.
>
> **THIS IS ALPHA QUALITY SOFTWARE FOR RESEARCH PURPOSES ONLY. THIS IS NOT A PRODUCT.
> YOU ARE RESPONSIBLE FOR COMPLYING WITH LOCAL LAWS AND REGULATIONS.
> NO WARRANTY EXPRESSED OR IMPLIED.**

sunnypilot, openpilot, comma, Tesla, Model S, Model X and Autopilot are names of their owners, used here only to say what this fork works with. This project is not affiliated with or endorsed by any of them.

<p align="center"><i>Sunny with a chance of Autosteer, and clear skies all the way home.</i></p>
