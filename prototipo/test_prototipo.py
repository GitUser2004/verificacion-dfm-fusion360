"""Pruebas del motor, el extractor y el asesor. Sin Fusion y sin pytest:  python test_prototipo.py"""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace as N

from agente.asesor import asesorar
from agente.configurador import a_ajustes
from agente.configurador import EJEMPLOS, ESQUEMA, a_ajustes, configurar, numeros
from agente.modelos import LMStudio, Modelo, Respaldo
from agente.segundo_plano import EnSegundoPlano
from demo_agente import evaluar_modelo, resumen
from demo_modelos import azar
from extractor import PARED_INTERES_MM, extraer
from motor.catalogo import REGLAS, umbrales_fresado
from motor.nucleo import evaluar
from motor.umbrales import UMBRALES, comparar, con_ajustes, revisar_ajustes, tabla, texto
from pasajeros import aviso, seguir, vida

U = umbrales_fresado({'fresado': {'herramientas': [{'diametro_mm': 6.0, 'alcance_mm': 19.99}]}})
SANA = {'radios_internos': [], 'cavidades': [], 'agujeros': [], 'topologia': {'cuerpos': 1, 'vacios': 0, 'no_variedad': 0}}


def con(**cambios):
    return dict(SANA, **cambios)


def ids(res):
    return sorted((v.regla.id, v.nivel) for v in res.violaciones)


def test_pieza_sana():
    assert not evaluar(SANA, REGLAS, U).violaciones


def test_radio_menor_que_la_fresa_es_violacion_y_no_aviso():
    ctx = con(radios_internos=[{'radio_mm': 1.0, 'profundidad_mm': 20}])   # tambien < 20/3
    assert ids(evaluar(ctx, REGLAS, U)) == [('radio_herramienta', 'violacion')]


def test_radio_menor_que_un_tercio_es_aviso():
    ctx = con(radios_internos=[{'radio_mm': 4.0, 'profundidad_mm': 20}])
    assert ids(evaluar(ctx, REGLAS, U)) == [('radio_recomendado', 'aviso')]


def test_radio_justo_para_la_fresa_es_aviso():
    # Fresa de 6: cabe desde R3, pero se recomienda R4 (fresa <= 1.5 x radio) aunque la caja sea poco honda.
    def f(radio):
        return ids(evaluar(con(radios_internos=[{'radio_mm': radio, 'profundidad_mm': 5}]), REGLAS, U))
    assert f(2.9) == [('radio_herramienta', 'violacion')]
    assert f(3.0) == f(3.9) == [('radio_recomendado', 'aviso')] and f(4.0) == []


def test_radio_menor_que_un_sexto_es_violacion():
    ctx = con(radios_internos=[{'radio_mm': 4.0, 'profundidad_mm': 20}, {'radio_mm': 4.0, 'profundidad_mm': 25}])
    assert ids(evaluar(ctx, REGLAS, U)) == [('radio_limite', 'violacion'), ('radio_recomendado', 'aviso')]


def cavidad(prof, ancho):
    return ids(evaluar(con(cavidades=[{'operacion': 'R', 'profundidad_mm': prof, 'ancho_mm': ancho}]), REGLAS, U))


def test_cavidad():
    assert cavidad(19, 6) == []                                        # 3.2 y alcanza
    assert ('relacion_cavidad', 'aviso') in cavidad(26, 6)             # 4.3: solo aviso
    assert ('alcance_herramienta', 'violacion') in cavidad(25, 30)     # la fresa llega a 19.99
    r = cavidad(26, 4)                                                 # no entra ninguna fresa
    assert ('ancho_ranura', 'violacion') in r and 'alcance_herramienta' not in dict(r)


def test_con_varias_fresas_la_que_llega_puede_no_caber_en_la_esquina():
    dos = con_ajustes(U, {'fresas': [{'diametro_mm': 2, 'alcance_mm': 6}, {'diametro_mm': 6, 'alcance_mm': 20}]})
    def f(radio, fondo):
        r = {'radio_mm': radio, 'profundidad_mm': fondo}
        return [v.regla.id for v in evaluar(con(radios_internos=[r]), REGLAS, dos).violaciones if v.regla.nivel == 'violacion']
    assert f(2, 15) == ['radio_limite', 'alcance_en_radio']   # en R2 solo entra la de 2, que llega a 6
    assert f(3.5, 15) == []                                    # entra la de 6
    assert 'alcance_en_radio' not in f(4, 30)                  # ninguna llega: lo dice alcance_herramienta
    assert 'alcance_en_radio' not in f(0.5, 5)                 # ninguna cabe: lo dice radio_herramienta


