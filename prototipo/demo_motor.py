"""Demo del motor sobre un contexto de ejemplo (sin Fusion).

    python demo_motor.py

Los números salen de los casos de las demos 05 y 12 (README del proyecto).
"""
import json
import os
import sys

from motor.catalogo import REGLAS, umbrales_fresado
from motor.nucleo import evaluar

PERFIL = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'perfiles', 'haas_referencia.json')

CONTEXTO = {
    'radios_internos': [
        {'radio_mm': 1.0, 'profundidad_mm': 20, 'caras': [11], 'donde': [10, 10, 0]},   # menor que la fresa
        {'radio_mm': 4.0, 'profundidad_mm': 25, 'caras': [12], 'donde': [60, 10, 0]},   # menor que prof/6
        {'radio_mm': 9.0, 'profundidad_mm': 25, 'caras': [13], 'donde': [60, 40, 0]},   # bien
    ],
    'cavidades': [{'operacion': 'Ranura', 'profundidad_mm': 26, 'ancho_mm': 4, 'caras': [20]}],
    'agujeros': [{'diametro_mm': 3, 'profundidad_mm': 28, 'caras': [30]}],
    'topologia': {'cuerpos': 1, 'vacios': 0, 'no_variedad': 0},
}


def mostrar(titulo, res):
    print('==', titulo)
    for v in res.violaciones:
        print('  ', v.texto())
    for regla, msg in res.fallos:
        print('   FALLO', regla, msg)
    if res.omitidas:
        print('   no corrieron:', ', '.join(res.omitidas))
    if not (res.violaciones or res.fallos):
        print('   nada')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    with open(PERFIL, encoding='utf-8') as f:
        umbrales = umbrales_fresado(json.load(f))
    print('umbrales:', umbrales)
    mostrar('pieza completa', evaluar(CONTEXTO, REGLAS, umbrales))
    mostrar('tras editar un redondeo (FilletFeature)', evaluar(CONTEXTO, REGLAS, umbrales, 'FilletFeature'))
    rota = dict(CONTEXTO, topologia={'cuerpos': 2, 'vacios': 1, 'no_variedad': 0})
    mostrar('pieza partida en dos', evaluar(rota, REGLAS, umbrales))
