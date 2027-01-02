from typing import Any


def generate_openapi_schema(host: str = "localhost", port: int = 80, dbc=None) -> dict:
  base_url = f"http://{host}" if port == 80 else f"http://{host}:{port}"
  schema: dict[str, Any] = {
    "openapi": "3.0.3",
    "info": {
      "title": "openpilot PitStop API",
      "description": "Unified HTTP API for openpilot: device info, params, settings, backup, model management, and CAN signals.",
      "version": "1.0.0",
    },
    "servers": [{"url": base_url}],
    "tags": [
      {"name": "system", "description": "Device and service status"},
      {"name": "params", "description": "Raw parameter read/write"},
      {"name": "settings", "description": "Settings schema and capabilities"},
      {"name": "backup", "description": "Param backup and restore"},
      {"name": "models", "description": "Model download and management"},
      {"name": "signals", "description": "DBC-decoded CAN signal sending"},
      {"name": "can", "description": "Raw CAN frame sending"},
      {"name": "navigation", "description": "Point to point navigation"},
      {"name": "maps", "description": "Offline maps for mapd"},
      {"name": "vehicle", "description": "Car recognition and platform selection"},
    ],
    "paths": {
      "/api/status": {
        "get": {
          "tags": ["system"],
          "summary": "Service and car status",
          "responses": {
            "200": {
              "description": "Status",
              "content": {"application/json": {"schema": {
                "type": "object",
                "properties": {
                  "enabled": {"type": "boolean"},
                  "is_offroad": {"type": "boolean"},
                  "is_metric": {"type": "boolean"},
                  "version": {"type": "integer"},
                },
              }}},
            }
          },
        }
      },
      "/api/device": {
        "get": {
          "tags": ["system"],
          "summary": "Device information",
          "responses": {
            "200": {
              "description": "Device info",
              "content": {"application/json": {"schema": {
                "type": "object",
                "properties": {
                  "dongle_id": {"type": "string"},
                  "hardware_serial": {"type": "string"},
                  "version": {"type": "string"},
                  "branch": {"type": "string"},
                  "git_commit": {"type": "string"},
                  "git_commit_date": {"type": "string"},
                  "is_dirty": {"type": "boolean"},
                },
              }}},
            }
          },
        }
      },
      "/api/gpu": {
        "get": {
          "tags": ["system"],
          "summary": "On-SoC GPU and chestnut eGPU telemetry",
          "responses": {
            "200": {
              "description": "GPU status",
              "content": {"application/json": {"schema": {
                "type": "object",
                "properties": {
                  "present": {"type": "boolean", "description": "on-SoC (Adreno/kgsl) GPU present"},
                  "model": {"type": "string", "nullable": True, "description": "on-SoC GPU model string (kgsl gpu_model)"},
                  "status": {
                    "type": "object",
                    "properties": {
                      "present": {"type": "boolean"},
                      "active": {"type": "boolean", "nullable": True},
                      "max_mode": {"type": "boolean"},
                      "throttled": {"type": "boolean", "nullable": True, "description": "true when the kernel has capped the GPU power level " +
                                                                                  "for thermal reasons (thermal_pwrlevel > 0)"},
                      "thermal_pwrlevel": {"type": "integer", "nullable": True},
                    },
                  },
                  "clock": {
                    "type": "object",
                    "properties": {
                      "current_mhz": {"type": "integer", "nullable": True},
                      "min_mhz": {"type": "integer", "nullable": True},
                      "max_mhz": {"type": "integer", "nullable": True},
                      "governor": {"type": "string", "nullable": True},
                    },
                  },
                  "busy_percent": {"type": "integer", "nullable": True},
                  "busy": {"type": "object", "nullable": True, "properties": {"used": {"type": "integer"}, "total": {"type": "integer"}}},
                  "power": {
                    "type": "object",
                    "properties": {
                      "default_pwrlevel": {"type": "integer", "nullable": True},
                      "min_pwrlevel": {"type": "integer", "nullable": True},
                      "max_pwrlevel": {"type": "integer", "nullable": True},
                      "num_pwrlevels": {"type": "integer", "nullable": True},
                      "reset_count": {"type": "integer", "nullable": True},
                    },
                  },
                  "clocks": {"type": "array", "items": {"type": "object", "properties": {
                    "mhz": {"type": "integer"}, "time_ns": {"type": "integer"}, "pct": {"type": "number"}}}},
                  "temps_c": {"type": "array", "items": {"type": "number"}},
                  "thermal_status": {"type": "string", "nullable": True},
                  "chestnut": {
                    "type": "object", "nullable": True,
                    "description": "null if chestnut has never been detected on this device",
                    "properties": {
                      "usb": {"type": "object", "nullable": True, "properties": {
                        "present": {"type": "boolean"}, "speed_mbps": {"type": "integer"}, "slow": {"type": "boolean"},
                        "usb3_lane": {"type": "string"}, "link_error_count": {"type": "integer"}, "product": {"type": "string"},
                      }},
                      "hardware_state": {"type": "string", "description": "see openpilot.common.hardware.usb.ChestnutState"},
                      "hardware_state_label": {"type": "string"},
                      "ready": {"type": "boolean", "description": "hardware_state in CHESTNUT_USABLE_STATES"},
                      "powered": {"type": "boolean", "nullable": True},
                      "pcie_link_up": {"type": "boolean", "nullable": True},
                      "pcie_link_label": {"type": "string"},
                      "loading": {"type": "boolean", "description": "ChestnutLoading param - a fresher/more specific signal than hardware_state for mid-boot"},
                      "model_error": {"type": "boolean", "description": "true when the big model failed to load (ChestnutActive is false)"},
                      "valid": {"type": "boolean", "nullable": True, "description": "Event.valid on the last chestnutState sample; " +
                                                                              "null if no sample has ever arrived"},
                      "temp_c": {"type": "number"},
                      "memory_temp_c": {"type": "number"},
                      "temp_level": {"type": "string", "enum": ["ok", "warn", "critical"]},
                      "memory_temp_level": {"type": "string", "enum": ["ok", "warn", "critical"]},
                      "power_draw_w": {"type": "number"},
                      "power_limit_w": {"type": "number"},
                      "gpu_usage_percent": {"type": "integer"},
                      "gpu_clock_mhz": {"type": "integer"},
                      "fan_speed_rpm": {"type": "integer"},
                      "pcie_ltssm": {"type": "integer", "description": "raw LTSSM byte; pcie_link_label is the decoded/human form"},
                      "supply_voltage": {"type": "integer", "description": "mV"},
                      "supply_current": {"type": "integer", "description": "mA"},
                      "supply_fault": {"type": "boolean"},
                      "firmware": {"type": "object", "nullable": True, "description": "present only when a mismatch/flash is in progress or failed; " +
                                                                                 "includes last_error when a flash attempt failed"},
                      "alerts": {
                        "type": "array", "nullable": True,
                        "description": "currently-active Offroad_Chestnut* alert text (power/PCIe/USB/overheat/etc.), present only when non-empty",
                        "items": {"type": "object", "properties": {"key": {"type": "string"}, "text": {"type": "string"}, "severity": {"type": "integer"}}},
                      },
                    },
                  },
                },
              }}},
            }
          },
        }
      },
      "/api/params": {
        "get": {
          "tags": ["params"],
          "summary": "List all known params with metadata",
          "responses": {"200": {"description": "Param metadata map"}},
        }
      },
      "/api/params/{key}": {
        "get": {
          "tags": ["params"],
          "summary": "Get a param value",
          "parameters": [{"name": "key", "in": "path", "required": True, "schema": {"type": "string"}}],
          "responses": {
            "200": {"description": "Param value"},
            "404": {"description": "Param not found"},
          },
        },
        "post": {
          "tags": ["params"],
          "summary": "Set a param value (string)",
          "parameters": [{"name": "key", "in": "path", "required": True, "schema": {"type": "string"}}],
          "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": {
              "type": "object",
              "properties": {"value": {"type": "string"}},
              "required": ["value"],
            }}},
          },
          "responses": {"200": {"description": "OK"}, "400": {"description": "Bad request"}},
        },
      },
      "/api/params/{key}/bool": {
        "put": {
          "tags": ["params"],
          "summary": "Set a boolean param",
          "parameters": [{"name": "key", "in": "path", "required": True, "schema": {"type": "string"}}],
          "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": {
              "type": "object",
              "properties": {"value": {"type": "boolean"}},
              "required": ["value"],
            }}},
          },
          "responses": {"200": {"description": "OK"}, "400": {"description": "Bad request"}},
        }
      },
      "/api/params/{key}/int": {
        "put": {
          "tags": ["params"],
          "summary": "Set an integer param",
          "parameters": [{"name": "key", "in": "path", "required": True, "schema": {"type": "string"}}],
          "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": {
              "type": "object",
              "properties": {"value": {"type": "integer"}},
              "required": ["value"],
            }}},
          },
          "responses": {"200": {"description": "OK"}, "400": {"description": "Bad request"}},
        }
      },
      "/api/params/{key}/float": {
        "put": {
          "tags": ["params"],
          "summary": "Set a float param",
          "parameters": [{"name": "key", "in": "path", "required": True, "schema": {"type": "string"}}],
          "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": {
              "type": "object",
              "properties": {"value": {"type": "number"}},
              "required": ["value"],
            }}},
          },
          "responses": {"200": {"description": "OK"}, "400": {"description": "Bad request"}},
        }
      },
      "/api/health": {
        "get": {
          "tags": ["system"],
          "summary": "System health: detected problems, OS and checkout state, panda safety, MADS and car state",
          "responses": {"200": {"description": "Health report"}},
        },
      },
      "/api/settings/schema": {
        "get": {
          "tags": ["settings"],
          "summary": "Settings UI schema (panels, sections, items, rules)",
          "responses": {"200": {"description": "Settings schema"}, "404": {"description": "Schema not found"}},
        }
      },
      "/api/capabilities": {
        "get": {
          "tags": ["settings"],
          "summary": "Car capabilities (brand, longitudinal, steer type, etc.)",
          "responses": {"200": {"description": "Capabilities object"}},
        }
      },
      "/api/backup": {
        "get": {
          "tags": ["backup"],
          "summary": "List available backups",
          "responses": {"200": {"description": "List of backup files"}},
        }
      },
      "/api/backup/create": {
        "post": {
          "tags": ["backup"],
          "summary": "Create a new param backup",
          "responses": {"200": {"description": "Backup created"}},
        }
      },
      "/api/backup/restore": {
        "post": {
          "tags": ["backup"],
          "summary": "Restore params from a backup file",
          "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": {
              "type": "object",
              "properties": {"name": {"type": "string"}},
              "required": ["name"],
            }}},
          },
          "responses": {"200": {"description": "Restored"}, "400": {"description": "Bad request"}, "404": {"description": "Backup not found"}},
        }
      },
      "/api/models": {
        "get": {
          "tags": ["models"],
          "summary": "List available model bundles",
          "responses": {"200": {"description": "List of bundles; a chestnut-sourced bundle that's " +
                                                "currently unselectable carries an unavailableReason string"}},
        }
      },
      "/api/models/active": {
        "get": {
          "tags": ["models"],
          "summary": "Get the active model bundle",
          "responses": {"200": {"description": "Active bundle, plus activeSource ('chestnut'/'qcom', from " +
                                                "deviceState.chestnutPresent - the same VID/PID-only signal the " +
                                                "model manager daemon itself uses), chestnutHardwareState/-Label/" +
                                                "-Available when relevant (chestnutAvailable mirrors the same " +
                                                "CHESTNUT_USABLE_STATES gate used for per-bundle selectability)"}},
        }
      },
      "/api/models/{name}": {
        "delete": {
          "tags": ["models"],
          "summary": "Delete a cached model bundle's files",
          "parameters": [{"name": "name", "in": "path", "required": True, "schema": {"type": "string"}},
                         {"name": "source", "in": "query", "schema": {"type": "string", "enum": ["qcom", "chestnut"]}},
                         {"name": "ref", "in": "query", "schema": {"type": "string"},
                          "description": "Bundle ref; send it when known, names are not unique"}],
          "responses": {"200": {"description": "OK"}, "404": {"description": "Bundle not found"},
                        "409": {"description": "Refused: offroad required, or this bundle is the currently active model"}},
        }
      },
      "/api/models/select": {
        "post": {
          "tags": ["models"],
          "summary": "Trigger download of a model by index",
          "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": {
              "type": "object",
              "properties": {"index": {"type": "integer"}},
              "required": ["index"],
            }}},
          },
          "responses": {"200": {"description": "OK"}},
        }
      },
      "/api/models/select/default": {
        "post": {
          "tags": ["models"],
          "summary": "Switch to the default built-in model",
          "responses": {"200": {"description": "OK"}},
        }
      },
      "/api/models/progress": {
        "get": {
          "tags": ["models"],
          "summary": "Get current download progress",
          "responses": {"200": {"description": "Progress info, plus activeSource ('chestnut'/'qcom')"}},
        }
      },
      "/api/models/cancel": {
        "post": {
          "tags": ["models"],
          "summary": "Cancel active model download",
          "responses": {"200": {"description": "OK"}},
        }
      },
      "/api/models/refresh": {
        "post": {
          "tags": ["models"],
          "summary": "Force refresh of model list",
          "responses": {"200": {"description": "OK"}},
        }
      },
      "/api/models/cache": {
        "delete": {
          "tags": ["models"],
          "summary": "Clear downloaded model cache",
          "responses": {"200": {"description": "OK"}},
        }
      },
      "/api/models/favorites": {
        "get": {
          "tags": ["models"],
          "summary": "Get favorite model refs",
          "responses": {"200": {"description": "List of refs"}},
        },
        "post": {
          "tags": ["models"],
          "summary": "Set favorite model refs",
          "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": {
              "type": "object",
              "properties": {"refs": {"type": "array", "items": {"type": "string"}}},
              "required": ["refs"],
            }}},
          },
          "responses": {"200": {"description": "OK"}},
        },
      },
      "/api/v1/status": {
        "get": {
          "tags": ["can"],
          "summary": "CAN API status and DBC info",
          "responses": {"200": {"description": "Status object"}},
        }
      },
      "/api/v1/signals": {
        "get": {
          "tags": ["signals"],
          "summary": "List all DBC-decoded signals",
          "responses": {"200": {"description": "List of messages and signals"}},
        }
      },
      "/api/v1/signals/batch": {
        "post": {
          "tags": ["signals"],
          "summary": "Send multiple known CAN signals atomically",
          "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": {
              "type": "array",
              "items": {
                "type": "object",
                "properties": {
                  "message": {"type": "string"},
                  "bus": {"type": "integer", "default": 0},
                  "values": {"type": "object", "additionalProperties": {"type": "number"}},
                },
                "required": ["message", "values"],
              },
            }}},
          },
          "responses": {"200": {"description": "All messages sent"}, "400": {"description": "Invalid request"}},
        }
      },
      "/api/v1/can/send": {
        "post": {
          "tags": ["can"],
          "summary": "Send a raw CAN frame",
          "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": {
              "type": "object",
              "properties": {
                "address": {"type": "integer"},
                "data": {"type": "string", "description": "Hex-encoded bytes"},
                "bus": {"type": "integer", "default": 0},
              },
              "required": ["address", "data"],
            }}},
          },
          "responses": {"200": {"description": "Frame sent"}, "400": {"description": "Invalid request"}},
        }
      },
      "/api/gps": {
        "get": {
          "tags": ["system"],
          "summary": "GPS location and fix status",
          "responses": {"200": {"description": "GPS data"}},
        }
      },
      "/api/calibration": {
        "get": {
          "tags": ["system"],
          "summary": "Live calibration status (pitch/roll/yaw, percent)",
          "responses": {"200": {"description": "Calibration data"}},
        }
      },
      "/api/network": {
        "get": {
          "tags": ["system"],
          "summary": "Network type, signal strength, metered status",
          "responses": {"200": {"description": "Network info"}},
        }
      },
      "/api/network/wifi-metered": {
        "get": {
          "tags": ["system"],
          "summary": "Metered setting of the current Wi-Fi connection (unknown = detect, yes, no)",
          "responses": {"200": {"description": "{wifi: connection name or null, metered}"}},
        },
        "put": {
          "tags": ["system"],
          "summary": "Set the current Wi-Fi as metered (yes), unmetered (no) or detected (unknown), like the device's network usage",
          "requestBody": {"content": {"application/json": {"schema": {
            "type": "object", "properties": {"value": {"type": "string", "enum": ["unknown", "yes", "no"]}}}}}},
          "responses": {"200": {"description": "The new setting"}, "400": {"description": "Bad value"}, "409": {"description": "Not on Wi-Fi"}},
        },
      },
      "/api/network/hotspot": {
        "get": {
          "tags": ["system"],
          "summary": "The device's own hotspot: on or off, SSID, password, gateway, clients, and whether a Tesla's internet check is answered",
          "responses": {"200": {"description": "{exists, active, ssid, password, gateway, subnet, default_gateway, clients, tesla_online, pending}"}},
        },
        "put": {
          "tags": ["system"],
          "summary": " ".join((
            "Turn the hotspot on or off, change its password or gateway IP (any unicast IPv4, its /24 is the hotspot's),",
            "or the Tesla keep-online answer. Bringing the hotspot up drops the device's Wi-Fi, so that runs after the reply",
          )),
          "requestBody": {"content": {"application/json": {"schema": {"type": "object", "properties": {
            "active": {"type": "boolean"}, "password": {"type": "string", "minLength": 8, "maxLength": 63},
            "gateway": {"type": "string", "example": "100.100.0.1"}, "tesla_online": {"type": "boolean"}}}}}},
          "responses": {"200": {"description": "The hotspot, with pending = starting, stopping, restarting or null"},
                        "400": {"description": "Bad value"}, "409": {"description": "Onroad"}},
        },
      },
      "/api/sunnylink": {
        "get": {
          "tags": ["system"],
          "summary": "Sunnylink connection status and registration info",
          "responses": {"200": {"description": "Sunnylink status"}},
        }
      },
      "/api/storage": {
        "get": {
          "tags": ["system"],
          "summary": "Disk usage breakdown per directory",
          "responses": {"200": {"description": "Storage usage"}},
        }
      },
      "/openapi.json": {
        "get": {
          "tags": ["system"],
          "summary": "This OpenAPI specification",
          "responses": {"200": {"description": "OpenAPI spec"}},
        }
      },
    },
  }

  place = {"type": "object", "required": ["latitude", "longitude"], "properties": {
    "latitude": {"type": "number", "minimum": -90, "maximum": 90}, "longitude": {"type": "number", "minimum": -180, "maximum": 180},
    "name": {"type": "string"}, "address": {"type": "string"}}}
  place_body = {"required": True, "content": {"application/json": {"schema": place}}}
  schema["paths"].update({
    "/api/nav/status": {"get": {"tags": ["navigation"], "summary": "Destination, position, next maneuver, route and saved places",
                                "responses": {"200": {"description": "Navigation state"}}}},
    "/api/nav/destination": {
      "post": {"tags": ["navigation"], "summary": "Navigate to a place (what athena's setNavDestination does)", "requestBody": place_body,
               "responses": {"200": {"description": "Destination set"}, "400": {"description": "Invalid coordinates"}}},
      "delete": {"tags": ["navigation"], "summary": "Stop navigating", "responses": {"200": {"description": "Destination cleared"}}},
    },
    "/api/nav/search": {"get": {"tags": ["navigation"], "summary": "Search offline map streets (online=1: OpenStreetMap), or parse coordinates / a map link",
                                "parameters": [{"name": "q", "in": "query", "required": True, "schema": {"type": "string"}}],
                                "responses": {"200": {"description": "Results"}, "503": {"description": "Search unavailable"}}}},
  })

  # the rest of the API, briefly: (method, path, tag, summary)
  brief = [
    ("get", "/api/telemetry", "system", "Ignition, car, speed and device health"),
    ("get", "/api/diag", "system", "Live diagnostics snapshot (503 until the first sample)"),
    ("get", "/api/speeds", "system", "Speeds, cruise, lead and plan (503 until the first sample)"),
    ("get", "/api/cockpit", "system", "Driving state for the cockpit view (503 until the first sample)"),
    ("get", "/api/cockpit/live", "system", "Cockpit instruments and the current drive's samples (?drive=&since=, ?max=)"),
    ("get", "/api/ws", "system", "WebSocket for live pages: send {watch: {id, path, ms}} for any JSON GET, get {id, status, data} on each change"),
    ("get", "/api/cockpit/camera/{name}", "system", "Newest road, wide or driver camera frame as a JPEG (?size=small|full; 503 while the cameras are off)"),
    ("get", "/api/update", "system", "Update status: branch, versions, last check"),
    ("post", "/api/update/check", "system", "Ask the updater to check now"),
    ("post", "/api/system/reboot", "system", "Reboot the device"),
    ("post", "/api/system/restart", "system", "Restart openpilot (offroad only)"),
    ("post", "/api/system/restart-pitstop", "system", "Restart PitStop"),
    ("get", "/api/logs", "system", "Log lines; query: source, search, process, level, limit"),
    ("get", "/api/logs/errors", "system", "The last crash log"),
    ("get", "/api/settings/favorites", "settings", "Favorite setting keys"),
    ("post", "/api/settings/favorites", "settings", "Replace the favorite setting keys"),
    ("delete", "/api/backup/{name}", "backup", "Delete a backup"),
    ("post", "/api/backup/{name}/label", "backup", "Set a backup's label"),
    ("get", "/api/backup/download/{name}", "backup", "Download a backup file"),
    ("post", "/api/backup/upload", "backup", "Upload a backup (multipart field 'file')"),
    ("post", "/api/v1/signals/{name}", "signals", "Send a DBC message by name (one entry per message below once the DBC is loaded)"),
    ("get", "/api/osm/status", "maps", "Offline map download state"),
    ("get", "/api/osm/countries", "maps", "Countries available for offline maps"),
    ("get", "/api/osm/states", "maps", "States of a country available for offline maps"),
    ("post", "/api/osm/select", "maps", "Choose the offline map region"),
    ("post", "/api/osm/download", "maps", "Download the selected offline maps"),
    ("post", "/api/osm/delete", "maps", "Delete the offline maps"),
    ("put", "/api/nav/places/{slot}", "navigation", "Save home or work"),
    ("delete", "/api/nav/places/{slot}", "navigation", "Clear home or work"),
    ("post", "/api/nav/favorites", "navigation", "Add a favorite place"),
    ("delete", "/api/nav/favorites", "navigation", "Remove a favorite place"),
    ("delete", "/api/nav/recents", "navigation", "Clear recent destinations"),
    ("post", "/api/nav/token", "navigation", "Save the Mapbox token"),
    ("post", "/api/nav/routing", "navigation", "Choose who routes (routing) and the online map pictures (online_map: outside, always, never)"),
    ("post", "/api/nav/token/test", "navigation", "Test a Mapbox token"),
    ("get", "/api/tesla/status", "navigation", "Tesla link: account, car, the car's trip, send progress"),
    ("post", "/api/tesla/link", "navigation", "Tesla sign in (action start, finish, token), choose a car (select), settings"),
    ("delete", "/api/tesla/link", "navigation", "Sign out of Tesla and forget the tokens"),
    ("get", "/api/tesla/cars", "navigation", "Cars on the linked Tesla account"),
    ("post", "/api/tesla/destination", "navigation", "Send a place to the car's navigation (wakes it unless wake is false)"),
    ("post", "/api/tesla/import", "navigation", "Navigate to the destination set on the car, once"),
    ("get", "/api/themes", "system", "Installed themes (included and the user's), the one opening at /, whether ffmpeg is there"),
    ("get", "/api/themes/{id}", "system", "One theme: manifest, media and voice clips as URLs per state and event, subtitles, unmapped clips"),
    ("post", "/api/themes/upload", "system", "Install a theme from a zip (multipart field file, ?id= to name it); replaces one with the same name"),
    ("delete", "/api/themes/{id}", "system", "Delete a theme the user installed (included themes stay)"),
    ("post", "/api/themes/{id}/default", "system", "Open this client theme at / ({on: true}), or PitStop again ({on: false})"),
    ("post", "/api/themes/{id}/convert", "system", "Convert wav/flac to ogg and mov/mkv/avi to webm with ffmpeg (parked only)"),
    ("post", "/api/themes/reload", "system", "Read the themes folder again"),
    ("get", "/api/map/coverage", "maps", "Downloaded map squares and their versions; with lat/lon, whether it is covered and its country"),
    ("get", "/api/map/roads", "maps", "Roads of one map square (tile=<lat>_<lon>, level=0..2), gzipped"),
    ("get", "/api/vehicle", "vehicle", "Detected car and the selected platform"),
    ("get", "/api/vehicle/platforms", "vehicle", "Selectable car platforms"),
    ("post", "/api/vehicle/select", "vehicle", "Force a car platform"),
    ("delete", "/api/vehicle/select", "vehicle", "Go back to fingerprinting"),
    ("get", "/api/vehicle/fingerprint_diagnostics", "vehicle", "Why the car was or was not recognized"),
    ("get", "/api/vehicle/ignition_diagnostics", "vehicle", "How ignition is detected"),
    ("get", "/api/settings/values", "settings", "Settings values (stored or default), keys=a,b,c"),
    ("get", "/api/settings/defaults", "settings", "Settings defaults (off for a toggle without one), keys=a,b,c"),
    ("get", "/api/vehicle/overview", "vehicle", "The car, its capabilities and live drive-side checks"),
    ("get", "/api/vehicle/body", "vehicle", "Readouts from the car (climate, pedals, brake, sensors, ride height, GPS) and Auto Height"),
  ]
  for method, path, tag, summary in brief:
    schema["paths"].setdefault(path, {})[method] = {"tags": [tag], "summary": summary, "responses": {"200": {"description": "OK"}}}

  if dbc is not None:
    paths: dict[str, Any] = schema["paths"]
    for msg in dbc.msgs.values():
      path = f"/api/v1/signals/{msg.name}"
      sig_props: dict[str, dict[str, Any]] = {}
      for sig in msg.sigs.values():
        sig_type = "number"
        if sig.type != 0 or not sig.is_signed:
          sig_type = "integer"
        sig_props[sig.name] = {
          "type": sig_type,
          "description": f"bit {sig.start_bit}, size {sig.size}, factor {sig.factor}, offset {sig.offset}",
        }
        if sig.factor != 0:
          sig_props[sig.name]["minimum"] = (0 - sig.offset) / sig.factor
          sig_props[sig.name]["maximum"] = ((1 << sig.size) - 1 - sig.offset) / sig.factor if sig.size < 64 else 0

      paths[path] = {
        "post": {
          "summary": f"Send {msg.name} (0x{msg.address:X})",
          "tags": ["signals"],
          "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": {
              "type": "object",
              "properties": {
                "bus": {"type": "integer", "default": 0},
                "values": {
                  "type": "object",
                  "properties": sig_props,
                  "required": [],
                },
              },
              "required": ["values"],
            }}},
          },
          "responses": {
            "200": {"description": f"Sent {msg.name}"},
            "400": {"description": "Invalid signal values"},
            "503": {"description": "Car not connected or DBC not loaded"},
          },
        }
      }

  return schema
