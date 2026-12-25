"""Reglas de fresado de 3 ejes: topología, radio interno y relación de cavidad.

Cada medición lee el contexto; ninguna importa Fusion. Forma del contexto
(lo arma un extractor desde Fusion, o los tests):

  radios_internos: [{radio_mm, profundidad_mm, caras, donde}]   (esquina viva = radio 0)
  cavidades:       [{operacion, profundidad_mm, ancho_mm, caras, donde}]
  topologia:       {cuerpos, vacios, no_variedad}

Umbrales y fuentes: procesos.REGLAS en demos/ y docs/justificacion_reglas.md.
"""
from .nucleo import Hallazgo, Regla


def topologia(ctx):
    t = ctx['topologia']
    malos = {'cuerpos_de_mas': t['cuerpos'] - 1, 'vacios_internos': t['vacios'],
             'aristas_no_variedad': t['no_variedad']}
    return [Hallazgo(n, extra={'tipo': tipo}) for tipo, n in malos.items() if n > 0]


def radios_internos(ctx):
    return [Hallazgo(r['radio_mm'], r.get('caras', ()), r.get('donde'),
                     {'profundidad_mm': r['profundidad_mm']}) for r in ctx['radios_internos']]


def cavidades(ctx):
    return [Hallazgo(c['profundidad_mm'] / c['ancho_mm'], c.get('caras', ()), c.get('donde'),
                     {'operacion': c['operacion'], 'profundidad_mm': c['profundidad_mm'],
                      'ancho_mm': c['ancho_mm']}) for c in ctx['cavidades']]


# shortcut: lista corta de operaciones por regla; ampliarla al medir qué operaciones cambian cada medida.
RADIO = frozenset({'FilletFeature', 'ExtrudeFeature'})

REGLAS = [
    Regla('topologia', topologia, lambda p, h: 0, 'max', 'violacion', 'aconsejar',
          unidad='defectos', bloquea=True),
    Regla('radio_herramienta', radios_internos, lambda p, h: p['radio_herr_mm'],
          'min', 'violacion', 'corregir', 'mm', RADIO),
    Regla('radio_recomendado', radios_internos,
          lambda p, h: h.extra['profundidad_mm'] * p['radio_por_profundidad'],
          'min', 'aviso', 'corregir', 'mm', RADIO),
    Regla('relacion_cavidad', cavidades, lambda p, h: p['relacion_max'],
          'max', 'violacion', 'elegir', 'prof/ancho', frozenset({'ExtrudeFeature'})),
]


def umbrales_fresado(perfil):
    """Umbrales de un perfiles/*.json ya cargado (misma lógica que reglas_con_perfil de demos/perfil.py)."""
    f = perfil['fresado']
    u = {'radio_herr_mm': min(h['diametro_mm'] for h in f['herramientas']) / 2.0,
         'relacion_max': 4.0, 'radio_por_profundidad': 1.0 / 3.0}   # Hubs
    u.update(f.get('reglas', {}))
    return u
