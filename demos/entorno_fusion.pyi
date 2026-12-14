"""Solo para el editor (Zed / basedpyright): este archivo nunca se ejecuta.

Dentro de Fusion, puente.py hace exec() de comun.py, procesos.py, piezas.py
y la demo en el MISMO espacio de nombres, y antes define os, DEMOS_DIR y
ARGS. Por eso las demos usan V, P, VAL, adsk, nuevo_diseno_parametrico...
sin importarlos. Este stub declara ese mismo espacio de nombres para que el
analizador sepa de dónde sale cada nombre y siga avisando si alguno está mal
escrito.
"""
import os as os
from typing import Any

from comun import *
from procesos import *
from perfil import *
from piezas import *
from vistas import *

DEMOS_DIR: str
ARGS: dict[str, Any]
