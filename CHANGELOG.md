# Changelog

## 1.0.1

- Retry switching AOD every second instead of every 2 seconds (still at most 60 seconds), matching the boot wait.

## 1.0

- First release: true always-on display on the Edge 70 Pro outside India.
- Own overlay, built from scratch by `build.py` (no Motorola files redistributed).
- AOD switched on at the first boot after installing; Magisk **Action** button turns it on or off.
- Status log per boot, shown by the **Action** button.
- Install-time checks: Edge 70 Pro (`merc`), Motorola's true AOD overlay present in the firmware, not Indian firmware.
- Boot-time checks: overlay loaded, framework flag reads `true`. Respects disabling or removing the module during boot. Boot wait bounded to 180 seconds.
