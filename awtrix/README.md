## automations
### Electricity
file: elpris-automation.yaml
icon: - electricitymeter.gif from https://awtrix.de/icons/electricitymeter
source: homeassistant - Elpris app

The electricity price graph is on your watch. I read its screen back, and it shows your icon with 12 bars beside it.

How to read it

One bar per hour: the first is the current hour, and the last is 11 hours ahead.
Height: compared with the most expensive of those 12 hours.
Green: at least 10 % below the average of the 12 hours.
Orange: in between.
Red: at least 15 % above the average.


## Source
### building
https://blueforcer.github.io/awtrix-ng/esp32-s3/tutorials/first-draw/
https://blueforcer.github.io/awtrix-ng/esp32-s3/guides/ai-prompt/
### icons
https://awtrix.


de/icons
https://developer.lametric.com/icons

## Editor, blocks and emulator
Moved to their own repo: https://github.com/gundestrup/awtrix-blocks-flow

## Notes
- [Berry app API](references/awtrix-api.md)
- [Skill for writing apps](SKILL.md)

## Upstream
- Firmware: https://github.com/Blueforcer/awtrix-ng
- Icon editor: https://github.com/piskelapp/piskel
