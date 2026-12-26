#!/system/bin/sh
# v6m: adbd watchdog. Started by init service zz_adb_watchdog at boot_completed.
# Self-heals adbd if it is stopped/killed without property transition.
LOG=/data/local/tmp/zz_adb_watchdog.log
while true; do
  st="$(getprop init.svc.adbd)"
  if [ "$st" != "running" ] && [ "$st" != "restarting" ]; then
    echo "$(date '+%m-%d %H:%M:%S') adbd=$st -> recover" >> "$LOG"
    setprop persist.sys.usb.config adb
    if [ "$(getprop sys.usb.config)" != "adb" ]; then
      setprop sys.usb.config adb
    else
      start adbd
    fi
    sleep 2
    if [ "$(getprop init.svc.adbd)" != "running" ]; then
      setprop sys.usb.config none
      sleep 1
      setprop sys.usb.config adb
      start adbd
    fi
  fi
  sleep 10
done
