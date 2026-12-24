import unittest

from opendbc.car.structs import car
from openpilot.common.params import Params
from openpilot.system.manager.process_config import managed_processes


class TestProcessConditions(unittest.TestCase):
  # the manager calls every should_run on its first loop; one that raises takes the whole manager down
  def test_every_should_run_works(self):
    params = Params()
    for started in (False, True):
      for proc in managed_processes.values():
        with self.subTest(proc=proc.name, started=started):
          proc.should_run(started, params, car.CarParams())


if __name__ == "__main__":
  unittest.main()
