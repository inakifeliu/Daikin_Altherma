"""Constants for the Daikin Altherma LAN integration."""

from datetime import timedelta

DOMAIN = "daikin_altherma_lan"
DEFAULT_SCAN_INTERVAL = timedelta(seconds=30)
CONF_SCAN_INTERVAL = "scan_interval"

# Function labels reported by the adapter for each MNAE unit
FUNC_ADAPTER = "function/Adapter"
FUNC_SPACE_HEATING = "function/SpaceHeating"
FUNC_DHW = "function/DomesticHotWaterTank"

WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