def test_agujero():
    def f(prof):
        return ids(evaluar(con(agujeros=[{'diametro_mm': 3, 'profundidad_mm': prof}]), REGLAS, U))
    assert f(12) == []
    assert f(28) == [('relacion_agujero_recomendada', 'aviso')]
    assert f(31) == [('relacion_agujero', 'violacion')]


def de(u=U, **ctx):
    return ids(evaluar(con(**ctx), REGLAS, u))


def perfil_con(*fresas, recorridos=None):
    f = {'herramientas': [{'diametro_mm': d, 'alcance_mm': 100.0} for d in fresas]}
    if recorridos:
        f['maquina'] = {'recorridos_mm': recorridos}
    return umbrales_fresado({'fresado': f})


def test_diametro_minimo_de_agujero():
    def hoyo(d):
        return de(agujeros=[{'diametro_mm': d, 'profundidad_mm': 2 * d}])
    assert hoyo(2.0) == [('diametro_agujero', 'violacion')]
    assert hoyo(2.8) == [('diametro_agujero_recomendado', 'aviso')]
    assert hoyo(3.0) == []


def test_profundidad_por_diametro_de_fresa():
    def fondo(prof, *fresas):
        return de(perfil_con(*fresas), cavidades=[{'operacion': 'Caja', 'profundidad_mm': prof, 'ancho_mm': 20.0}])
    assert fondo(40.0, 6.0) == [('profundidad_fresa', 'aviso')]
    assert fondo(36.0, 6.0) == []
    assert fondo(40.0, 6.0, 12.0) == []                                   # con la de 12 son 3.3 diámetros
    assert fondo(40.0, 6.0, 25.0) == [('profundidad_fresa', 'aviso')]     # la de 25 no cabe
    # con la fresa del perfil ni siquiera llega: manda lo más grave
    assert de(cavidades=[{'operacion': 'Caja', 'profundidad_mm': 40.0, 'ancho_mm': 20.0}]) == [
        ('alcance_herramienta', 'violacion')]


def test_recorridos_de_la_maquina():
    u = perfil_con(6.0, recorridos=[762, 406, 508])

    def mide(*lados):
        res = evaluar(con(pieza_mm=list(lados)), REGLAS, u)
        assert len({v.hallazgo.donde for v in res.violaciones}) == len(res.violaciones)   # se distinguen al recalcular
        return sorted((v.regla.id, v.hallazgo.medido, v.limite) for v in res.violaciones)
    assert mide(100, 800, 500) == [('recorridos', 800, 762)]
    assert mide(500, 500, 500) == [('recorridos', 500, 406)]
    assert mide(900, 100, 600) == [('recorridos', 600, 508), ('recorridos', 900, 762)]
    assert mide(406, 762, 508) == []                                       # cabe girada
    assert de(pieza_mm=[900, 900, 900]) == []                              # sin máquina en el perfil


def test_espesor_de_pared():
    def mide(e):
        return de(paredes=[{'espesor_mm': e, 'caras': [1, 2], 'donde': [0, 0, 0]}])
    assert mide(0.4) == [('pared', 'violacion')]
    assert mide(0.6) == [('pared_recomendada', 'aviso')]
    assert mide(0.8) == []


def test_altura_de_pared():
    def mide(alto):
        return de(paredes_altas=[{'altura_mm': alto, 'espesor_mm': 2.0, 'caras': [1, 2], 'donde': [0, 0, 0]}])
    assert mide(16.0) == []
    assert mide(17.0) == [('altura_pared', 'aviso')]
    assert mide(32.0) == [('altura_pared_limite', 'violacion')]


def test_largo_de_rosca():
    def mide(largo):
        return de(roscas=[{'operacion': 'Rosca1', 'diametro_mm': 6.0, 'largo_mm': largo}])
    assert mide(6.0) == [('rosca_corta', 'violacion')]
    assert mide(10.0) == [('rosca_recomendada', 'aviso')]
    assert mide(12.0) == []


def test_lo_que_quiza_falta_terminar_es_pendiente_hasta_la_revision_final():
    viva = {'radio_mm': 0.0, 'profundidad_mm': 10}
    sin_redondear, no_cupo = (con(radios_internos=[dict(viva, sin_redondear=x)]) for x in (True, False))
    assert ids(evaluar(sin_redondear, REGLAS, U)) == [('radio_herramienta', 'pendiente')]
    assert ids(evaluar(no_cupo, REGLAS, U)) == [('radio_herramienta', 'violacion')]     # error silencioso 15
    vacio, en_componente = (con(topologia={'cuerpos': 0, 'vacios': 0, 'no_variedad': 0, 'vacio': x}) for x in (True, False))
    assert ids(evaluar(vacio, REGLAS, U)) == [('topologia', 'pendiente')]
    assert ids(evaluar(en_componente, REGLAS, U)) == [('topologia', 'violacion')]       # hay pieza y no se está revisando
    for ctx, regla in ((sin_redondear, 'radio_herramienta'), (vacio, 'topologia')):
        assert ids(evaluar(ctx, REGLAS, U, terminada=True)) == [(regla, 'violacion')]


