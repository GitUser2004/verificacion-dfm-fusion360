"""Reglas de fresado de 3 ejes: los 13 límites de docs/validacion_reglas.md y la topología.

Cada medición lee el contexto; ninguna importa Fusion. Forma del contexto
(lo arma extractor.py desde Fusion, o los tests):

  radios_internos: [{radio_mm, profundidad_mm, caras, donde, sin_redondear}]   (esquina viva = radio 0)
  cavidades:       [{operacion, profundidad_mm, ancho_mm, caras, donde}]
  agujeros:        [{diametro_mm, profundidad_mm, caras, donde}]
  topologia:       {cuerpos, vacios, no_variedad, sin_unir, vacio}
  pieza_mm:        [x, y, z] de la caja que la envuelve
  paredes:         [{espesor_mm, caras, donde}]                               (la más delgada)
  paredes_altas:   [{altura_mm, espesor_mm, caras, donde}]                    (verticales planas)
  roscas:          [{operacion, diametro_mm, largo_mm, caras, donde}]         (interiores)

'sin_redondear', 'sin_unir' y 'vacio' separan lo que quizá solo falta terminar de lo que ya está mal: un redondeo
que no cupo, un corte que partió la pieza, un sólido donde no se revisa. Si faltan, se supone lo segundo.

Umbrales y fuentes: docs/validacion_reglas.md, sección 3. Donde las fuentes difieren
hay dos niveles: aviso (recomendado) y violación (límite).
"""
from .nucleo import Hallazgo, Regla


SIN_TERMINAR = ('vacio', 'cuerpos_sin_unir')


def topologia(ctx):
    t = ctx['topologia']
    malos = {'vacio' if t.get('vacio') else 'sin_cuerpo': int(t['cuerpos'] == 0),
             'cuerpos_sin_unir' if t.get('sin_unir') else 'cuerpos_de_mas': t['cuerpos'] - 1,
             'vacios_internos': t['vacios'], 'aristas_no_variedad': t['no_variedad']}
    return [Hallazgo(n, extra={'tipo': tipo}, sin_terminar=tipo in SIN_TERMINAR) for tipo, n in malos.items() if n > 0]


def radios_internos(ctx):
    return [Hallazgo(r['radio_mm'], r.get('caras', ()), r.get('donde'),
                     {'profundidad_mm': r['profundidad_mm']}, r.get('sin_redondear', False))
            for r in ctx['radios_internos']]


def cavidades(ctx):
    return [Hallazgo(c['profundidad_mm'] / c['ancho_mm'], c.get('caras', ()), c.get('donde'),
                     {'operacion': c['operacion'], 'profundidad_mm': c['profundidad_mm'],
                      'ancho_mm': c['ancho_mm']}) for c in ctx['cavidades']]


def anchos(ctx):
    return [Hallazgo(c['ancho_mm'], c.get('caras', ()), c.get('donde'), {'operacion': c['operacion']})
            for c in ctx['cavidades']]


def fondos(ctx):
    return [Hallazgo(c['profundidad_mm'], c.get('caras', ()), c.get('donde'),
                     {'operacion': c['operacion'], 'ancho_mm': c['ancho_mm']}) for c in ctx['cavidades']]


def fondos_en_radio(ctx):
    return [Hallazgo(r['profundidad_mm'], r.get('caras', ()), r.get('donde'), {'radio_mm': r['radio_mm']})
            for r in ctx['radios_internos'] if r['radio_mm'] > 0]


def agujeros(ctx):
    return [Hallazgo(a['profundidad_mm'] / a['diametro_mm'], a.get('caras', ()), a.get('donde'),
                     {'diametro_mm': a['diametro_mm'], 'profundidad_mm': a['profundidad_mm']})
            for a in ctx['agujeros']]


def diametros(ctx):
    return [Hallazgo(a['diametro_mm'], a.get('caras', ()), a.get('donde'), {'profundidad_mm': a['profundidad_mm']})
            for a in ctx['agujeros']]


