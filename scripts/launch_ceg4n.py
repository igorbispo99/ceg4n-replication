"""Run the authors' CLI with explicit RNG seed; no algorithm replacement."""
import runpy
from ceg4n.constants import set_seed
set_seed(7777)
runpy.run_module('ceg4n', run_name='__main__')
