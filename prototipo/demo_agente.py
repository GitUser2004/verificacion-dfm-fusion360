"""Evalúa un modelo contra los 18 errores guardados de la demo 08 (sin Fusion).

    python demo_agente.py                      # respaldo: sin modelo, el primer candidato
    python demo_agente.py ollama               # qwen3.5:4b local
    python demo_agente.py ollama:qwen3.5:2b
    python demo_agente.py lmstudio:<identificador del modelo cargado>
    python demo_agente.py haiku

A cada caso se le da la violación y los parámetros candidatos; el culpable
(el parámetro que se cambió para inyectar el error) no se le dice. Lo que
importa es el segundo número: los casos con 2 o más candidatos, donde hay
algo que elegir.
"""
import json
import os
import sys

from agente.asesor import asesorar
from agente.modelos import Haiku, LMStudio, Ollama, Respaldo

RUTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'salidas', '08_procesos.json')


def casos():
    with open(RUTA, encoding='utf-8') as f:
        piezas = json.load(f)['result']['piezas']
    for pz in piezas:
        for i in pz['inyecciones']:
            yield {'pieza': pz['pieza'], 'proceso': pz['proceso'], 'culpable': i['parametro'],
                   'violacion': {'regla': i['regla_esperada'], 'que_pasa': i['significado'],
                                 'medidas': sorted(set(i['violaciones_nuevas']))},
                   'candidatos': [{'parametro': c['parametro'], 'cambio_por_1pct': c.get('cambio_por_1pct')}
                                  for c in i['por_sensibilidad']['con_efecto']]}


def evaluar_modelo(modelo):
    filas = []
    for c in casos():
        r = asesorar(modelo, c['violacion'], c['candidatos'])
        filas.append(dict(c, elegido=r['parametro'], fuente=r['fuente'], error=r.get('error')))
    return filas


def resumen(filas):
    con_eleccion = [f for f in filas if len(f['candidatos']) >= 2]
    ok = lambda fs: sum(f['elegido'] == f['culpable'] for f in fs)
    return {'casos': len(filas), 'aciertos': ok(filas),
            'con_eleccion': len(con_eleccion), 'aciertos_con_eleccion': ok(con_eleccion),
            'cayeron_en_respaldo': sum(f['fuente'] == 'respaldo' for f in filas)}


def crear(nombre):
    clase, _, arg = nombre.partition(':')
    return {'respaldo': Respaldo, 'ollama': Ollama, 'lmstudio': LMStudio, 'haiku': Haiku}[clase](*([arg] if arg else []))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    nombre = sys.argv[1] if len(sys.argv) > 1 else 'respaldo'
    filas = evaluar_modelo(crear(nombre))
    for f in filas:
        marca = 'ok ' if f['elegido'] == f['culpable'] else 'MAL'
        print('{} {:15} {:30} culpable={:12} elegido={:12} candidatos={}'.format(
            marca, f['pieza'], f['violacion']['regla'], f['culpable'], f['elegido'],
            [c['parametro'] for c in f['candidatos']]))
        if f['error']:
            print('     respaldo por:', f['error'])
    print(nombre, resumen(filas))
