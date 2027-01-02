"""
Routing with OpenStreetMap (OSRM) for devices without comma prime, in the shape navd reads from Mapbox.

OSRM puts each maneuver at the start of its step, Mapbox puts the banner for the coming maneuver on the step
that leads to it, so each step gets its banner from the next step's maneuver.
"""
OSRM_HOST = "https://routing.openstreetmap.de/routed-car"

ORDINALS = {1: "1st", 2: "2nd", 3: "3rd"}


def osrm_params(bearing: float | None) -> dict[str, str]:
  params = {'geometries': 'geojson', 'overview': 'full', 'steps': 'true', 'alternatives': 'false'}
  if bearing is not None:
    params['bearings'] = f"{(bearing + 360) % 360:.0f},90;"
  return params


def maneuver_text(step: dict) -> str:
  maneuver = step['maneuver']
  kind, modifier = maneuver.get('type', ''), maneuver.get('modifier', '')
  road = step.get('name') or step.get('ref') or ''
  if kind == 'arrive':
    return "You have arrived"
  if kind in ('roundabout', 'rotary', 'roundabout turn', 'exit roundabout', 'exit rotary') and maneuver.get('exit'):
    exit_text = f"Take the {ORDINALS.get(maneuver['exit'], str(maneuver['exit']) + 'th')} exit"
    return f"{exit_text} onto {road}" if road else exit_text
  if road:
    return road
  if kind in ('off ramp', 'on ramp'):
    return f"Take the ramp {modifier}".strip()
  return (f"{kind} {modifier}" if modifier else kind).strip().capitalize()


def banner_type(kind: str) -> str:
  # Mapbox has no separate exit/turn variants of the roundabout maneuvers
  return {'roundabout turn': 'roundabout', 'exit roundabout': 'roundabout', 'exit rotary': 'rotary', 'notification': 'continue'}.get(kind, kind)


def osrm_to_mapbox(response: dict) -> dict:
  if response.get('code', 'Ok') != 'Ok' or not response.get('routes'):
    return {'routes': []}

  steps = response['routes'][0]['legs'][0]['steps']
  converted = []
  for i, step in enumerate(steps):
    banners = []
    if i + 1 < len(steps):
      upcoming = steps[i + 1]
      maneuver = upcoming['maneuver']
      banners.append({
        'distanceAlongGeometry': step['distance'],
        'primary': {'text': maneuver_text(upcoming), 'type': banner_type(maneuver.get('type', '')), 'modifier': maneuver.get('modifier', '')},
      })
    converted.append({
      'geometry': step['geometry'],
      'distance': step['distance'],
      'duration': step['duration'],
      'name': step.get('name', ''),
      'maneuver': step['maneuver'],
      'bannerInstructions': banners,
    })
  return {'routes': [{'legs': [{'steps': converted}], 'distance': response['routes'][0].get('distance', 0),
                      'duration': response['routes'][0].get('duration', 0)}]}
