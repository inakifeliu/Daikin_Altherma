"""Constants for the Daikin Altherma LAN integration."""

from datetime import timedelta

DOMAIN = "daikin_altherma_lan"
DEFAULT_SCAN_INTERVAL = timedelta(seconds=30)
CONF_SCAN_INTERVAL = "scan_interval"
CONF_NOTIFY_TARGETS = "notify_targets"
CONF_NOTIFY_RESOLVED = "notify_resolved"
CONF_NOTIFY_WARNINGS = "notify_warnings"
CONF_NOTIFY_OFFLINE = "notify_offline"

# Function labels reported by the adapter for each MNAE unit
FUNC_ADAPTER = "function/Adapter"
FUNC_SPACE_HEATING = "function/SpaceHeating"
FUNC_DHW = "function/DomesticHotWaterTank"

WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