def test_los_cuerpos_sin_unir_no_frenan_el_resto_de_la_revision():
    ctx = con(topologia={'cuerpos': 2, 'vacios': 0, 'no_variedad': 0, 'sin_unir': True},
              radios_internos=[{'radio_mm': 1.0, 'profundidad_mm': 20}])
    res = evaluar(ctx, REGLAS, U)
    assert ids(res) == [('radio_herramienta', 'violacion'), ('topologia', 'pendiente')] and not res.omitidas
    final = evaluar(ctx, REGLAS, U, terminada=True)
    assert ids(final) == [('radio_herramienta', 'violacion'), ('topologia', 'violacion')] and not final.omitidas


def test_topologia_bloquea_el_resto():
    ctx = con(topologia={'cuerpos': 2, 'vacios': 0, 'no_variedad': 0},
              radios_internos=[{'radio_mm': 1.0, 'profundidad_mm': 20}])
    res = evaluar(ctx, REGLAS, U)
    assert ids(res) == [('topologia', 'violacion')] and 'radio_herramienta' in res.omitidas


def test_selector_por_operacion():
    ctx = con(radios_internos=[{'radio_mm': 1.0, 'profundidad_mm': 20}],
              cavidades=[{'operacion': 'R', 'profundidad_mm': 26, 'ancho_mm': 4}])
    assert [i for i, _ in ids(evaluar(ctx, REGLAS, U, 'FilletFeature'))] == ['radio_herramienta']
    assert 'ancho_ranura' in dict(ids(evaluar(ctx, REGLAS, U)))


def test_una_regla_rota_no_detiene_a_las_demas():
    ctx = {'radios_internos': [{'radio_mm': 1.0, 'profundidad_mm': 20}], 'agujeros': [],
           'topologia': {'cuerpos': 1, 'vacios': 0, 'no_variedad': 0}}   # falta 'cavidades'
    res = evaluar(ctx, REGLAS, U)
    assert {f[0] for f in res.fallos} == {'ancho_ranura', 'alcance_herramienta', 'relacion_cavidad',
                                        'profundidad_fresa'} and len(res.violaciones) == 1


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


def test_un_solo_candidato_no_consulta_al_modelo():
    r = asesorar(Fijo(AssertionError('no debía consultarse')), {}, CANDIDATOS[:1])
    assert r['parametro'] == 'a' and r['fuente'] == 'motor' and 'error' not in r


def test_el_modelo_solo_desempata():
    claros = [{'parametro': 'a', 'cambio_por_1pct': 0.01}, {'parametro': 'b', 'cambio_por_1pct': -0.05}]
    r = asesorar(Fijo(AssertionError('no debía consultarse')), {}, claros)
    assert r['parametro'] == 'b' and r['fuente'] == 'motor' and 'error' not in r   # el de más efecto, no el primero
    empate = claros + [{'parametro': 'c', 'cambio_por_1pct': 0.049}]
    modelo = Fijo({'parametro': 'c'})
    assert asesorar(modelo, {}, empate)['parametro'] == 'c'
    fuera = asesorar(Fijo({'parametro': 'a'}), {}, empate)   # 'a' no estaba empatado
    assert fuera['parametro'] == 'b' and fuera['fuente'] == 'respaldo'


def test_una_recomendacion_no_queda_como_limite():
    def leer(texto, umbral):
        lectura = {'umbrales': [{'umbral': umbral, 'numero': '1/4'}], 'fresas': {'accion': 'ninguna', 'lista': []}}
        return a_ajustes(lectura, texto, U)[0]
    assert list(leer('Sugiero un radio de 1/4 del fondo', 'radio_minimo')) == ['radio_por_profundidad']
    assert list(leer('Nunca un radio menor de 1/4 del fondo', 'radio_minimo')) == ['radio_por_profundidad_limite']


def test_respaldo_reproduce_la_demo_08():
    # La sensibilidad sola puso al culpable primero en 15 de 18 (README, demo 08).
    assert resumen(evaluar_modelo(Respaldo()))['aciertos'] == 15


def cilindro(i, radio, altura, fraccion, centro, concava=True):
    return N(tempId=i, pointOnFace=(i, 0, 0), cil={'radio': radio, 'altura': altura, 'fraccion': fraccion,
             'centro': centro, 'concava': concava, 'paralelo_a_herramienta': True})


def pared(i, x):
    return N(tempId=i, pointOnFace=(x, 0, 0), cil=None,
             boundingBox=N(minPoint=N(x=x, y=1.0, z=-2.6), maxPoint=N(x=x, y=2.0, z=0.0)))


