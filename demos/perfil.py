"""Perfil de máquina y herramientas: convierte perfiles/<nombre>.json en
umbrales y en comprobaciones que dependen del equipo. Se carga después de
procesos.py.

Sin perfil, las reglas son las de procesos.REGLAS. Con perfil, los umbrales
que dependen de la máquina o de la herramienta salen del archivo, y se añaden
envolvente de máquina, alcance de herramienta y alcance de mandrinado.

Limitaciones: el alcance necesario se estima con la altura de cada radio o la
profundidad de cada corte, no con la distancia desde la cara superior de la
pieza; la envolvente compara la caja alineada con los ejes y no cuenta la
sujeción ni la longitud de la herramienta.
"""

import json
import os
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # Solo para el editor; dentro de Fusion estos nombres los inyecta puente.py.
    from comun import *
    from procesos import *
    DEMOS_DIR: str

SENTIDO.update({'envolvente_de_maquina': 'max', 'alcance_herramienta': 'max',
                'alcance_mandrinado': 'max'})


def cargar_perfil(nombre):
    ruta = os.path.join(os.path.dirname(DEMOS_DIR), 'perfiles', nombre + '.json')
    with open(ruta, encoding='utf-8') as f:
        return json.load(f)


def reglas_con_perfil(proceso, perfil):
    """Umbrales del proceso con lo que fija la máquina y la herramienta."""
    r = reglas_de(proceso)
    datos = perfil[proceso]
    if proceso == 'fresado':
        menor = min(h['diametro_mm'] for h in datos['herramientas'])
        r['radio_herr_mm'] = menor / 2.0
        r['rendija_min_mm'] = menor  # por una ranura más angosta no entra ninguna fresa
    elif proceso == 'torneado':
        maquina = datos['maquina']
        r['diametro_max_mm'] = maquina['diametro_max_{}_mm'.format(datos['montaje'])]
        r['largo_max_mm'] = maquina['largo_max_mm']
        r['radio_punta_mm'] = datos['inserto']['radio_punta_mm']
        r['esbeltez_max'] = datos['esbeltez_por_sujecion'][datos['sujecion']]['violacion']
    r.update(datos.get('reglas', {}))
    return r


def _violacion(regla, detalle, medido, umbral, unidad, ubicacion, caras, nivel='violacion'):
    return {'regla': regla, 'detalle': detalle, 'medido': medido, 'umbral': umbral, 'unidad': unidad,
            'ubicacion_mm': ubicacion, 'caras': caras, 'nivel': nivel, 'sentido': SENTIDO.get(regla)}


def revisar_envolvente_fresado(cuerpo, datos):
    """¿Cabe la caja de la pieza en los recorridos, en alguna orientación recta?"""
    pieza = sorted((mm(e, 2) for e in extension_caja(cuerpo.boundingBox)), reverse=True)
    recorridos = sorted(datos['maquina']['recorridos_mm'], reverse=True)
    exceso = [(p, m) for p, m in zip(pieza, recorridos) if p > m + 1e-6]
    if not exceso:
        return []
    medido, umbral = max(exceso, key=lambda x: x[0] - x[1])
    return [_violacion('envolvente_de_maquina',
                       'la pieza {} mm no cabe en los recorridos de la {}'.format(pieza, datos['maquina']['modelo']),
                       medido, umbral, 'mm', punto_mm(cuerpo.physicalProperties.centerOfMass), [])]


def _alcance_disponible(herramientas, diametro_max):
    """Mayor alcance entre las fresas que caben en 'diametro_max'; None si ninguna cabe."""
    alcances = [h['alcance_mm'] for h in herramientas if h['diametro_mm'] <= diametro_max + 1e-6]
    return max(alcances) if alcances else None


