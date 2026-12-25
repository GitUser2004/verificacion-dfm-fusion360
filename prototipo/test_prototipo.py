"""Pruebas del motor y del asesor. Sin Fusion y sin pytest:  python test_prototipo.py"""
from agente.asesor import asesorar
from agente.modelos import Modelo, Respaldo
from demo_agente import evaluar_modelo, resumen
from motor.catalogo import REGLAS
from motor.nucleo import evaluar

U = {'radio_herr_mm': 3.0, 'relacion_max': 4.0, 'radio_por_profundidad': 1 / 3}
SANA = {'radios_internos': [], 'cavidades': [], 'topologia': {'cuerpos': 1, 'vacios': 0, 'no_variedad': 0}}


def con(**cambios):
    return dict(SANA, **cambios)


def ids(res):
    return sorted((v.regla.id, v.regla.nivel) for v in res.violaciones)


def test_pieza_sana():
    assert not evaluar(SANA, REGLAS, U).violaciones


def test_radio_menor_que_la_fresa_es_violacion_y_no_aviso():
    ctx = con(radios_internos=[{'radio_mm': 1.0, 'profundidad_mm': 20}])   # tambien < 20/3
    assert ids(evaluar(ctx, REGLAS, U)) == [('radio_herramienta', 'violacion')]


def test_radio_menor_que_un_tercio_es_aviso():
    ctx = con(radios_internos=[{'radio_mm': 4.0, 'profundidad_mm': 25}])
    assert ids(evaluar(ctx, REGLAS, U)) == [('radio_recomendado', 'aviso')]


def test_relacion_de_cavidad():
    ctx = con(cavidades=[{'operacion': 'Ranura', 'profundidad_mm': 26, 'ancho_mm': 4}])
    v, = evaluar(ctx, REGLAS, U).violaciones
    assert v.regla.id == 'relacion_cavidad' and v.hallazgo.medido == 6.5


def test_topologia_bloquea_el_resto():
    ctx = con(topologia={'cuerpos': 2, 'vacios': 0, 'no_variedad': 0},
              radios_internos=[{'radio_mm': 1.0, 'profundidad_mm': 20}])
    res = evaluar(ctx, REGLAS, U)
    assert ids(res) == [('topologia', 'violacion')] and 'radio_herramienta' in res.omitidas


def test_selector_por_operacion():
    ctx = con(radios_internos=[{'radio_mm': 1.0, 'profundidad_mm': 20}],
              cavidades=[{'operacion': 'R', 'profundidad_mm': 26, 'ancho_mm': 4}])
    assert [i for i, _ in ids(evaluar(ctx, REGLAS, U, 'FilletFeature'))] == ['radio_herramienta']
    assert len(evaluar(ctx, REGLAS, U).violaciones) == 2


def test_una_regla_rota_no_detiene_a_las_demas():
    ctx = {'radios_internos': [{'radio_mm': 1.0, 'profundidad_mm': 20}],
           'topologia': {'cuerpos': 1, 'vacios': 0, 'no_variedad': 0}}   # falta 'cavidades'
    res = evaluar(ctx, REGLAS, U)
    assert [f[0] for f in res.fallos] == ['relacion_cavidad'] and len(res.violaciones) == 1


class Fijo(Modelo):
    def __init__(self, r):
        self.r = r

    def pedir(self, *a):
        if isinstance(self.r, Exception):
            raise self.r
        return self.r


CANDIDATOS = [{'parametro': 'a'}, {'parametro': 'b'}]


def test_asesor():
    assert asesorar(Fijo({'parametro': 'b', 'explicacion': 'x'}), {}, CANDIDATOS)['parametro'] == 'b'
    inventa = asesorar(Fijo({'parametro': 'zzz', 'explicacion': ''}), {}, CANDIDATOS)
    assert inventa['parametro'] == 'a' and inventa['fuente'] == 'respaldo'
    cae = asesorar(Fijo(TimeoutError('sin red')), {}, CANDIDATOS)
    assert cae['parametro'] == 'a' and 'sin red' in cae['error']
    assert asesorar(Respaldo(), {}, [])['parametro'] is None


def test_respaldo_reproduce_la_demo_08():
    # La sensibilidad sola puso al culpable primero en 15 de 18 (README, demo 08).
    assert resumen(evaluar_modelo(Respaldo()))['aciertos'] == 15


if __name__ == '__main__':
    pruebas = [n for n in list(globals()) if n.startswith('test_')]
    for n in pruebas:
        globals()[n]()
        print('ok', n)
    print(len(pruebas), 'pruebas')
