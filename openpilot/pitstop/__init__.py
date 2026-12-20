import importlib.util
import os
import sys

# PitStop's web server is aiohttp, which the AGNOS Python doesn't have since upstream dropped it from webrtcd.
# A pure Python copy of it and its dependencies comes with the code (third_party/pitstop_deps), so nothing has
# to be installed on the device. An installed aiohttp, like the one in the laptop's .venv, still comes first.
DEPS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "third_party", "pitstop_deps")

if importlib.util.find_spec("aiohttp") is None:
  # the copy has no compiled parts, so tell each package not to look for them
  for name in ("AIOHTTP", "MULTIDICT", "YARL", "PROPCACHE", "FROZENLIST"):
    os.environ.setdefault(f"{name}_NO_EXTENSIONS", "1")
  sys.path.append(DEPS_DIR)  # after everything else, so it never replaces a package that is installed
