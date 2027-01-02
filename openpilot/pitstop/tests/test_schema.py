import re
import unittest

from openpilot.pitstop.schema import generate_openapi_schema
from openpilot.pitstop.server import PitStopServer


class TestSchema(unittest.TestCase):
  def test_every_api_route_is_documented(self):
    # the routes only, without __init__ starting the server's threads; the onroad warning middleware reads
    # params only while answering a request, so a placeholder is enough here
    server = object.__new__(PitStopServer)
    server.params = None  # ty: ignore[invalid-assignment]
    app = PitStopServer.build_app(server)
    paths = generate_openapi_schema()["paths"]
    missing = []
    for route in app.router.routes():
      path = route.resource.canonical if route.resource else ""
      if route.method == "HEAD" or not path.startswith("/api"):
        continue
      path = re.sub(r"\{(\w+)(:[^}]*)?\}", r"{\1}", path)
      if route.method.lower() not in paths.get(path, {}):
        missing.append(f"{route.method} {path}")
    self.assertEqual([], missing)


if __name__ == "__main__":
  unittest.main()
