"""Betriebssystem-Funktionen für den Fernzugriff (Firewall, Autostart, Wachhalten) – Windows oder Linux."""
import sys

if sys.platform == "win32":
    from .winconf import (  # noqa: F401
        AUTOSTART_SUPPORTED, autostart_enabled, firewall_manual_commands, firewall_name, firewall_rule_present, keep_awake, open_firewall, set_autostart,
    )
else:
    from .linuxconf import (  # noqa: F401
        AUTOSTART_SUPPORTED, autostart_enabled, firewall_manual_commands, firewall_name, firewall_rule_present, keep_awake, open_firewall, set_autostart,
    )