def pieza_falsa(**cambios):
    """Doble de la pieza semilla (cm): una esquina viva, un redondeo, un agujero en dos caras y una ranura."""
    arista = N(tempId=50, length=1.0, isDegenerate=False, coEdges=N(count=2))
    punta = N(tempId=51, length=0.0, isDegenerate=True, coEdges=N(count=1))
    datos = dict(isSolid=True, shells=[N(isVoid=False)], edges=[arista, punta], concaveEdges=[arista],
                 faces=[cilindro(1, .1, 1.2, .25, 'a'), cilindro(2, .15, 2.8, .5, 'b'),
                        cilindro(3, .15, 2.8, .5, 'b'), cilindro(4, 2, 3, .25, 'c', concava=False),
                        pared(5, 2.5), pared(6, 7.5)],
                 boundingBox=N(minPoint=N(x=0, y=0, z=0), maxPoint=N(x=10, y=6, z=2)))
    datos.update(cambios)
    return N(**datos)


COMUN = N(vector_unitario=tuple, mm=lambda x: round(x * 10, 4), punto_mm=list, info_cilindro=lambda f, e: f.cil,
          revisar_esquinas_vivas=lambda b, e, cfg: (
              [{'arista': 50, 'caras': [5, 6], 'ubicacion_mm': [1, 1, 1]}], {}),
          caras_de_terminacion=lambda d: ({2, 3}, False), falta_unir=lambda d, cuerpos: True,
          revisar_cavidades_por_operacion=lambda d, e, cfg, cuerpo: ([], {'cavidades': [
              {'operacion': 'Ranura', 'caras': [5, 6], 'profundidad_mm': 26.0, 'ancho_mm': 4.0},
              {'operacion': 'Taladro', 'caras': [2, 3], 'profundidad_mm': 28.0, 'ancho_mm': 3.0},
              {'operacion': 'Socavado', 'caras': [9], 'nota': 'corte lateral', 'lateral': True}]}),
          extension_caja=lambda b: [getattr(b.maxPoint, e) - getattr(b.minPoint, e) for e in 'xyz'],
          separacion_minima=lambda cuerpo, cm: {'por_tipo': {'pared': {
              'valor_mm': 0.6, 'ubicacion_mm': [1, 2, 3], 'caras': [5, 6]}}},
          paredes_verticales=lambda cuerpo, arriba: [
              {'altura_mm': 30.0, 'espesor_mm': 2.0, 'caras': [5, 6], 'donde': [0, 0, 0]}],
          roscas=lambda d, arriba: [
              {'operacion': 'Rosca1', 'diametro_mm': 6.0, 'largo_mm': 6.0, 'caras': [2], 'donde': [0, 0, 0]},
              {'operacion': 'Rosca2', 'nota': 'sin cara cilíndrica que medir'}])


def diseno(*cuerpos, en_componentes=()):
    raiz = N(bRepBodies=list(cuerpos))
    return N(rootComponent=raiz, allComponents=[raiz, N(bRepBodies=list(en_componentes))])


def test_extractor():
    ctx = extraer(diseno(N(isSolid=False), pieza_falsa()), COMUN)
    assert ctx['topologia'] == {'cuerpos': 1, 'vacios': 0, 'no_variedad': 0, 'sin_unir': False, 'vacio': False}
    assert [(r['radio_mm'], r['profundidad_mm']) for r in ctx['radios_internos']] == [(0.0, 10.0), (1.0, 12.0)]
    agujero, = ctx['agujeros']
    assert (agujero['diametro_mm'], agujero['profundidad_mm'], agujero['caras']) == (3.0, 28.0, [2, 3])
    assert [c['operacion'] for c in ctx['cavidades']] == ['Ranura']     # el taladro no se cuenta dos veces
    assert [n['operacion'] for n in ctx['no_medido']] == ['Socavado', 'Rosca2']   # lo no medido queda dicho
    assert ctx['pieza_mm'] == [100.0, 60.0, 20.0]
    assert ctx['paredes'] == [{'espesor_mm': 0.6, 'caras': [5, 6], 'donde': [1, 2, 3]}]
    assert ctx['paredes_altas'][0]['altura_mm'] == 30.0
    assert [r['operacion'] for r in ctx['roscas']] == ['Rosca1']
    assert {'pared_recomendada', 'altura_pared', 'rosca_corta'} <= set(dict(ids(evaluar(ctx, REGLAS, U))))
    res = evaluar(ctx, REGLAS, U)
    assert not res.fallos and {'radio_herramienta', 'ancho_ranura', 'relacion_agujero_recomendada'} <= set(dict(ids(res)))


