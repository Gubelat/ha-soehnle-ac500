"""Constants for the Soehnle Airfresh Clean Connect 500."""

from homeassistant.const import Platform

DOMAIN = "soehnle_ac500"
VERSION = "0.1.7"

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.FAN,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]

UUID_WRITE = "0000ef01-0000-1000-8000-00805f9b34fb"
UUID_LIVE = "0000ef02-0000-1000-8000-00805f9b34fb"
UUID_ACK = "0000ef03-0000-1000-8000-00805f9b34fb"

# Timing, in seconds
FIRST_FRAME_TIMEOUT = 6.0  # the purifier reports about twice a second
QUICK_CONFIRM_TIMEOUT = 1.5  # for a command on a connection already used
CONNECT_TIMEOUTS = (8.0, 8.0, 20.0)  # a try that hangs is given up and repeated
SETTLE_DELAY = 0.5  # between hanging up and connecting again
REAPPEAR_TIMEOUT = 10.0  # it takes a moment to advertise again after hanging up
CONFIRM_TIMEOUT = 2.5  # a command shows up in the status within a second
FRESH_STATUS = 2.0  # a status this recent tells whether a command is needed
HELLO_INTERVAL = 5.0  # it hangs up about 13 s after the last hello
DEAD_AFTER = 30.0  # silence after which the link is rebuilt
STABLE_SESSION = 60.0  # a session this long resets the back-off
RETRY_DELAYS = (5.0, 15.0, 30.0, 60.0, 300.0)
NOT_VISIBLE_DELAY = 30.0
PAIR_TIMEOUT = 45.0
PAIR_INTERVAL = 2.0
UNAVAILABLE_AFTER = 900.0  # last known state is kept this long