def paredes(ctx):
    return [Hallazgo(p['espesor_mm'], p.get('caras', ()), p.get('donde')) for p in ctx.get('paredes', ())]


def paredes_altas(ctx):
    return [Hallazgo(p['altura_mm'] / p['espesor_mm'], p.get('caras', ()), p.get('donde'),
                     {'altura_mm': p['altura_mm'], 'espesor_mm': p['espesor_mm']})
            for p in ctx.get('paredes_altas', ())]


def roscas(ctx):
    return [Hallazgo(r['largo_mm'] / r['diametro_mm'], r.get('caras', ()), r.get('donde'),
                     {'operacion': r['operacion'], 'diametro_mm': r['diametro_mm'], 'largo_mm': r['largo_mm']})
            for r in ctx.get('roscas', ())]


def lados(ctx):
    """Los lados de la pieza, de mayor a menor: así se prueba en cualquier orientación recta.
    'donde' no es un lugar, es la marca que distingue las tres medidas al recalcular."""
    return [Hallazgo(lado, donde=(0, 0, 100 * i), extra={'orden': i})
            for i, lado in enumerate(sorted(ctx.get('pieza_mm') or (), reverse=True))]


def recorrido(p, h):
    """Sin máquina en el perfil no hay límite."""
    return sorted(p['recorridos_mm'], reverse=True)[h.extra['orden']] if p.get('recorridos_mm') else float('inf')


def profundidad_por_fresa(p, h):
    """Con la fresa más gruesa que cabe en la cavidad. Si no cabe ninguna, ya lo dice ancho_ranura."""
    cabe = max((f['diametro_mm'] for f in p['fresas'] if f['diametro_mm'] <= h.extra['ancho_mm'] + 1e-6),
               default=float('inf'))
    return p['profundidad_por_fresa_max'] * cabe


def _alcance(p, diametro):
    """Mayor alcance entre las fresas que caben en ese diámetro; infinito si no cabe ninguna."""
    return max((f['alcance_mm'] for f in p['fresas'] if f['diametro_mm'] <= diametro + 1e-6), default=float('inf'))


def alcance(p, h):
    """Si no cabe ninguna, ya lo dice ancho_ranura."""
    return _alcance(p, h.extra['ancho_mm'])


def alcance_en_radio(p, h):
    """Con varias fresas, la que llega al fondo puede no caber en la esquina. Si ninguna llega, ya lo dice
    alcance_herramienta; si ninguna cabe, radio_herramienta."""
    return _alcance(p, 2 * h.extra['radio_mm']) if h.medido <= _alcance(p, float('inf')) else float('inf')


# shortcut: lista corta de operaciones por regla; ampliarla al medir qué operaciones cambian cada medida.
RADIO = frozenset({'FilletFeature', 'ExtrudeFeature'})
CORTE = frozenset({'ExtrudeFeature'})
TALADRO = frozenset({'HoleFeature', 'ExtrudeFeature'})
PARED = frozenset({'ExtrudeFeature', 'HoleFeature', 'ShellFeature'})
ROSCA = frozenset({'ThreadFeature', 'HoleFeature'})