def test_una_medicion_nueva_que_falla_no_tumba_la_revision():
    def roto(*a):
        raise RuntimeError('sin API')
    ctx = extraer(diseno(pieza_falsa()), N(**dict(vars(COMUN), separacion_minima=roto, roscas=roto)))
    assert [n['operacion'] for n in ctx['no_medido']] == ['Socavado', 'Espesor de pared', 'Roscas']
    assert ctx['radios_internos'] and ctx['paredes'] == [] and ctx['roscas'] == []


def test_una_esquina_viva_falta_redondearla_salvo_que_la_haya_dejado_un_redondeo():
    def sin_redondear(terminadas, fallo):   # la esquina viva de la pieza falsa está entre las caras 5 y 6
        c = N(**dict(vars(COMUN), caras_de_terminacion=lambda d: (terminadas, fallo)))
        return extraer(diseno(pieza_falsa()), c)['radios_internos'][0]['sin_redondear']
    assert sin_redondear({1, 2}, False)       # hay redondeos, pero en otro lado
    assert not sin_redondear({6, 7}, False)   # los radios no caben y se cortan entre sí: Fusion lo da por sano
    assert not sin_redondear(set(), True)     # un redondeo falló


def test_con_cuerpos_sin_unir_los_cortes_se_miden_solo_en_el_que_se_revisa():
    pedidos, primero = [], pieza_falsa()

    def cavidades(d, e, cfg, cuerpo):
        pedidos.append(cuerpo)
        return [], {'cavidades': []}
    ctx = extraer(diseno(primero, pieza_falsa()), N(**dict(vars(COMUN), revisar_cavidades_por_operacion=cavidades)))
    assert ctx['topologia']['sin_unir'] and len(pedidos) == 1 and pedidos[0] is primero


def test_la_ubicacion_no_depende_del_orden_de_las_caras():
    def donde(caras):
        c = N(**dict(vars(COMUN), revisar_cavidades_por_operacion=lambda d, e, cfg, cuerpo: ([], {'cavidades': [
            {'operacion': 'Ranura', 'caras': caras, 'profundidad_mm': 26.0, 'ancho_mm': 4.0}]})))
        return extraer(diseno(pieza_falsa()), c)['cavidades'][0]['donde']
    assert donde([5, 6]) == donde([6, 5]) == [50.0, 15.0, -13.0]


def test_extractor_topologia():
    roto = pieza_falsa(shells=[N(isVoid=False), N(isVoid=True)],
                       edges=[N(isDegenerate=False, coEdges=N(count=4))])
    ctx = extraer(diseno(roto, pieza_falsa()), N(**dict(vars(COMUN), falta_unir=lambda d, cuerpos: len(cuerpos) != 2)))
    assert ctx['topologia'] == {'cuerpos': 2, 'vacios': 1, 'no_variedad': 1, 'sin_unir': False, 'vacio': False}

    def tipo(d):
        v, = evaluar(extraer(d, COMUN), REGLAS, U).violaciones
        return v.hallazgo.extra['tipo'], v.nivel
    assert tipo(diseno()) == tipo(diseno(N(isSolid=False))) == ('vacio', 'pendiente')
    assert tipo(diseno(en_componentes=[pieza_falsa()])) == ('sin_cuerpo', 'violacion')


def dos(primero):
    """Con un solo candidato no se consulta al modelo."""
    return [{'parametro': primero}, {'parametro': 'otro'}]


class Lento(Modelo):
    """Se queda esperando hasta que la prueba lo suelta."""

    def __init__(self):
        self.empezo, self.soltar = threading.Event(), threading.Event()

    def pedir(self, sistema, pedido, esquema, ejemplos=()):
        self.empezo.set()
        assert self.soltar.wait(5)
        return {'parametro': pedido['candidatos'][0]['parametro'], 'explicacion': ''}


def test_segundo_plano_no_bloquea_y_descarta_lo_viejo():
    modelo, llego, avisos = Lento(), threading.Event(), []
    a = EnSegundoPlano(lambda v, r: (avisos.append((v, r['parametro'])), llego.set()))
    inicio = time.perf_counter()
    a.pedir(lambda: asesorar(modelo, {}, dos('viejo')))
    assert modelo.empezo.wait(5)
    a.pedir(lambda: asesorar(modelo, {}, dos('medio')))
    ultima = a.pedir(lambda: asesorar(modelo, {}, dos('nuevo')))
    assert time.perf_counter() - inicio < 1 and not avisos   # el modelo sigue ocupado y nadie esperó
    modelo.soltar.set()
    assert llego.wait(5)
    a.cerrar()
    assert avisos == [(ultima, 'nuevo')] and not a._hilo.is_alive()