def revisar_alcance_fresado(diseno, cuerpo, r, datos):
    """Rasgos donde cabe alguna fresa pero ninguna llega al fondo. Que no quepa
    ninguna ya lo dicen las reglas de radio interno y de rendija."""
    herramientas = datos['herramientas']
    arriba = vector_unitario(r['eje'])
    violaciones = []
    vistos = set()
    for cara in cuerpo.faces:  # radios internos paralelos a la herramienta
        info = info_cilindro(cara, arriba)
        if not info or not info['concava'] or not info['paralelo_a_herramienta'] or (info['fraccion'] or 0) > 0.6:
            continue
        radio, alto = mm(info['radio']), mm(info['altura'])
        alcance = _alcance_disponible(herramientas, 2 * radio)
        if alcance is not None and alto > alcance + 1e-6:
            violaciones.append(_violacion(
                'alcance_herramienta', 'radio R{} de {} mm de fondo'.format(radio, alto),
                alto, alcance, 'mm', punto_mm(cara.pointOnFace), [cara.tempId]))
            vistos.add(cara.tempId)
    _, cortes = revisar_cavidades_por_operacion(diseno, arriba, r)  # cavidades del historial
    for c in cortes['cavidades']:
        if 'profundidad_mm' not in c or vistos.intersection(c['caras']):
            continue
        alcance = _alcance_disponible(herramientas, c['ancho_mm'])
        if alcance is not None and c['profundidad_mm'] > alcance + 1e-6:
            cara = next((f for f in cuerpo.faces if f.tempId in c['caras']), None)
            violaciones.append(_violacion(
                'alcance_herramienta', 'corte {} de {} mm de fondo'.format(c['operacion'], c['profundidad_mm']),
                c['profundidad_mm'], alcance, 'mm', punto_mm(cara.pointOnFace) if cara else [0, 0, 0],
                c['caras']))
    return violaciones


def revisar_mandrinado(cuerpo, r, datos):
    """Agujeros coaxiales: ¿hay barra que entre y llegue al fondo?"""
    eje = vector_unitario(r['eje'])
    barras = datos['barras_mandrinar']
    violaciones = []
    vistos = set()
    for cara in cuerpo.faces:
        cilindro = adsk.core.Cylinder.cast(cara.geometry)
        if not cilindro or not cilindro.axis.isParallelTo(eje):
            continue
        o = cilindro.origin.asVector()
        t = o.dotProduct(eje)
        if ((o.x - eje.x * t) ** 2 + (o.y - eje.y * t) ** 2 + (o.z - eje.z * t) ** 2) ** 0.5 > 1e-6:
            continue  # no es coaxial con el husillo
        info = info_cilindro(cara, eje)
        if not info['concava']:
            continue
        diametro, fondo = mm(2 * info['radio']), mm(info['altura'])
        if (diametro, fondo) in vistos:
            continue
        vistos.add((diametro, fondo))
        entran = [b for b in barras if b['agujero_min_mm'] <= diametro + 1e-6]
        if not entran:
            minimo = min(b['agujero_min_mm'] for b in barras)
            violaciones.append(_violacion(
                'solo_taladrado', 'agujero D{}: no entra ninguna barra de mandrinar'.format(diametro),
                diametro, minimo, 'mm', punto_mm(cara.pointOnFace), [cara.tempId], 'info'))
            continue
        alcance = max(b['mango_mm'] * b['voladizo_diametros'] for b in entran)
        if fondo > alcance + 1e-6:
            violaciones.append(_violacion(
                'alcance_mandrinado', 'agujero D{} de {} mm: se puede taladrar, no mandrinar hasta el fondo'.format(
                    diametro, fondo), fondo, alcance, 'mm', punto_mm(cara.pointOnFace), [cara.tempId], 'aviso'))
    return violaciones


def revisar_esbeltez_aviso(violaciones, cuerpo, r, datos):
    """Segundo escalón de esbeltez (aviso), si la sujeción lo define."""
    aviso = datos['esbeltez_por_sujecion'][datos['sujecion']].get('aviso')
    if not aviso or any(v['regla'] == 'esbeltez' for v in violaciones):
        return []
    suave = [v for v in revisar_torneado(cuerpo, dict(r, esbeltez_max=aviso)) if v['regla'] == 'esbeltez']
    for v in suave:
        v.update({'regla': 'esbeltez_recomendada', 'nivel': 'aviso', 'sentido': 'max'})
    return suave


def revisar_maquina(proceso, diseno, cuerpo, r, perfil):
    """Solo las comprobaciones que dependen del equipo."""
    datos = perfil[proceso]
    if proceso == 'fresado':
        return revisar_envolvente_fresado(cuerpo, datos) + revisar_alcance_fresado(diseno, cuerpo, r, datos)
    if proceso == 'torneado':
        return revisar_mandrinado(cuerpo, r, datos)
    return []


def revisar_con_perfil(proceso, diseno, perfil):
    """revisar_proceso con los umbrales del perfil más las reglas de máquina."""
    r = reglas_con_perfil(proceso, perfil)
    violaciones = revisar_proceso(proceso, diseno, r)
    cuerpo = cuerpo_principal(diseno)
    if cuerpo:
        violaciones += revisar_maquina(proceso, diseno, cuerpo, r, perfil)
        if proceso == 'torneado':
            violaciones += revisar_esbeltez_aviso(violaciones, cuerpo, r, perfil[proceso])
    return violaciones
