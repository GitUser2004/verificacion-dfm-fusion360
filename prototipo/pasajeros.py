"""Avisos pasajeros: los que salen mientras se modela y se van solos al seguir modelando. Python puro.

Recibe lo que el verificador mostró tras cada paso del historial y sigue cada lugar de la pieza. Pasajero es el
lugar que deja de tener aviso. Si una esquina viva pasa a tener un redondeo demasiado chico, el aviso cambia de
texto, pero no se fue: el problema sigue ahí. La medición en Fusion está en demos/21_avisos_pasajeros.py.
"""
import math

CERCA_MM = 5.0   # de la esquina viva al redondeo que la reemplaza hay 0.41 x R: alcanza hasta R12


def aviso(v):
    """Una violación del motor, con lo que hace falta para reconocerla en el paso siguiente."""
    h = v.hallazgo
    return {'regla': v.regla.id, 'nivel': v.regla.nivel, 'medido': round(h.medido, 3), 'umbral': round(v.limite, 3),
            'medida': v.regla.medir.__name__, 'clave': h.extra.get('operacion') or h.extra.get('tipo'), 'donde': h.donde}


def _distancia(a, b):
    """En mm, vista desde la herramienta; infinita si no pueden ser el mismo lugar."""
    if (a['medida'], a['clave']) != (b['medida'], b['clave']):
        return math.inf
    if a['clave']:   # cavidades y topología: por operación o tipo, porque su centro sí puede moverse
        return 0.0
    return math.dist(a['donde'][:2], b['donde'][:2])   # shortcut: herramienta en +Z, como el perfil


def seguir(pasos):
    """pasos: los avisos que había tras cada paso. Devuelve cada lugar con el paso en que sale ('desde'), en el que
    ya no tiene aviso ('hasta', None si queda al final) y las reglas por las que pasó."""
    todos, vivos = [], []
    for n, avisos in enumerate(pasos):
        pareja, tomados = {}, set()
        # del par más cercano al más lejano: así una esquina no toma el lugar de su vecina
        for d, i, j in sorted((_distancia(v, a), i, j) for i, v in enumerate(vivos) for j, a in enumerate(avisos)):
            if d <= CERCA_MM and i not in pareja and j not in tomados:
                pareja[i] = avisos[j]
                tomados.add(j)
        siguen = []
        for i, v in enumerate(vivos):
            if i not in pareja:
                v['hasta'] = n
                continue
            v.update(donde=pareja[i]['donde'])
            if pareja[i]['regla'] != v['reglas'][-1]:
                v['reglas'].append(pareja[i]['regla'])
            siguen.append(v)
        nuevos = [dict(a, reglas=[a['regla']], desde=n, hasta=None) for j, a in enumerate(avisos) if j not in tomados]
        todos += nuevos
        vivos = siguen + nuevos
    return todos


def vida(a, es_operacion):
    """Operaciones que tardó en irse (los bocetos no cuentan), con la que lo quitó. None si no se fue."""
    return None if a['hasta'] is None else sum(es_operacion[a['desde'] + 1:a['hasta'] + 1])
