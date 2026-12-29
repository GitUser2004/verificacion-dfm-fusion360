"""Compara modelos con las mismas evaluaciones, sin cambiar nada más: mismas instrucciones, esquema y validaciones.

    python demo_modelos.py medir sin_modelo
    python demo_modelos.py medir lmstudio:<modelo>@<puerto>   # guarda salidas/modelos/<modelo>.json
    python demo_modelos.py medir lmstudio:<modelo>@<puerto> temperature=1.0 top_p=0.95   # con otro muestreo
    python demo_modelos.py                                    # la tabla, con lo que ya está guardado

De a un modelo por vez: la GPU es una sola. Las instrucciones se ajustaron con el Nemotron 3 Nano y las frases de
'desarrollo' y 'prueba', así que para comparar valen 'prueba_2' y 'prueba_3', que nadie usó para ajustar.
"""
import glob
import json
import math
import os
import statistics
import subprocess
import sys

from agente.configurador import configurar
from agente.modelos import crear
from demo_agente import evaluar_modelo
from demo_umbrales import AQUI, BASE, GRUPOS, cargar, medir, sin_modelo

CARPETA = os.path.join(AQUI, '..', 'salidas', 'modelos')
LIMPIOS = ('prueba_2', 'prueba_3')
REFERENCIA = 'nvidia-nemotron-3-nano-4b'


def mb_gpu():
    return int(subprocess.run(['nvidia-smi', '--query-gpu=memory.used', '--format=csv,noheader,nounits'],
                              capture_output=True, text=True, check=True).stdout.split()[0])


def descargar(modelo):
    """Libera la GPU de este modelo, y de ningún otro."""
    for m in modelo._llamar('/api/v1/models')['models']:
        for i in m['loaded_instances'] if m['key'] == modelo.modelo else ():
            modelo._llamar('/api/v1/models/unload', {'instance_id': i['id']})


def medir_modelo(nombre, opciones):
    if nombre == 'sin_modelo':
        modelo, leer, r = crear('respaldo'), sin_modelo, {}
    else:
        modelo = crear(nombre)
        modelo.opciones = opciones
        leer = lambda t: configurar(modelo, t, BASE)
        descargar(modelo)
        antes = mb_gpu()
        primera = next(medir(leer, cargar('desarrollo')))   # carga el modelo: no cuenta para la velocidad
        r = {'mb_gpu': mb_gpu() - antes, 's_primera': primera['s']}
    r['umbrales'] = {g: list(medir(leer, cargar(g))) for g in GRUPOS}
    r['eleccion'] = {orden: evaluar_modelo(modelo, orden == 'inverso') for orden in ('directo', 'inverso')}
    return r


def azar(a, b):
    """Probabilidad de una diferencia así de grande entre dos modelos iguales (McNemar exacto, frase por frase)."""
    solo_a, solo_b = sum(x and not y for x, y in zip(a, b)), sum(y and not x for x, y in zip(a, b))
    n = solo_a + solo_b
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(min(solo_a, solo_b) + 1)) / 2 ** n)


def tabla():
    datos = {os.path.basename(f)[:-5]: json.load(open(f, encoding='utf-8'))
             for f in glob.glob(os.path.join(CARPETA, '*.json'))}
    limpias = {m: [f for g in LIMPIOS for f in d['umbrales'][g]] for m, d in datos.items()}
    exactas = {m: [f['nota'] == 'exacta' for f in fs] for m, fs in limpias.items()}
    inventa = {m: [bool(f['inventados']) for f in fs] for m, fs in limpias.items()}

    def contra_el_nano(x, m):
        return '' if m == REFERENCIA or REFERENCIA not in datos else ' (p={:.2g})'.format(azar(x[m], x[REFERENCIA]))
    titulos = ['Modelo'] + ['{} ({})'.format(g, len(cargar(g))) for g in GRUPOS] + [
        'Limpias, exactas', 'Equivocadas', 'Sin protección', 'Inventa algo', 'Inválidas', 'Elige bien (directo, inverso)',
        'Explicaciones descartadas', 's por frase', 's la peor', 'GPU, MB']
    print('| ' + ' | '.join(titulos) + ' |\n|' + '---|' * len(titulos))
    for m in sorted(datos, key=lambda m: -sum(exactas[m])):
        d, fs = datos[m], limpias[m]
        elige = [[f for f in d['eleccion'][o] if len(f['candidatos']) >= 2] for o in ('directo', 'inverso')]
        s = [f['s'] for g in GRUPOS for f in d['umbrales'][g]]
        print('| ' + ' | '.join(map(str, [
            m, *(sum(f['nota'] == 'exacta' for f in d['umbrales'][g]) for g in GRUPOS),
            '{}/{}{}'.format(sum(exactas[m]), len(fs), contra_el_nano(exactas, m)),
            sum(f['nota'] == 'equivocada' for f in fs), sum(f['cruda'] == 'equivocada' for f in fs),
            '{}{}'.format(sum(inventa[m]), contra_el_nano(inventa, m)), sum(f['fuente'] == 'respaldo' for f in fs),
            ', '.join('{}/{}'.format(sum(f['elegido'] == f['culpable'] for f in e), len(e)) for e in elige),
            sum(bool(f.get('descartada')) for o in d['eleccion'].values() for f in o),
            '{:.2f}'.format(statistics.median(s)), '{:.1f}'.format(max(s)), d.get('mb_gpu', '-')])) + ' |')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if sys.argv[1:2] == ['medir']:
        nombre, opciones = sys.argv[2], sys.argv[3:]
        r = medir_modelo(nombre, {k: json.loads(v) for k, v in (o.split('=') for o in opciones)})
        os.makedirs(CARPETA, exist_ok=True)
        archivo = '_'.join([nombre.partition(':')[2].partition('@')[0].replace('/', '_') or nombre] + opciones)
        with open(os.path.join(CARPETA, archivo + '.json'), 'w', encoding='utf-8') as f:
            json.dump(r, f, ensure_ascii=False, indent=1)
        if nombre != 'sin_modelo':   # después de guardar: si esto falla no se pierde la medición
            descargar(crear(nombre))
    tabla()