REGLAS = [
    Regla('topologia', topologia, lambda p, h: 0, 'max', 'violacion', 'aconsejar',
          unidad='defectos', bloquea=True),
    Regla('radio_herramienta', radios_internos, lambda p, h: p['radio_herr_mm'],
          'min', 'violacion', 'corregir', 'mm', RADIO),
    Regla('radio_limite', radios_internos,
          lambda p, h: h.extra['profundidad_mm'] * p['radio_por_profundidad_limite'],
          'min', 'violacion', 'corregir', 'mm', RADIO),
    Regla('radio_recomendado', radios_internos,
          lambda p, h: max(h.extra['profundidad_mm'] * p['radio_por_profundidad'],
                           2 * p['radio_herr_mm'] / p['fresa_por_radio_max']),
          'min', 'aviso', 'corregir', 'mm', RADIO),
    Regla('ancho_ranura', anchos, lambda p, h: 2 * p['radio_herr_mm'],
          'min', 'violacion', 'elegir', 'mm', CORTE),
    Regla('alcance_herramienta', fondos, alcance, 'max', 'violacion', 'elegir', 'mm', CORTE),
    Regla('alcance_en_radio', fondos_en_radio, alcance_en_radio, 'max', 'violacion', 'corregir', 'mm', RADIO),
    Regla('relacion_cavidad', cavidades, lambda p, h: p['relacion_max'],
          'max', 'aviso', 'elegir', 'prof/ancho', CORTE),
    Regla('relacion_agujero', agujeros, lambda p, h: p['relacion_agujero_limite'],
          'max', 'violacion', 'elegir', 'prof/diám', TALADRO),
    Regla('relacion_agujero_recomendada', agujeros, lambda p, h: p['relacion_agujero_max'],
          'max', 'aviso', 'elegir', 'prof/diám', TALADRO),
    Regla('profundidad_fresa', fondos, profundidad_por_fresa, 'max', 'aviso', 'elegir', 'mm', CORTE),
    Regla('diametro_agujero', diametros, lambda p, h: p['agujero_diametro_min_mm'],
          'min', 'violacion', 'elegir', 'mm', TALADRO),
    Regla('diametro_agujero_recomendado', diametros, lambda p, h: p['agujero_diametro_recomendado_mm'],
          'min', 'aviso', 'elegir', 'mm', TALADRO),
    Regla('pared', paredes, lambda p, h: p['pared_min_mm'], 'min', 'violacion', 'elegir', 'mm', PARED),
    Regla('pared_recomendada', paredes, lambda p, h: p['pared_recomendada_mm'],
          'min', 'aviso', 'elegir', 'mm', PARED),
    Regla('altura_pared', paredes_altas, lambda p, h: p['altura_pared_max'],
          'max', 'aviso', 'elegir', 'alto/espesor', PARED),
    Regla('altura_pared_limite', paredes_altas, lambda p, h: p['altura_pared_limite'],
          'max', 'violacion', 'elegir', 'alto/espesor', PARED),
    Regla('rosca_corta', roscas, lambda p, h: p['rosca_min'], 'min', 'violacion', 'elegir', 'largo/diám', ROSCA),
    Regla('rosca_recomendada', roscas, lambda p, h: p['rosca_recomendada'],
          'min', 'aviso', 'elegir', 'largo/diám', ROSCA),
    Regla('recorridos', lados, recorrido, 'max', 'violacion', 'elegir', 'mm'),
]


def umbrales_fresado(perfil):
    """Umbrales de un perfiles/*.json ya cargado: lo del equipo sale del perfil, las proporciones de aquí."""
    f = perfil['fresado']
    u = {'fresas': f['herramientas'],
         'radio_herr_mm': min(h['diametro_mm'] for h in f['herramientas']) / 2.0,
         'relacion_max': 4.0,
         'radio_por_profundidad': 1 / 3, 'radio_por_profundidad_limite': 1 / 6, 'fresa_por_radio_max': 1.5,
         'relacion_agujero_max': 4.0, 'relacion_agujero_limite': 10.0,
         'profundidad_por_fresa_max': 6.0,
         'agujero_diametro_min_mm': 2.5, 'agujero_diametro_recomendado_mm': 3.0,
         'pared_min_mm': 0.5, 'pared_recomendada_mm': 0.8,
         'altura_pared_max': 8.0, 'altura_pared_limite': 15.0,
         'rosca_min': 1.5, 'rosca_recomendada': 2.0,
         'recorridos_mm': f.get('maquina', {}).get('recorridos_mm')}
    u.update(f.get('reglas', {}))
    return u
