"""
Driver monitoring finds the side of the steering wheel with the cabin camera, and a passenger can make it pick the wrong one
(drive 00001433 on 2026-12-30). Then it watches the passenger, and the driving model expects traffic on the other side.
Some cars say which side it is (Tesla HW1, GTW_carConfig). Then the camera has no say. Any other car works as before.
"""


class CarWheelSide:
  def __init__(self, params):
    self.params = params
    self.right = None  # not known yet, kept for the whole drive once it is

  def update(self, DM, body) -> None:
    if body.configValid:
      self.right = bool(body.rightHandDrive)
    if self.right is None:
      return

    if DM.wheel_on_right_default != self.right:
      DM.wheel_on_right_default = self.right
      self.params.put_bool("IsRhdDetected", self.right)  # the next drive starts on the right side too
    DM.wheelpos_offsetter.reset()  # without camera samples, driver monitoring uses its default
