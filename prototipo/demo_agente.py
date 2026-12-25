"""Evalúa un modelo contra los 18 errores guardados de la demo 08 (sin Fusion).

    python demo_agente.py                      # respaldo: sin modelo, el primer candidato
    python demo_agente.py ollama               # qwen3.5:4b local
    python demo_agente.py ollama:qwen3.5:2b
    python demo_agente.py lmstudio:<modelo cargado>[@puerto]
    python demo_agente.py lmstudio:<modelo> inverso   # candidatos al revés: ¿entiende o elige el primero?
    python demo_agente.py haiku

A cada caso se le da la violación y los parámetros candidatos; el culpable
(el parámetro que se cambió para inyectar el error) no se le dice. Lo que
importa es el segundo número: los casos con 2 o más candidatos, donde hay
algo que elegir.
"""
import json
import os
import re
import sys
import time

from agente.asesor import asesorar
from agente.modelos import crear

RUTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'salidas', '08_procesos.json')


def accion(medidas, regla, cambio):
    """Lo que en Fusion mide el motor: hacia dónde hay que mover el parámetro."""
    medido, umbral = map(float, re.match(re.escape(regla) + r' \(([\d.]+) vs ([\d.]+)',
                                         next(m for m in medidas if m.startswith(regla + ' ('))).groups())
    return None if not cambio else 'aumentar' if (cambio > 0) == (medido < umbral) else 'reducir'


def casos():
    with open(RUTA, encoding='utf-8') as f:
        piezas = json.load(f)['result']['piezas']
    for pz in piezas:
        for i in pz['inyecciones']:
            yield {'pieza': pz['pieza'], 'proceso': pz['proceso'], 'culpable': i['parametro'],
                   'violacion': {'regla': i['regla_esperada'], 'que_pasa': i['significado'],
                                 'medidas': sorted(set(i['violaciones_nuevas']))},
                   'candidatos': [{'parametro': c['parametro'],
                                   'accion': accion(i['violaciones_nuevas'], i['regla_esperada'], c.get('cambio_por_1pct')),
                                   'cambio_por_1pct': c.get('cambio_por_1pct')}
                                  for c in i['por_sensibilidad']['con_efecto']]}


def evaluar_modelo(modelo, invertir=False):
    filas = []
    for c in casos():
        if invertir:
            c['candidatos'].reverse()
        inicio = time.perf_counter()
        r = asesorar(modelo, c['violacion'], c['candidatos'])
        filas.append(dict(c, elegido=r['parametro'], fuente=r['fuente'], error=r.get('error'),
                          explicacion=r['explicacion'], descartada=r.get('descartada'), s=round(time.perf_counter() - inicio, 2)))
    return filas


def resumen(filas):
    con_eleccion = [f for f in filas if len(f['candidatos']) >= 2]
    ok = lambda fs: sum(f['elegido'] == f['culpable'] for f in fs)
    return {'casos': len(filas), 'aciertos': ok(filas),
            'con_eleccion': len(con_eleccion), 'aciertos_con_eleccion': ok(con_eleccion),
            'cayeron_en_respaldo': sum(f['fuente'] == 'respaldo' for f in filas),
            'explicaciones_descartadas': sum(bool(f['descartada']) for f in filas),
            's_media': round(sum(f['s'] for f in filas) / len(filas), 2), 's_max': max(f['s'] for f in filas)}


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    nombre = sys.argv[1] if len(sys.argv) > 1 else 'respaldo'
    filas = evaluar_modelo(crear(nombre), 'inverso' in sys.argv[2:])
    for f in filas:
        marca = 'ok ' if f['elegido'] == f['culpable'] else 'MAL'
        print('{} {:15} {:30} culpable={:12} elegido={:12} candidatos={}'.format(
            marca, f['pieza'], f['violacion']['regla'], f['culpable'], f['elegido'],
            [c['parametro'] for c in f['candidatos']]))
        if f['explicacion']:
            print('     {} s: {}'.format(f['s'], f['explicacion']))
        if f['descartada']:
            print('     DESCARTADA por el motor:', f['descartada'])
        if f['error']:
            print('     respaldo por:', f['error'])
    print(nombre, resumen(filas))