def test_segundo_plano_cancelar_y_aviso_que_falla():
    modelo, llego, avisos = Lento(), threading.Event(), []

    def avisar(v, r):
        avisos.append(r['parametro'])
        if len(avisos) == 1:
            raise RuntimeError('panel cerrado')
        llego.set()
    a = EnSegundoPlano(avisar)
    a.pedir(lambda: asesorar(modelo, {}, dos('cancelado')))
    assert modelo.empezo.wait(5)
    a.cancelar()
    modelo.soltar.set()
    a.pedir(lambda: asesorar(modelo, {}, dos('x')))
    fin = time.time() + 5
    while not avisos and time.time() < fin:
        time.sleep(0.01)
    a.pedir(lambda: asesorar(modelo, {}, dos('y')))
    assert llego.wait(5)
    a.cerrar()
    assert avisos == ['x', 'y']


def leer(texto, umbrales=(), accion='ninguna', fresas=()):
    """Lo que el motor acepta cuando el modelo contesta eso para ese texto."""
    lectura = {'umbrales': [{'umbral': u, 'numero': n} for u, n in umbrales],
               'fresas': {'accion': accion, 'lista': [{'diametro': d, 'alcance': a} for d, a in fresas]}}
    return a_ajustes(lectura, texto, U)


def pares(ajustes):
    return [(f['diametro_mm'], f['alcance_mm']) for f in ajustes['fresas']]


def test_numeros_escritos_de_muchas_formas():
    def v(t):
        return [round(x * e, 4) for x, e in numeros(t)]
    assert v('una fresa pequeña') == [] and v('tres fresas: 4, 6 y 10 mm') == [4, 6, 10]
    assert v('3,5 veces') == [3.5] and v('un cuarto del fondo') == [0.25] and v('la quinta parte') == [0.2]
    assert v('cinco veces el ancho') == [5] and v('25 % del fondo') == [0.25] and v('relación 6:1') == [6]
    assert v('1 1/4 pulgadas') == [31.75] and v('media pulgada con 38 mm') == [12.7, 38]
    assert v('de 1/8, 1/4 y 1/2 pulgada, 20 mm de alcance') == [3.175, 6.35, 12.7, 20]


def test_un_umbral_inventado_no_pasa():
    # el número no está en el texto
    assert leer('Usa una fresa pequeña', accion='reemplazar', fresas=[('4', '')])[0] == {}
    ajustes, rechazos, inventados = leer('Avisa en cavidades desde 3', [('cavidad_aviso', '3'), ('agujero_limite', '8')])
    assert ajustes == {'relacion_max': 3} and not rechazos and inventados == ['agujero_limite = 8']
    # el número está, el concepto no: 5 y 12 son de agujeros, no una fresa de 5
    ajustes, _, inventados = leer('agujeros: aviso en 5, límite en 12', [('agujero_aviso', '5'), ('agujero_limite', '12')],
                                  'agregar', [('5', '')])
    assert ajustes == {'relacion_agujero_max': 5, 'relacion_agujero_limite': 12} and len(inventados) == 1


def test_fuera_de_rango_se_rechaza_y_se_explica():
    ajustes, rechazos, _ = leer('pon todas las cavidades y agujeros en 1000',
                                [('cavidad_aviso', '1000'), ('agujero_limite', '1000')])
    assert ajustes == {} and len(rechazos) == 2 and 'fuera de lo posible (1.5 a 10)' in rechazos[0]
    assert leer('fresa de 500 mm', accion='reemplazar', fresas=[('500', '')])[0] == {}


def test_fresas():
    assert pares(leer('fresa de 1/4 de pulgada, 20 mm útiles', accion='reemplazar', fresas=[('1/4', '20')])[0]) == [(6.35, 20)]
    ajustes, _, _ = leer('también una fresa de 3', accion='agregar', fresas=[('3', '')])
    assert pares(ajustes) == [(3, 9), (6, 19.99)] and ajustes['fresas'][0]['estimado']   # 3 x D, y se dice
    assert 'estimado en 3 veces' in comparar(U, ajustes)[0]['nota']
    assert pares(leer('fresas de 4 y 6 mm', accion='reemplazar', fresas=[('4', ''), ('6', '')])[0]) == [(4, 12), (6, 19.99)]
    ajustes, rechazos, _ = leer('ya no tengo la fresa de 6', accion='quitar', fresas=[('6', '')])
    assert ajustes == {} and rechazos == ['Tiene que quedar al menos una fresa']
    assert leer('sigo con la fresa de 6', accion='reemplazar', fresas=[('6', '')])[0] == {}   # nada que cambiar


