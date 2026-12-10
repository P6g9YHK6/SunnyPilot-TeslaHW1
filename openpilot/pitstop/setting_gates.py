"""Server-side checks for the settings page's gates. Only the rules that protect the car or are
promised to the user: "device only", offroad-only and not-while-engaged. The rest of the rule
engine (capabilities, dependencies on other params) stays a client-side UI concern."""

GateRules = dict[str, dict]

# Only one of these may be on at a time, same as the device UI
EXCLUSIVE_DEBUG_MODES = ("JoystickDebugMode", "LongitudinalManeuverMode", "LateralManeuverMode")
QUICKBOOT_KEY = "QuickBootToggle"


def debug_modes_to_clear(key: str, enabled: bool) -> tuple[str, ...]:
  if not enabled or key not in EXCLUSIVE_DEBUG_MODES:
    return ()
  return tuple(mode for mode in EXCLUSIVE_DEBUG_MODES if mode != key)


def collect_setting_gates(schema: dict) -> GateRules:
  gates: GateRules = {}

  def add_items(items: list[dict] | None, parent_rules: list[dict]) -> None:
    for item in items or []:
      if key := item.get("key"):
        gates[key] = {"blocked": bool(item.get("blocked")), "rules": [*parent_rules, *(item.get("enablement") or [])]}
      add_items(item.get("sub_items"), parent_rules)

  def add_sub_panels(owner: dict, rules: list[dict]) -> None:
    for sub_panel in owner.get("sub_panels") or []:
      add_items(sub_panel.get("items"), rules)

  for panel in schema.get("panels") or []:
    add_items(panel.get("items"), [])
    add_sub_panels(panel, [])
    for section in panel.get("sections") or []:
      rules = section.get("enablement") or []
      add_items(section.get("items"), rules)
      add_sub_panels(section, rules)

  for vehicle in (schema.get("vehicle_settings") or {}).values():
    add_items(vehicle.get("items") if isinstance(vehicle, dict) else vehicle, [])

  return gates


def write_block_reason(gate: dict | None, offroad: bool, engaged: bool) -> str | None:
  if gate is None:
    return None
  if gate["blocked"]:
    return "can only be changed on the device itself"
  rule_types = {rule.get("type") for rule in gate["rules"]}
  if "offroad_only" in rule_types and not offroad:
    return "requires offroad mode"
  if "not_engaged" in rule_types and engaged:
    return "disengage first"
  return None
