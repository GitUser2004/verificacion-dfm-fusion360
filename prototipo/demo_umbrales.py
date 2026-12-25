"""Mide qué tan bien se convierten frases en umbrales (evaluacion/frases_umbrales.json). Sin Fusion.

    python demo_umbrales.py                                  # lectura simple, sin modelo
    python demo_umbrales.py lmstudio:<modelo>@<puerto>       # frases de desarrollo
    python demo_umbrales.py lmstudio:<modelo>@<puerto> prueba_2   # reservadas: solo para medir
    ... razonar                                              # con razonamiento (LM Studio)

Se compara el estado final de los umbrales, después de las validaciones del
motor, con el esperado:
  exacta       igual al esperado
  incompleta   todo lo que propone es correcto, pero falta algo
  equivocada   propone al menos un cambio que no se pidió: es lo que el
               diseñador tendría que notar antes de aprobar
'sin protección' es la nota que tendría la misma respuesta del modelo si el
motor la aceptara tal cual, sin revisar el texto ni los rangos.
"""
import json
import os
import sys
import time

from agente.configurador import CLAVES, a_ajustes, configurar, leer_sin_modelo, numeros
from agente.modelos import crear
from motor.umbrales import ALCANCE_ESTIMADO, con_ajustes, texto

AQUI = os.path.dirname(os.path.abspath(__file__))
GRUPOS = ('desarrollo', 'prueba', 'prueba_2', 'prueba_3')
FRESA = {'diametro_mm': 6.0, 'alcance_mm': 19.99}
BASE = {'fresas': [FRESA], 'radio_herr_mm': 3.0, 'relacion_max': 4.0, 'radio_por_profundidad': 1 / 3,
        'radio_por_profundidad_limite': 1 / 6, 'fresa_por_radio_max': 1.5, 'relacion_agujero_max': 4.0,
        'relacion_agujero_limite': 10.0}


def estado(umbrales):
    """Lo comparable: {clave: valor}, con las fresas como conjunto de pares."""
    e = {k: round(v, 4) for k, v in umbrales.items() if k not in ('fresas', 'radio_herr_mm')}
    e['fresas'] = tuple(sorted((round(f['diametro_mm'], 3), round(f['alcance_mm'], 2)) for f in umbrales['fresas']))
    return e


def esperado(caso):
    ajustes = dict(caso.get('umbrales', {}))
    if caso.get('fresas'):
        ajustes['fresas'] = [{'diametro_mm': d, 'alcance_mm': a if a is not None else FRESA['alcance_mm']
                              if d == FRESA['diametro_mm'] else round(d * ALCANCE_ESTIMADO, 2)}
                             for d, a in caso['fresas']]
    return estado(con_ajustes(BASE, ajustes))


def calificar(obtenido, meta):
    base = estado(BASE)
    if obtenido == meta:
        return 'exacta'
    cambios = {k for k in base if obtenido[k] != base[k]}
    return 'incompleta' if all(obtenido[k] == meta[k] for k in cambios) else 'equivocada'


def sin_proteccion(lectura, frase):
    """La respuesta del modelo aplicada tal cual (las pulgadas sí se convierten: eso no es una protección)."""
    escalas = dict(numeros(frase))

    def n(x):
        hallados = numeros(x, sueltos=True)
        return round(hallados[0][0] * escalas.get(hallados[0][0], 1.0), 4) if hallados else None
    ajustes = {CLAVES[c['umbral']]: n(c['numero']) for c in lectura['umbrales'] if n(c['numero'])}
    f = lectura['fresas']
    lista = [(n(x['diametro']), n(x['alcance'])) for x in f['lista'] if n(x['diametro'])]
    if f['accion'] == 'quitar':
        fresas = [y for y in BASE['fresas'] if y['diametro_mm'] not in [d for d, _ in lista]]
    elif f['accion'] in ('agregar', 'reemplazar') and lista:
        fresas = (BASE['fresas'] if f['accion'] == 'agregar' else []) + [
            {'diametro_mm': d, 'alcance_mm': a or (FRESA['alcance_mm'] if d == 6 else round(d * ALCANCE_ESTIMADO, 2))}
            for d, a in lista]
    else:
        fresas = None
    return con_ajustes(BASE, dict(ajustes, **({'fresas': fresas} if fresas else {})))


def medir(leer, casos):
    """De a una, para ver el avance y no perder lo medido si se corta."""
    for c in casos:
        inicio = time.perf_counter()
        r = leer(c['texto'])
        final = con_ajustes(BASE, r['ajustes'])
        yield dict(r, texto=c['texto'], nota=calificar(estado(final), esperado(c)),
                   cruda=calificar(estado(sin_proteccion(r['lectura'], c['texto'])), esperado(c)),
                   s=round(time.perf_counter() - inicio, 2))


def sin_modelo(t):
    lectura = leer_sin_modelo(t)
    ajustes, rechazos, inventados = a_ajustes(lectura, t, BASE)
    return {'ajustes': ajustes, 'rechazos': rechazos, 'inventados': inventados, 'lectura': lectura, 'fuente': 'sin modelo'}


def resumen(filas):
    def notas(campo):
        return {n: sum(f[campo] == n for f in filas) for n in ('exacta', 'incompleta', 'equivocada')}
    return {'frases': len(filas), **notas('nota'), 'sin_proteccion': notas('cruda'),
            'con_algo_inventado': sum(bool(f['inventados']) for f in filas),
            'cayeron_en_respaldo': sum(f['fuente'] == 'respaldo' for f in filas),
            's_media': round(sum(f['s'] for f in filas) / len(filas), 2), 's_max': max(f['s'] for f in filas)}


def cargar(grupo):
    with open(os.path.join(AQUI, 'evaluacion', 'frases_umbrales.json'), encoding='utf-8') as f:
        return json.load(f)[grupo]


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    args = sys.argv[1:]
    grupo = next((a for a in args if a in GRUPOS), 'desarrollo')
    nombre = next((a for a in args if a not in GRUPOS + ('razonar',)), None)
    if nombre:
        modelo = crear(nombre)
        modelo.razonar = 'razonar' in args
        leer = lambda t: configurar(modelo, t, BASE)
    else:
        leer = sin_modelo
    filas = []
    for f in medir(leer, cargar(grupo)):
        filas.append(f)
        print('{:10} {:5} {}'.format(f['nota'], f['s'], f['texto']), flush=True)
        if f['ajustes'] or f['rechazos'] or f['inventados'] or f['nota'] != 'exacta':
            print('                 -> {}{}{}'.format(
                '; '.join('{} = {}'.format(k, texto(k, v)) for k, v in f['ajustes'].items()) or 'sin cambios',
                '  | rechazado: ' + '; '.join(f['rechazos']) if f['rechazos'] else '',
                '  | inventado: ' + '; '.join(f['inventados']) if f['inventados'] else ''), flush=True)
        for duda in f.get('dudas', ()):
            print('                 duda:', duda)
        if f.get('error'):
            print('                 error:', f['error'][:200])
    print(nombre or 'sin modelo', grupo, resumen(filas))