def test_configurar_con_modelo_y_sin_modelo():
    r = configurar(Fijo({'umbrales': [], 'fresas': {'accion': 'reemplazar', 'lista': [
        {'diametro': '6', 'alcance': '7'}, {'diametro': '2', 'alcance': '7'}]}}), 'una fresa de 6 y otra de 2 con alcance 7', U)
    assert r['fuente'] == 'Fijo' and 'quedó en 2 fresas' in r['dudas'][0]
    def con_dudas(texto, umbrales=(), fresas=()):
        return configurar(Fijo({'umbrales': [{'umbral': u, 'numero': n} for u, n in umbrales], 'fresas': {
            'accion': 'reemplazar' if fresas else 'ninguna', 'lista': [{'diametro': d, 'alcance': ''} for d in fresas]}}),
            texto, U)['dudas']
    assert 'parece una pregunta' in con_dudas('¿Qué fresa va para un radio de 3 mm?', fresas=['3'])[0]
    assert 'quedó como límite' in con_dudas('Sugiero radios de un cuarto del fondo como mínimo', [('radio_minimo', '1/4')])[0]
    assert con_dudas('El radio tiene que ser un cuarto del fondo', [('radio_minimo', '1/4')]) == []
    assert con_dudas('¿Qué hora es?') == []   # sin cambio no hay de qué dudar
    caido = configurar(Fijo(TimeoutError('sin red')), 'fresa de 4 mm con 12 mm de alcance', U)
    assert caido['fuente'] == 'respaldo' and pares(caido['ajustes']) == [(4, 12)] and 'sin red' in caido['error']
    raro = configurar(Fijo({'otra': 'cosa'}), 'avisa si la cavidad pasa de 3', U)   # no cumple el esquema
    assert raro['fuente'] == 'respaldo' and raro['ajustes'] == {'relacion_max': 3}


def test_los_ejemplos_del_modelo_pasan_las_mismas_validaciones():
    for frase, respuesta in EJEMPLOS:
        assert set(respuesta) == set(ESQUEMA['required'])
        _, rechazos, inventados = a_ajustes(respuesta, frase, U)
        assert not rechazos and not inventados, (frase, rechazos, inventados)


def test_catalogo_de_umbrales():
    assert set(UMBRALES) < set(U)
    for clave, m in UMBRALES.items():
        assert m.minimo <= m.fuentes[0] <= m.fuentes[1] <= m.maximo and m.respaldo
        assert m.minimo <= U[clave] <= m.maximo
    assert texto('radio_por_profundidad', 1 / 3) == '1/3' and texto('relacion_max', 3.5) == '3.5'
    assert 'Las fuentes dan de 3 a 5' in comparar(U, {'relacion_max': 8})[0]['nota']
    assert not comparar(U, {'relacion_max': 5})[0]['nota']
    u = con_ajustes(U, {'fresas': [{'diametro_mm': 4, 'alcance_mm': 12}]})
    assert u['radio_herr_mm'] == 2 and U['radio_herr_mm'] == 3
    assert [f['clave'] for f in tabla(u, {'fresas'}) if f['cambiado']] == ['fresas'] and len(tabla(u)) == 16
    assert max(UMBRALES[k].maximo for k in ('pared_min_mm', 'pared_recomendada_mm')) <= PARED_INTERES_MM
    buenos, rechazos = revisar_ajustes(U, {'relacion_max': 4, 'color': 1, 'relacion_agujero_max': 0})
    assert buenos == {} and len(rechazos) == 2   # igual al vigente, desconocido y fuera de rango
    malos = {'relacion_max': 'cuatro', 'relacion_agujero_max': float('nan'), 'fresas': [{'diametro_mm': 6}]}
    assert revisar_ajustes(U, malos)[0] == {} and len(revisar_ajustes(U, malos)[1]) == 3   # archivo dañado


def servidor_falso(cargado, con_api=True):
    """Hace de LM Studio. Devuelve (servidor, pedidos recibidos)."""
    pedidos = []

    class Servidor(BaseHTTPRequestHandler):
        def contestar(self, cuerpo, estado=200):
            self.send_response(estado)
            self.end_headers()
            self.wfile.write(json.dumps(cuerpo).encode())

        def do_GET(self):
            pedidos.append((self.path, None))
            if con_api:
                self.contestar({'models': [{'key': 'm', 'loaded_instances': ['x'] if cargado else []}]})
            else:
                self.contestar({'error': 'no existe'}, 404)

        def do_POST(self):
            pedidos.append((self.path, json.loads(self.rfile.read(int(self.headers['Content-Length'])))))
            contenido = json.dumps({'parametro': 'b', 'explicacion': 'más ancho'})
            self.contestar({'choices': [{'message': {'content': contenido}}]})

        def log_message(self, *a):
            pass
    s = HTTPServer(('127.0.0.1', 0), Servidor)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s, pedidos


