"""Roda a suíte inteira; sai com código diferente de zero se algo falhar."""
import os
import sys
import unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
os.chdir(AQUI)
sys.path.insert(0, AQUI)
r = unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.discover("tests"))
print("CI OK" if r.wasSuccessful() else "CI FALHOU")
sys.exit(0 if r.wasSuccessful() else 1)
