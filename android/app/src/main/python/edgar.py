"""edgartools does not run on Android. server.py then takes company figures from Yahoo instead."""


def __getattr__(name):
    raise RuntimeError("SEC documents are not in the phone version yet")
