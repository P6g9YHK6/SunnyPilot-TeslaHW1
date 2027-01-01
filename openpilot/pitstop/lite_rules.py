"""The settings page's rules (static/js/settings.js evaluateRule / explainRule), in Python for PitStop Lite.

A rule list holds when every rule holds. `values` are the settings as text ("1", "0", "3", ...), `caps` the car's
capabilities, `status` has is_offroad and engaged. Keep this in step with settings.js."""

OFFROAD_REASON = "Requires offroad mode"
CAR_IDENTITY_FIELDS = ("brand", "device_type", "steer_control_type")


def _is_on(v) -> bool:
  return v is True or str(v).lower() in ("1", "true")


def _is_off(v) -> bool:
  return v is None or v is False or str(v).lower() in ("", "0", "false")


def _number(v) -> float | None:
  try:
    return float(v)
  except (TypeError, ValueError):
    return None


def evaluate_rule(rule: dict, caps: dict, values: dict, status: dict) -> bool:
  t = rule.get("type")
  if t == "offroad_only":
    return bool(status.get("is_offroad"))
  if t == "not_engaged":
    return not status.get("engaged")
  if t == "capability":
    return caps.get(rule.get("field")) == rule.get("equals")
  if t == "param":
    v, eq = values.get(rule.get("key")), rule.get("equals")
    if eq is True or eq == "true":
      return _is_on(v)
    if eq is False or eq == "false":
      return _is_off(v)
    n, m = _number(v), _number(eq)
    return n == m if n is not None and m is not None else str(v) == str(eq)
  if t == "param_compare":
    n = _number(values.get(rule.get("key")))
    if n is None:
      return False
    op, ref = rule.get("op"), rule.get("value")
    return {">": n > ref, "<": n < ref, ">=": n >= ref, "<=": n <= ref}.get(op, False)
  if t == "not":
    return not evaluate_rule(rule.get("condition") or {}, caps, values, status)
  if t == "any":
    return any(evaluate_rule(c, caps, values, status) for c in rule.get("conditions") or [])
  if t == "all":
    return all(evaluate_rule(c, caps, values, status) for c in rule.get("conditions") or [])
  return True


def evaluate_rules(rules, caps: dict, values: dict, status: dict) -> bool:
  return all(evaluate_rule(r, caps, values, status) for r in rules or [])


def has_offroad_only(rules) -> bool:
  for r in rules or []:
    if r.get("type") == "offroad_only":
      return True
    if r.get("condition") and has_offroad_only([r["condition"]]):
      return True
    if r.get("conditions") and has_offroad_only(r["conditions"]):
      return True
  return False


class Explainer:
  """Why a rule list doesn't hold, in the words the full settings page uses."""

  def __init__(self, schema: dict, titles: dict, option_labels: dict, caps: dict, values: dict, status: dict):
    self.cap_labels = schema.get("capability_labels") or {}
    self.titles, self.option_labels = titles, option_labels
    self.caps, self.values, self.status = caps, values, status

  def _setting(self, key) -> str:
    return f'"{self.titles.get(key, key)}"'

  def _value(self, key, value) -> str:
    return str(self.option_labels.get(key, {}).get(str(value), value))

  def _cap(self, field) -> str:
    return self.cap_labels.get(field, field)

  def _holds(self, rule) -> bool:
    return evaluate_rule(rule, self.caps, self.values, self.status)

  def rules(self, rules) -> str:
    for r in rules or []:
      if not self._holds(r):
        reason = self.rule(r)
        if reason:
          return reason
    return ""

  def rule(self, r) -> str:
    t = r.get("type")
    if t == "offroad_only":
      return OFFROAD_REASON
    if t == "not_engaged":
      return "Disengage first"
    if t == "capability":
      return "Not available on this car" if r.get("field") in CAR_IDENTITY_FIELDS else f"Requires {self._cap(r.get('field'))}"
    if t == "param":
      eq = r.get("equals")
      if eq is True or eq == "true":
        return f"Requires {self._setting(r['key'])} on"
      if eq is False or eq == "false":
        return f"Requires {self._setting(r['key'])} off"
      return f"Requires {self._setting(r['key'])} set to {self._value(r['key'], eq)}"
    if t == "param_compare":
      return f"Requires {self._setting(r['key'])} {r.get('op')} {self._value(r['key'], r.get('value'))}"
    if t == "not":
      return self._not(r.get("condition") or {})
    if t == "any":
      reasons = [self.rule(c) for c in r.get("conditions") or [] if not self._holds(c)]
      reasons = [x for x in reasons if x]
      return ", or ".join(x if i == 0 else x[:1].lower() + x[1:] for i, x in enumerate(reasons))
    if t == "all":
      for c in r.get("conditions") or []:
        if not self._holds(c):
          inner = self.rule(c)
          if inner:
            return inner
    return ""

  def _not(self, c) -> str:
    """Why a rule that must NOT hold fails: c holds now."""
    t = c.get("type")
    if t == "capability":
      return "Not available on this car" if c.get("field") in CAR_IDENTITY_FIELDS else f"Not available with {self._cap(c.get('field'))}"
    if t == "param":
      eq = c.get("equals")
      if eq is True or eq == "true":
        return f"Requires {self._setting(c['key'])} off"
      if eq is False or eq == "false":
        return f"Requires {self._setting(c['key'])} on"
      return f"Not available when {self._setting(c['key'])} is {self._value(c['key'], eq)}"
    if t == "param_compare":
      return f"Not available when {self._setting(c['key'])} {c.get('op')} {self._value(c['key'], c.get('value'))}"
    if t == "offroad_only":
      return "Not available while offroad"
    if t == "not":
      return self.rule(c.get("condition") or {})
    if t == "any":
      hit = next((x for x in c.get("conditions") or [] if self._holds(x)), None)
      return self._not(hit) if hit else ""
    if t == "all":
      first = (c.get("conditions") or [None])[0]
      return self._not(first) if first else ""
    return ""


def sub_panel_visible(sub: dict, caps: dict, values: dict, status: dict) -> bool:
  cond = sub.get("trigger_condition")
  if not sub.get("trigger_key") or cond is None:
    return True
  if isinstance(cond, dict):
    return evaluate_rule(cond, caps, values, status)
  return str(values.get(sub["trigger_key"])) == str(cond)