def test_lmstudio_contra_servidor_falso():
    for cargado, con_api, rutas in ((True, True, ['/api/v1/models', '/v1/chat/completions']),
                                    (False, True, ['/api/v1/models', '/api/v1/models/load', '/v1/chat/completions']),
                                    (False, False, ['/api/v1/models', '/v1/chat/completions'])):
        s, pedidos = servidor_falso(cargado, con_api)
        try:
            r = asesorar(LMStudio('m@{}'.format(s.server_port)), {}, CANDIDATOS)
        finally:
            s.shutdown()
            s.server_close()
        assert (r['parametro'], r['fuente']) == ('b', 'LMStudio')
        assert [ruta for ruta, _ in pedidos] == rutas
        assert pedidos[-1][1]['response_format']['type'] == 'json_schema' and pedidos[-1][1]['reasoning_effort'] == 'none'
        if not cargado and con_api:   # lo justo de memoria, y se descarga solo
            assert pedidos[1][1] == {'model': 'm', 'context_length': 4096, 'ttl_seconds': 1800}
    inicio = time.perf_counter()
    r = asesorar(LMStudio('m@{}'.format(s.server_port)), {}, CANDIDATOS)   # ya no hay nadie escuchando
    assert r['fuente'] == 'respaldo' and time.perf_counter() - inicio < 5


def test_diferencia_entre_modelos_no_es_azar():
    assert azar([1, 0, 1], [1, 0, 1]) == 1 and azar([1, 0], [0, 1]) == 1   # iguales, o se compensan
    assert azar([1] * 5, [0] * 5) == azar([0] * 5, [1] * 5) == 0.0625     # 5 a 0: todavía puede ser suerte
    assert azar([1] * 9 + [0], [0] * 9 + [1]) < 0.05


def esquina(x, radio=0.0, y=0.0):
    """El aviso que da el motor por una esquina interna en (x, y), de una caja de 18 mm de fondo."""
    ctx = con(radios_internos=[{'radio_mm': radio, 'profundidad_mm': 18, 'donde': (x, y, -9)}])
    return [aviso(v) for v in evaluar(ctx, REGLAS, U).violaciones]


def honda(centro):
    ctx = con(cavidades=[{'operacion': 'Ranura', 'profundidad_mm': 19, 'ancho_mm': 4.5, 'donde': centro}])
    return [aviso(v) for v in evaluar(ctx, REGLAS, U).violaciones if v.regla.id == 'relacion_cavidad']


def pasos_de(avisos):
    return [(a['reglas'], a['desde'], a['hasta']) for a in avisos]


def test_aviso_que_se_va_solo_y_aviso_que_queda():
    assert pasos_de(seguir([[], esquina(0), esquina(0), []])) == [(['radio_herramienta'], 1, 3)]
    assert pasos_de(seguir([[], esquina(0), esquina(0)])) == [(['radio_herramienta'], 1, None)]


def test_un_redondeo_demasiado_chico_no_es_un_aviso_que_se_fue():
    # La esquina viva pasa a R1 y después a R4: el punto se corre y cambia la regla, pero el lugar sigue mal.
    r = seguir([esquina(0), esquina(0.4, 1.0, 0.4), esquina(1.7, 4.0, 1.7), []])
    assert pasos_de(r) == [(['radio_herramienta', 'radio_recomendado'], 0, 3)]


def test_entre_dos_esquinas_cercanas_se_va_la_corregida():
    r = seguir([esquina(0) + esquina(4), esquina(4)])
    assert [(a['donde'][0], a['hasta']) for a in r] == [(0, 1), (4, None)]


def test_otra_esquina_lejos_es_otro_aviso():
    assert pasos_de(seguir([esquina(0), esquina(30)])) == [(['radio_herramienta'], 0, 1), (['radio_herramienta'], 1, None)]


def test_la_cavidad_se_reconoce_por_su_operacion_aunque_cambie_de_centro():
    assert pasos_de(seguir([honda((0, 0, 0)), honda((40, 0, 0))])) == [(['relacion_cavidad'], 0, None)]


def test_la_vida_de_un_aviso_se_cuenta_en_operaciones_y_no_en_bocetos():
    es_operacion = [False, False, True, False, True, True]   # paso 0 (vacío), boceto, extrusión, boceto, corte, redondeo
    a, b = seguir([[], [], esquina(0), esquina(0), esquina(0) + esquina(30), []])
    assert (vida(a, es_operacion), vida(b, es_operacion)) == (2, 1)
    assert vida(seguir([esquina(0)])[0], [True]) is None     # no se fue


if __name__ == '__main__':
    pruebas = [n for n in list(globals()) if n.startswith('test_')]
    for n in pruebas:
        globals()[n]()
        print('ok', n)
    print(len(pruebas), 'pruebas')
