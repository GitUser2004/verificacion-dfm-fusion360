"""Pruebas de la sesión completa, sin Fusion:  python test_sesion.py

La pieza es un doble paramétrico (una caja redondeada), pero el rastreo por
sensibilidad y la corrección son los de demos/procesos.py, sin cambios.
"""
import os
import sys
import threading
import time
from types import SimpleNamespace as N
from unittest.mock import MagicMock

for _m in ('adsk', 'adsk.core', 'adsk.fusion'):   # demos/comun.py los importa al cargarse
    sys.modules.setdefault(_m, MagicMock())

from agente.modelos import Modelo, Respaldo
from motor.catalogo import umbrales_fresado
from motor.umbrales import con_ajustes
from sesion import Verificador, cargar_comun, es_directo, redondear

DEMOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'demos')
U = umbrales_fresado({'fresado': {'herramientas': [{'diametro_mm': 6.0, 'alcance_mm': 19.99}]}})


class Parametro:
    """Como en Fusion: value en cm, expression en texto, y asignar uno cambia el otro."""

    def __init__(self, diseno, nombre, mm, comentario='', formula=None):
        self.diseno, self.name, self.comment, self.unit = diseno, nombre, comentario, 'mm'
        self.dependencyParameters = []
        self._v, self._formula = mm / 10, formula

    value = property(lambda s: s._v)

    @value.setter
    def value(self, cm):
        self._v, self._formula = cm, None
        self.diseno.recalcular()

    @property
    def expression(self):
        return self._formula or '{:.6g} mm'.format(self._v * 10)

    @expression.setter
    def expression(self, texto):
        self.value = float(texto.split()[0]) / 10


class Lista(list):
    def itemByName(self, nombre):
        return next((p for p in self if p.name == nombre), None)


class Diseno:
    """Caja redondeada. 'medidas' convierte los parámetros (mm) en contexto del motor."""

    def __init__(self, medidas, modelo=(), **parametros):
        self.medidas, self.revision, self.memoria = medidas, 0, 0
        self.cotas = [Parametro(self, n, v) for n, v in dict(modelo).items()]   # cotas de boceto u operación
        for p in self.cotas:
            p.createdBy = N(name='Redondeo1')
        self.userParameters = Lista(Parametro(self, n, v, 'comentario de ' + n) for n, v in parametros.items())
        self.parentDocument, self.timeline = N(name='Pieza'), N(markerPosition=3)
        self.unitsManager = N(formatInternalValue=lambda v, u, con: '{:.6g} {}'.format(v * 10, u))

    def recalcular(self):
        self.revision += 1

    @property
    def rootComponent(self):
        return N(bRepBodies=[N(revisionId=self.revision,
                               faces=[N(tempId=i, entityToken='cara{}'.format(i)) for i in range(4)])])

    @property
    def allParameters(self):
        return Lista(self.userParameters + self.cotas)

    def valores(self):
        return {p.name: p.value * 10 for p in self.allParameters}


def caja(v):
    radio, fondo, ancho = v['radio'], v['fondo'], v['ancho']
    return {'topologia': {'cuerpos': 1, 'vacios': 0, 'no_variedad': 0}, 'agujeros': [], 'no_medido': [],
            'radios_internos': [{'radio_mm': radio, 'profundidad_mm': fondo, 'caras': [i], 'donde': [i * 20, 0, 0]}
                                for i in range(4)],
            'cavidades': [{'operacion': 'Caja', 'profundidad_mm': fondo, 'ancho_mm': ancho, 'caras': [0, 1],
                           'donde': [0, 0, 0]}]}


class Banco:
    """Hace de add-in y de Fusion. Los ensayos son diferidos, como un comando: corren después de atender, se
    descartan (restaura valores y memoria, cambia revisionId) y entre medio saltan eventos."""

    def __init__(self, diseno, modelo=None, cerca=(), umbrales=U, **opciones):
        self.diseno, self.pintados, self.ocupado, self.hay = diseno, 0, False, threading.Event()
        self.comandos, self.interrumpir, self.entremedio = [], False, lambda: None
        c = cargar_comun(DEMOS)
        c.rastrear_por_caras = lambda d, v: {'parametros_de_usuario': list(cerca), 'cotas': [p.name for p in d.cotas]}
        c.aviso_de_fusion = lambda d: []
        c.origen_de_caras = lambda d: ({0: ['Caja', 'Redondeo'], 1: ['Redondeo'], 2: ['Redondeo'], 3: ['Redondeo']}, {})
        c.huella_del_diseno = lambda d: (tuple(d.valores().values()), d.memoria)
        self.v = Verificador(c, umbrales, modelo or Respaldo(), lambda: self.diseno, self.pintar, self.hay.set,
                             libre=lambda: not self.ocupado,
                             extraer=lambda d, c, eje: d.medidas(d.valores()),
                             ensayar=lambda *orden: self.comandos.append(orden), **opciones)
        self.hacer('revisar')

    def pintar(self, estado):
        import json
        json.dumps(estado)   # el panel lo recibe como JSON
        self.pintados += 1

    def atender(self):
        self.v.atender()
        while self.comandos:
            trabajo, al_terminar = self.comandos.pop(0)
            d = self.diseno
            antes, memoria = [(p, p._v, p._formula) for p in d.allParameters], d.memoria
            if not self.interrumpir:
                trabajo()
            self.v.quiza_cambio()   # commandTerminated del comando anterior, con valores de prueba puestos
            self.v.atender()
            for p, v, formula in antes:
                p._v, p._formula = v, formula
            d.memoria, d.revision = memoria, d.revision + 1
            self.entremedio()
            al_terminar()
            self.v.quiza_cambio()
            self.v.atender()

    def hacer(self, tarea, **datos):
        self.v.encolar(tarea, **datos)
        self.atender()

    def aconsejar(self, i=0):
        self.hacer('aconsejar', revision=self.e['revision'], i=i)

    def esperar(self, *fases):
        fin = time.time() + 5
        while time.time() < fin:
            self.atender()
            if self.e['consejo'] and self.e['consejo']['fase'] in fases:
                return self.e['consejo']
            self.hay.wait(0.05)
            self.hay.clear()
        raise AssertionError('no llegó {}: {}'.format(fases, self.e['consejo']))

    e = property(lambda s: s.v.estado)


def probar(diseno=None, **kw):
    return Banco(diseno or Diseno(caja, radio=1.0, fondo=15.0, ancho=30.0), **kw)


def test_ciclo_completo():
    b = probar()
    d = b.diseno
    item, = b.e['items']   # las cuatro esquinas iguales son una sola entrada
    assert (item['regla'], item['veces'], b.e['mensaje']) == ('radio_herramienta', 4, '4 violaciones, 0 avisos')
    assert item['operacion'] == 'Caja, Redondeo'   # de dónde sale, sin repetir
    assert b.v.tokens(b.e['revision'], 0) == ['cara0', 'cara1', 'cara2', 'cara3']
    b.aconsejar()
    c = b.esperar('propuesta')
    assert c['parametro'] == 'radio' and c['de'] == '1 mm' and c['a'] == '3.2 mm' and c['avisos'] == ['radio_recomendado']
    assert d.valores() == {'radio': 1.0, 'fondo': 15.0, 'ancho': 30.0}   # proponer no deja nada cambiado
    b.hacer('aplicar', revision=b.e['revision'])
    assert b.e['consejo']['fase'] == 'aplicada' and d.valores()['radio'] >= 3
    assert {i['nivel'] for i in b.e['items']} == {'aviso'} and b.e['reversible'] == 'radio a 1 mm'
    b.hacer('revertir')
    assert d.valores()['radio'] == 1.0 and b.e['mensaje'].startswith('Revertido') and not b.e['reversible']
    b.v.cerrar()


def con_esquinas(*sin_redondear):
    """Una caja con esquinas vivas: True si quizá falta redondearla, False si el redondeo no cupo."""
    return lambda v: dict(caja(dict(v, radio=0)), radios_internos=[
        {'radio_mm': 0.0, 'profundidad_mm': v['fondo'], 'caras': [i], 'donde': [i * 20, 0, 0], 'sin_redondear': s}
        for i, s in enumerate(sin_redondear)])


def vistos(b):
    return [(i['nivel'], i['veces']) for i in b.e['items']]


def test_lo_pendiente_se_ve_aparte_y_solo_la_revision_final_lo_cuenta():
    b = probar(Diseno(con_esquinas(True, False, True), fondo=10.0, ancho=30.0))
    assert vistos(b) == [('violacion', 1), ('pendiente', 2)]   # miden lo mismo, pero no son lo mismo
    assert b.e['mensaje'] == '1 violación, 0 avisos, 2 pendientes'
    b.hacer('revision_final')
    assert vistos(b) == [('violacion', 3)] and b.e['mensaje'] == 'Revisión final. 3 violaciones, 0 avisos'
    b.diseno.recalcular()   # siguió modelando: ya no es la final
    b.v.quiza_cambio()
    b.atender()
    assert vistos(b) == [('violacion', 1), ('pendiente', 2)]
    b.v.cerrar()
    b = probar(Diseno(con_esquinas(True), fondo=10.0, ancho=30.0))
    assert b.e['mensaje'] == 'Ninguna regla violada, 1 pendiente'
    b.v.cerrar()


def test_una_correccion_no_deja_esquinas_vivas_aunque_salgan_como_pendientes():
    def medidas(v):   # desde 6 mm de ancho se pierden los redondeos
        return con_esquinas(True, True)(v) if v['ancho'] >= 6 else caja(v)
    b = probar(Diseno(medidas, radio=4.0, fondo=10.0, ancho=5.0))
    assert [i['regla'] for i in b.e['items']] == ['ancho_ranura']
    b.aconsejar()
    assert 'romper otra regla' in b.esperar('sin_parametro', 'propuesta')['texto']
    b.v.cerrar()


def test_corrige_hasta_el_limite_mas_exigente():
    b = probar(Diseno(caja, radio=1.0, fondo=19.0, ancho=30.0))   # la fresa pide 3; un sexto del fondo, 3.17
    b.aconsejar()
    assert float(b.esperar('propuesta')['a'].split()[0]) > 19 / 6
    b.v.cerrar()


class Elige(Modelo):
    def __init__(self, nombre):
        self.nombre, self.pedidos = nombre, []

    def pedir(self, sistema, pedido, esquema, ejemplos=()):
        self.pedidos.append(pedido)
        return {'parametro': self.nombre, 'explicacion': 'porque sí'}


def test_el_motor_descarta_la_eleccion_que_rompe_otra_regla():
    def medidas(v):   # bajar el fondo por debajo de 24 parte la pieza
        return dict(caja(v), topologia={'cuerpos': 1 if v['fondo'] >= 24 else 2, 'vacios': 0, 'no_variedad': 0})
    modelo = Elige('fondo')
    b = probar(Diseno(medidas, radio=4.0, fondo=26.0, ancho=5.9), modelo=modelo)
    i = next(i for i, x in enumerate(b.e['items']) if x['regla'] == 'radio_limite')
    b.aconsejar(i)
    c = b.esperar('propuesta')
    assert c['parametro'] == 'radio' and c['fuente'] == 'motor' and 'fondo' in c['explicacion']
    assert not modelo.pedidos   # no hay empate: elige el motor
    b.v.cerrar()


def test_corrige_una_cota_sin_parametros_de_usuario():
    def medidas(v):
        return caja(dict(radio=v['d3'], fondo=15.0, ancho=30.0))
    b = probar(Diseno(medidas, modelo={'d3': 1.0}))
    b.aconsejar()
    c = b.esperar('propuesta')
    assert c['parametro'] == 'd3' and c['texto'] == 'Cambiar d3 (Redondeo1) de 1 mm a 3.2 mm'
    b.hacer('aplicar', revision=b.e['revision'])
    assert b.e['consejo']['fase'] == 'aplicada' and b.diseno.valores()['d3'] > 3 and b.e['reversible']
    b.hacer('revertir')
    assert b.diseno.valores()['d3'] == 1.0
    b.v.cerrar()


def test_de_una_cota_con_formula_sube_al_parametro_del_que_depende():
    d = Diseno(lambda v: caja(dict(radio=v['base'] / 2, fondo=15.0, ancho=30.0)), modelo={'d3': 1.0}, base=2.0)
    cota = d.cotas[0]
    cota._formula, cota.dependencyParameters = 'base / 2', [d.userParameters.itemByName('base')]
    b = probar(d)
    b.aconsejar()
    assert b.esperar('propuesta')['parametro'] == 'base' and cota.expression == 'base / 2'
    b.v.cerrar()


def test_anota_cada_revision():
    filas = []
    b = probar(anotar=filas.append)
    assert filas[0]['documento'] == 'Pieza' and filas[0]['marcador'] == 3
    assert filas[0]['avisos'] == [['radio_herramienta', 'violacion', 'Caja, Redondeo', 4]]
    b.v.cerrar()


def test_dice_el_ancho_minimo_que_pide_el_radio():
    b = probar(Diseno(caja, radio=0.0, fondo=15.0, ancho=30.0))
    b.aconsejar()
    assert 'al menos 6 mm de ancho' in b.e['consejo']['texto']
    b.v.cerrar()


def test_eleccion_del_modelo_valida():
    b = probar(Diseno(lambda v: dict(caja(v), radios_internos=[]), radio=5.0, fondo=19.0, ancho=4.0),
               modelo=Elige('ancho'))
    assert [i['regla'] for i in b.e['items']] == ['ancho_ranura', 'relacion_cavidad']
    b.aconsejar(1)   # dos culpables igual de válidos: fondo y ancho
    c = b.esperar('propuesta')
    assert sorted(c['candidatos']) == ['ancho', 'fondo'] and c['parametro'] == 'ancho' and c['fuente'] == 'Elige'
    b.v.cerrar()


def test_consejo_viejo_se_descarta_si_la_pieza_cambia():
    suelta = threading.Event()

    class Espera(Modelo):
        def pedir(self, *a):
            suelta.wait(5)
            return {'parametro': 'ancho', 'explicacion': ''}
    b = probar(Diseno(lambda v: dict(caja(v), radios_internos=[]), radio=1.0, fondo=19.0, ancho=4.0), modelo=Espera())
    b.aconsejar(1)
    assert b.e['consejo']['fase'] == 'pensando'
    b.diseno.userParameters.itemByName('radio').expression = '2 mm'   # el diseñador sigue trabajando
    b.v.quiza_cambio()
    b.v.atender()
    suelta.set()
    time.sleep(0.1)
    b.v.atender()
    assert b.e['consejo'] is None and b.diseno.valores()['radio'] == 2.0
    b.v.cerrar()


def test_boton_viejo_no_hace_nada():
    b = probar()
    vieja = b.e['revision']
    b.hacer('revisar')
    b.hacer('aconsejar', revision=vieja, i=0)
    assert b.e['consejo'] is None and b.v.tokens(vieja, 0) == [] and b.v.tokens(b.e['revision'], 99) == []
    b.v.cerrar()


def test_con_un_comando_activo_no_toca_la_pieza():
    b = probar()
    antes, b.ocupado = b.diseno.revision, True
    b.aconsejar()
    assert b.diseno.revision == antes and 'comando activo' in b.e['mensaje']
    b.v.cerrar()


def salta(d):
    """Como en la demo 09: al mover un parámetro el boceto salta, y devolver el valor no lo regresa."""
    def recalcular():
        d.revision += 1
        d.memoria = 1
    d.recalcular = recalcular


def test_probar_no_deja_rastro_aunque_el_boceto_salte():
    b = probar()
    salta(b.diseno)
    b.aconsejar()
    assert b.esperar('propuesta')['a'] == '3.2 mm'
    assert b.diseno.memoria == 0 and b.diseno.valores()['radio'] == 1.0 and '4 violaciones' in b.e['mensaje']
    b.v.cerrar()


def test_avisa_si_la_pieza_no_vuelve():
    b = probar()
    b.entremedio = lambda: setattr(b.diseno, 'memoria', 1)   # alguien la cambió mientras se probaba
    b.aconsejar()
    assert b.e['mensaje'].startswith('ATENCIÓN') and b.e['consejo'] is None
    b.v.cerrar()


def test_si_otro_comando_interrumpe_no_se_cuelga():
    b = probar()
    b.interrumpir = True
    b.aconsejar()
    assert b.e['consejo']['fase'] == 'error' and 'interrumpió' in b.e['consejo']['texto']
    b.interrumpir = False
    b.aconsejar()
    assert b.esperar('propuesta')['parametro'] == 'radio'
    b.v.cerrar()


def test_durante_un_ensayo_nadie_mas_mira_la_pieza():
    b = probar()
    b.v.encolar('aconsejar', revision=b.e['revision'], i=0)
    b.v.atender()                       # el comando queda pedido, sin correr
    assert b.e['consejo']['fase'] == 'probando' and len(b.comandos) == 1
    revision = b.e['revision']
    b.v.encolar('revisar')              # clic en 'Revisar ahora' justo entonces
    b.v.atender()
    assert b.e['revision'] == revision and len(b.v._cola) == 1
    b.atender()                         # termina el ensayo y recién ahí revisa
    assert b.e['revision'] == revision + 1 and b.e['consejo'] is None
    b.v.cerrar()


def test_ve_los_parametros_que_mueven_el_limite():
    # Radio de 4 con 20 de fondo: el recomendado es un tercio del fondo. Sirve más radio o menos fondo.
    modelo = Elige('fondo')
    b = probar(Diseno(lambda v: dict(caja(v), cavidades=[]), radio=4.0, fondo=20.0, ancho=30.0), modelo=modelo)
    assert [i['regla'] for i in b.e['items']] == ['radio_recomendado']
    b.aconsejar()
    c = b.esperar('propuesta')
    assert sorted(c['candidatos']) == ['fondo', 'radio'] and c['texto'] == 'Cambiar fondo de 20 mm a 11 mm'
    b.v.cerrar()


def test_con_muchos_parametros_prueba_primero_los_de_la_operacion():
    b = probar(Diseno(caja, radio=1.0, fondo=15.0, ancho=30.0, **{'p{}'.format(n): 1.0 for n in range(12)}),
               cerca=('radio',))
    b.aconsejar()
    assert b.esperar('propuesta')['parametro'] == 'radio'
    b.v.cerrar()


def test_tras_deshacer_ya_no_ofrece_revertir():
    b = probar()
    b.aconsejar()
    b.esperar('propuesta')
    b.hacer('aplicar', revision=b.e['revision'])
    assert b.e['reversible']
    b.diseno.userParameters.itemByName('radio').expression = '1 mm'   # Ctrl+Z
    b.v.quiza_cambio()
    b.v.atender()
    assert b.e['reversible'] is None
    b.v.cerrar()


def test_no_revierte_lo_que_el_usuario_cambio_despues():
    b = probar()
    b.aconsejar()
    b.esperar('propuesta')
    b.hacer('aplicar', revision=b.e['revision'])
    b.diseno.userParameters.itemByName('radio').expression = '5 mm'
    b.hacer('revertir')
    assert b.diseno.valores()['radio'] == 5.0 and 'No revertí' in b.e['mensaje']
    b.v.cerrar()


def test_al_aplicar_si_fusion_avisa_se_deshace():
    b = probar()
    b.aconsejar()
    b.esperar('propuesta')
    b.v.c.aviso_de_fusion = lambda d: ['Redondeo Error'] if d.valores()['radio'] > 1 else []
    b.hacer('aplicar', revision=b.e['revision'])
    assert b.e['consejo']['fase'] == 'error' and b.diseno.valores()['radio'] == 1.0 and not b.e['reversible']
    b.v.cerrar()


def test_redondea_hacia_el_lado_que_corrige():
    assert redondear('2.0564371 mm', True) == '2.1 mm' and redondear('18.9905 mm', False) == '18.9 mm'
    assert redondear('6.30 mm', True) is None and redondear('0.04 mm', False) is None
    assert redondear('45.2 deg', True) is None and redondear('d1 / 2', True) is None
    # Si el redondeado rompe algo (aquí, un radio mayor que 3.17 parte la pieza), queda el valor exacto.
    b = probar(Diseno(lambda v: dict(caja(v), topologia={'cuerpos': 1 if v['radio'] <= 3.17 else 2, 'vacios': 0,
                                                         'no_variedad': 0}), radio=1.0, fondo=15.0, ancho=30.0))
    b.aconsejar()
    assert b.esperar('propuesta')['a'] == '3.15 mm' and b.diseno.valores()['radio'] == 1.0
    b.v.cerrar()


def test_una_advertencia_que_ya_estaba_no_impide_corregir():
    b = probar()
    b.v.c.aviso_de_fusion = lambda d: ['Boceto7 Warning: algo que no tiene que ver']
    b.aconsejar()
    assert b.esperar('propuesta')['a'] == '3.2 mm'
    b.hacer('aplicar', revision=b.e['revision'])
    assert b.e['consejo']['fase'] == 'aplicada' and b.diseno.valores()['radio'] > 3
    b.v.cerrar()


def test_formulas_y_esquinas_vivas():
    assert es_directo('3 mm') and es_directo('45 deg') and es_directo('-2,5') and es_directo('10')
    assert not es_directo('d1 / 2') and not es_directo('fondo') and not es_directo('3 mm + 1 mm')
    d = Diseno(caja, radio=1.0, fondo=15.0, ancho=30.0)
    d.userParameters.itemByName('radio')._formula = 'fondo / 15'
    b = probar(d)
    b.aconsejar()
    assert b.e['consejo']['fase'] == 'sin_parametro' and d.revision > 0
    assert d.userParameters.itemByName('radio').expression == 'fondo / 15'
    b.v.cerrar()
    b = probar(Diseno(caja, radio=0.0, fondo=15.0, ancho=30.0))
    b.aconsejar()
    assert 'redondeo de al menos R3' in b.e['consejo']['texto'] and b.diseno.revision == 0
    b.v.cerrar()


def test_automatico_se_pausa_si_tarda_y_sin_diseno():
    b = probar(pausa_ms=-1)
    assert b.e['auto'] is False and 'revisión manual' in b.e['mensaje']
    b.diseno.recalcular()
    b.v.quiza_cambio()
    assert not b.v._cola
    b.diseno = None
    b.hacer('revisar')
    assert b.e['items'] == [] and 'Abre un diseño' in b.e['mensaje']
    b.v.cerrar()


def test_solo_revisa_si_algo_cambio_y_un_fallo_no_lo_mata():
    b = probar()
    b.v.quiza_cambio()
    assert not b.v._cola
    b.diseno.medidas = lambda v: 1 / 0
    b.diseno.recalcular()
    b.v.quiza_cambio()
    b.v.atender()
    assert 'Error en revisar' in b.e['mensaje']
    b.diseno.medidas = caja
    b.hacer('revisar')
    assert len(b.e['items']) == 1
    b.v.cerrar()


def test_textos_de_todas_las_reglas():
    ctx = {'topologia': {'cuerpos': 1, 'vacios': 0, 'no_variedad': 0}, 'no_medido': [],
           'radios_internos': [{'radio_mm': r, 'profundidad_mm': f} for r, f in ((0, 9), (1, 9), (4, 25), (4, 20))],
           'agujeros': [{'diametro_mm': 3, 'profundidad_mm': f} for f in (28, 31)]
           + [{'diametro_mm': d, 'profundidad_mm': 4} for d in (2, 2.8)],
           'cavidades': [{'operacion': 'R', 'profundidad_mm': 26, 'ancho_mm': a} for a in (4, 6)]
           + [{'operacion': 'Honda', 'profundidad_mm': 40, 'ancho_mm': 20}],
           'pieza_mm': [900, 100, 20], 'paredes': [{'espesor_mm': e} for e in (0.4, 0.6)],
           'paredes_altas': [{'altura_mm': h, 'espesor_mm': 2} for h in (20, 40)],
           'roscas': [{'operacion': 'M', 'diametro_mm': 6, 'largo_mm': largo} for largo in (6, 10)]}
    # con una fresa larga y la máquina del perfil salen las dos que las otras no pueden mostrar
    larga = dict(U, fresas=[{'diametro_mm': 6.0, 'alcance_mm': 100}], recorridos_mm=[762, 406, 508])
    dos_fresas = con_ajustes(U, {'fresas': [{'diametro_mm': 6.0, 'alcance_mm': 19.99}, {'diametro_mm': 12, 'alcance_mm': 40}]})
    b = probar(Diseno(lambda v: ctx))
    vistas = {i['regla'] for i in b.e['items']}
    b.v.cerrar()
    b = probar(Diseno(lambda v: ctx), umbrales=larga)
    vistas |= {i['regla'] for i in b.e['items']}
    b.v.cerrar()
    b = probar(Diseno(lambda v: ctx), umbrales=dos_fresas)
    vistas |= {i['regla'] for i in b.e['items']}
    from sesion import CONSEJOS, TEXTOS, TOPOLOGIA
    assert vistas == set(TEXTOS) == set(CONSEJOS)
    b.diseno.medidas = lambda v: dict(ctx, topologia={'cuerpos': 2, 'vacios': 1, 'no_variedad': 1})
    b.hacer('revisar')
    assert len(b.e['items']) == 3 and 'Corrige la topología' in b.e['mensaje'] and len(TOPOLOGIA) == 6
    b.aconsejar()
    assert b.e['consejo']['fase'] == 'sin_parametro'
    b.diseno.medidas = lambda v: dict(ctx, topologia={'cuerpos': 3, 'vacios': 0, 'no_variedad': 0, 'sin_unir': True})
    b.hacer('revisar')
    *resto, ultimo = b.e['items']   # lo pendiente va al final y no impide revisar el resto
    assert resto and ultimo['nivel'] == 'pendiente' and 'sin unir' in ultimo['texto'] and 'Corrige' not in b.e['mensaje']
    b.v.cerrar()


class Traduce(Modelo):
    """Contesta una lectura fija; si se le da un evento, espera a que lo suelten."""

    def __init__(self, umbrales=(), accion='ninguna', fresas=(), espera=None):
        self.lectura = {'umbrales': [{'umbral': u, 'numero': n} for u, n in umbrales],
                        'fresas': {'accion': accion, 'lista': [{'diametro': d, 'alcance': a} for d, a in fresas]}}
        self.espera = espera

    def pedir(self, *a):
        if self.espera:
            assert self.espera.wait(5)
        return self.lectura


def configurar(b, texto, *fases):
    b.hacer('configurar', texto=texto)
    fin = time.time() + 5
    while time.time() < fin and not (b.e['config'] and b.e['config']['fase'] in fases):
        b.atender()
        time.sleep(0.01)
    assert b.e['config']['fase'] in fases, b.e['config']
    return b.e['config']


def test_configurar_no_cambia_nada_hasta_aceptar():
    guardados = []
    b = probar(modelo=Traduce(accion='reemplazar', fresas=[('2', '16')]), guardar=guardados.append)
    antes = b.e['items']
    c = configurar(b, 'uso una fresa de 2 mm con 16 de alcance', 'propuesta')
    assert c['cambios'][0]['de'] == 'Ø6 (alcance 19.99)' and c['cambios'][0]['a'] == 'Ø2 (alcance 16)'
    # siguen siendo cuatro violaciones, por otra regla, y 15 de fondo ya son 7.5 diámetros de esa fresa
    assert c['efecto'] == 'En esta pieza: de 4 violaciones y 0 avisos a 4 violaciones y 1 aviso.'
    assert b.e['items'] == antes and b.v.umbrales['radio_herr_mm'] == 3 and guardados == []
    b.hacer('aceptar_umbrales')
    # R1 con 15 de fondo: ya cabe la fresa, pero sigue bajo 1/6 del fondo
    assert [i['regla'] for i in b.e['items']] == ['radio_limite', 'profundidad_fresa'] and b.e['config'] is None
    assert guardados == [{'fresas': [{'diametro_mm': 2, 'alcance_mm': 16}]}]
    assert [f['clave'] for f in b.e['umbrales'] if f['cambiado']] == ['fresas']
    b.hacer('restablecer_umbrales')
    assert b.e['items'] == antes and guardados[-1] == {} and not any(f['cambiado'] for f in b.e['umbrales'])
    b.v.cerrar()


def test_el_efecto_de_un_umbral_no_cuenta_lo_pendiente():
    b = probar(Diseno(con_esquinas(True), fondo=19.0, ancho=6.5), modelo=Traduce([('cavidad_aviso', '2')]))
    c = configurar(b, 'cavidades hasta 2', 'propuesta')
    assert c['efecto'] == 'En esta pieza: de ninguna alerta a 0 violaciones y 1 aviso.'
    b.v.cerrar()


def test_los_ajustes_se_suman_y_volver_al_valor_del_perfil_no_es_ajuste():
    b = probar(modelo=Traduce([('cavidad_aviso', '3')]))
    configurar(b, 'cavidades hasta 3', 'propuesta')
    b.hacer('aceptar_umbrales')
    b.v.modelo = Traduce(accion='reemplazar', fresas=[('1', '20')])
    assert configurar(b, 'fresa de 1 con 20', 'propuesta')['efecto'] == \
        'En esta pieza: de 4 violaciones y 0 avisos a 4 violaciones y 1 aviso.'   # 15 diámetros de fondo
    b.hacer('descartar_umbrales')
    b.v.modelo = Traduce([('agujero_limite', '8')])
    configurar(b, 'agujeros hasta 8', 'propuesta')
    b.hacer('aceptar_umbrales')
    assert b.v.ajustes == {'relacion_max': 3, 'relacion_agujero_limite': 8}
    b.v.modelo = Traduce([('cavidad_aviso', '4')])
    configurar(b, 'cavidades hasta 4', 'propuesta')
    b.hacer('aceptar_umbrales')
    assert b.v.ajustes == {'relacion_agujero_limite': 8}
    b.v.cerrar()


def test_descartar_mientras_piensa_y_nada_que_cambiar():
    suelta = threading.Event()
    b = probar(modelo=Traduce([('cavidad_aviso', '3')], espera=suelta))
    b.hacer('configurar', texto='cavidades hasta 3')
    assert b.e['config']['fase'] == 'pensando'
    b.diseno.recalcular()          # seguir modelando no cancela la traducción
    b.v.quiza_cambio()
    b.atender()
    assert b.e['config']['fase'] == 'pensando'
    b.hacer('descartar_umbrales')
    suelta.set()
    time.sleep(0.1)
    b.atender()
    assert b.e['config'] is None and b.v.umbrales['relacion_max'] == 4
    b.hacer('aceptar_umbrales')    # un clic tardío no aplica nada
    assert b.v.ajustes == {}
    c = configurar(b, 'cavidades hasta 1000', 'nada')   # el modelo dice 3, que no está en el texto
    assert c['cambios'] == [] and c['rechazos'] == [] and c['efecto'] == ''
    b.v.modelo = Traduce([('cavidad_aviso', '1000')])
    assert 'fuera de lo posible' in configurar(b, 'cavidades hasta 1000', 'nada')['rechazos'][0]
    b.hacer('configurar', texto='   ')
    import sesion
    original, sesion.configurar = sesion.configurar, lambda *a: 1 / 0   # un error que nadie previó
    try:
        assert 'no pude leer' in configurar(b, 'cavidades hasta 3', 'nada')['rechazos'][0]
    finally:
        sesion.configurar = original
    b.v.cerrar()


def test_lo_guardado_se_revisa_al_arrancar():
    b = probar(ajustes={'relacion_max': 3, 'relacion_agujero_max': 'mucho', 'otra': 1})
    assert b.v.umbrales['relacion_max'] == 3 and b.v.umbrales['relacion_agujero_max'] == 4 and len(b.v.ajustes) == 1
    b.diseno = None                # sin pieza abierta también se puede configurar
    b.v.modelo = Traduce([('cavidad_aviso', '5')])
    assert configurar(b, 'cavidades hasta 5', 'propuesta')['efecto'] == ''
    b.v.cerrar()


class Evento(list):
    """Un evento de Fusion: guarda manejadores y los dispara."""
    add = list.append

    def disparar(self, args=None):
        for m in list(self):
            m.notify(args)


def test_el_addin_arranca_atiende_y_se_detiene():
    """Con un Fusion simulado: atrapa errores de conexión, no reemplaza probarlo en Fusion."""
    import importlib.util
    core = sys.modules['adsk'].core = sys.modules['adsk.core']
    for n in ('HTMLEventHandler', 'CommandEventHandler', 'CustomEventHandler', 'CommandCreatedEventHandler',
              'ApplicationCommandEventHandler', 'DocumentEventHandler'):
        setattr(core, n, type(n, (), {}))
    for n in ('HTMLEventArgs', 'CommandCreatedEventArgs'):
        getattr(core, n).cast = lambda a: a
    app = core.Application.get.return_value
    app.reset_mock()
    from tempfile import TemporaryDirectory
    carpeta = TemporaryDirectory()
    app.activeDocument = None
    ui, manejadores = app.userInterface, {}
    ui.palettes.itemById.return_value = None
    panel = ui.palettes.add.return_value
    app.registerCustomEvent.return_value.add = lambda h: manejadores.update(tarea=h)
    definiciones = {}
    ui.commandDefinitions.itemById.side_effect = definiciones.get

    def definir(i, *_):
        return definiciones.setdefault(i, MagicMock(commandCreated=Evento()))
    ui.commandDefinitions.addButtonDefinition.side_effect = definir
    panel.incomingFromHTML.add = lambda h: manejadores.update(html=h)
    ui.commandTerminated.add = lambda h: manejadores.update(comando=h)

    ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'VerificadorDFM', 'VerificadorDFM.py')
    spec = importlib.util.spec_from_file_location('addin_de_prueba', ruta)
    addin = importlib.util.module_from_spec(spec)
    previos = {m: sys.modules[m] for m in list(sys.modules) if m.split('.')[0] in ('motor', 'agente', 'extractor', 'sesion')}
    try:
        spec.loader.exec_module(addin)
        addin.AJUSTES = os.path.join(carpeta.name, 'ajustes.json')   # no toca los del usuario
        addin.run(None)
        assert not ui.messageBox.called, ui.messageBox.call_args
        ui.palettes.itemById.return_value = panel
        manejadores['comando'].notify(None)
        for accion, datos in (('revisar', ''), ('revision_final', ''), ('automatico', '{"activo": true}'),
                              ('senalar', '{"revision": 9, "i": 0}'),
                              ('aconsejar', '{"revision": 9, "i": 0}'), ('aplicar', '{"revision": 9}'), ('revertir', '{}')):
            manejadores['html'].notify(N(action=accion, data=datos))
        assert app.fireCustomEvent.call_count == 6   # señalar no cambia el modelo: va directo
        manejadores['tarea'].notify(N(additionalInfo=''))
        assert panel.sendInfoToHTML.call_args[0][0] == 'estado'
        assert 'Abre un' in panel.sendInfoToHTML.call_args[0][1]

        # Los umbrales cambiados se guardan por perfil y vuelven al arrancar; un archivo dañado no lo impide.
        assert addin.leer_ajustes() == {}
        addin._verificador._fijar({'relacion_max': 3})
        addin.guardar_ajustes('otro_perfil', {'relacion_max': 5})
        assert addin.leer_ajustes() == {'haas_referencia': {'relacion_max': 3}, 'otro_perfil': {'relacion_max': 5}}
        assert addin.crear_verificador().umbrales['relacion_max'] == 3

        # Un ensayo: el comando corre el trabajo una sola vez, se cancela desde fuera y avisa al destruirse.
        paso, orden = [], N(activate=Evento(), executePreview=Evento(), destroy=Evento())
        orden.doExecutePreview = lambda: orden.executePreview.disparar()
        addin.ensayar(lambda: paso.append('trabajo'), lambda: paso.append('fin'))
        definicion = definiciones[addin.ID_ENSAYO]
        assert definicion.execute.called and paso == []
        definicion.commandCreated.disparar(N(command=orden))
        assert orden.isAutoExecute is False and orden.isExecutedWhenPreEmpted is False
        for _ in range(2):   # puede reactivarse
            orden.activate.disparar(N(command=orden))
        assert paso == ['trabajo'] and app.fireCustomEvent.call_args[0] == (addin.ID_EVENTO, 'terminar')
        ui.activeCommand = 'SelectCommand'   # si ya no es el nuestro, no se cancela el del usuario
        manejadores['tarea'].notify(N(additionalInfo='terminar'))
        assert not ui.terminateActiveCommand.called
        ui.activeCommand = addin.ID_ENSAYO
        manejadores['tarea'].notify(N(additionalInfo='terminar'))
        assert ui.terminateActiveCommand.called
        orden.destroy.disparar()
        assert paso == ['trabajo', 'fin']
        definicion.execute.return_value = False   # Fusion no aceptó el comando: no se queda esperando
        addin.ensayar(lambda: paso.append('no'), lambda: paso.append('fin'))
        assert paso == ['trabajo', 'fin', 'fin']

        addin.stop(None)
        assert not app.log.called, app.log.call_args
        with open(addin.AJUSTES, 'w') as f:
            f.write('{ esto no es json')
        assert addin.leer_ajustes() == {} and app.log.called
    finally:
        sys.modules.update(previos)
        carpeta.cleanup()


def historial(*items):
    return N(count=len(items), item=lambda i: items[i])


def test_falta_unir_solo_si_los_cuerpos_nacieron_aparte():
    """Como en Fusion: cada operación lista los cuerpos que creó o que modificó."""
    c, bloque, otro = cargar_comun(DEMOS), 'bloque', 'otro'
    op, copia = c.adsk.fusion.FeatureOperations, c.adsk.fusion.PatternEntityTypes

    def falta(*operaciones):   # (cuerpos, operación) o (cuerpos, entidad)
        return c.falta_unir(N(timeline=historial(*(
            N(name='x', isGroup=False, isRolledBack=False, entity=N(**dict(
                dict(objectType='adsk::fusion::ExtrudeFeature', operation=tipo) if not isinstance(tipo, dict) else tipo, bodies=cuerpos)))
            for cuerpos, tipo in operaciones))), [bloque, otro])
    base, aparte = ([bloque], op.NewBodyFeatureOperation), ([otro], op.NewBodyFeatureOperation)
    corte, union = (([bloque, otro], t) for t in (op.CutFeatureOperation, op.JoinFeatureOperation))
    assert falta(base, aparte) and falta(base, aparte, corte)   # un agujero que atraviesa los dos no los crea
    assert falta(([bloque, otro], op.NewBodyFeatureOperation))  # dos perfiles en una sola extrusión
    assert not falta(base, corte)                               # el corte partió la pieza (error silencioso 9)
    assert not falta(base, union)                               # la unión no llegó a tocar
    assert not falta(base)                                      # no se sabe de dónde salió: no se da por pendiente
    # Copias: de un cuerpo, falta unirlas; de un corte, partieron la pieza.
    for tipo, pendiente in ((copia.BodiesPatternType, True), (copia.FeaturesPatternType, False)):
        patron = dict(objectType='adsk::fusion::CircularPatternFeature', patternEntityType=tipo)
        assert falta(base, ([otro, bloque], patron)) is pendiente
    for caras, pendiente in (([otro, otro], True), ([otro, bloque], False)):   # la simetría no dice qué copió
        simetria = dict(objectType='adsk::fusion::MirrorFeature', faces=[N(body=b) for b in caras])
        assert falta(base, ([otro, bloque], simetria)) is pendiente


def test_caras_de_terminacion():
    c = cargar_comun(DEMOS)
    salud = c.adsk.fusion.FeatureHealthStates

    def terminadas(*operaciones):
        return c.caras_de_terminacion(N(timeline=historial(*(
            N(name='x', isGroup=False, isRolledBack=False, healthState=estado,
              entity=N(objectType='adsk::fusion::' + tipo, faces=[N(tempId=i) for i in caras]))
            for tipo, caras, estado in operaciones))))
    sana, error = salud.HealthyFeatureHealthState, salud.ErrorFeatureHealthState
    corte, redondeo, chaflan = ('ExtrudeFeature', [1, 2], sana), ('FilletFeature', [3], sana), ('ChamferFeature', [4], sana)
    assert terminadas(corte, redondeo, chaflan) == ({3, 4}, False)
    assert terminadas(redondeo, ('FilletFeature', [], error)) == ({3}, True)
    assert terminadas(('ExtrudeFeature', [1], error)) == (set(), False)   # falló otra cosa: no dice nada de las esquinas


def test_un_grupo_cerrado_del_historial_no_oculta_lo_que_tiene_dentro():
    """Fusion lo entrega como un solo elemento sin entidad: el verificador dejaba de ver los cortes de adentro."""
    def operacion(nombre):
        return N(name=nombre, isGroup=False, isRolledBack=False, entity=N(name=nombre, objectType='x'))
    grupo = N(name='Grupo', isGroup=True, isRolledBack=False, entity=None,
              **vars(historial(operacion('Ranura'), operacion('Redondeo'))))
    diseno, c = N(timeline=historial(operacion('Bloque'), grupo, operacion('Agujero'))), cargar_comun(DEMOS)
    todas = ['Bloque', 'Ranura', 'Redondeo', 'Agujero']
    assert [(i, item.name) for i, item, _ in c.entidades_del_historial(diseno)] == list(enumerate(todas))
    assert [(f['indice'], f['nombre']) for f in c.recorrer_historial(diseno)] == list(enumerate(todas))


def test_para_mover_el_marcador_se_abren_los_grupos_y_se_vuelven_a_cerrar():
    cerrado, abierto, c = N(isCollapsed=True), N(isCollapsed=False), cargar_comun(DEMOS)
    try:
        with c.grupos_abiertos(N(timeline=N(timelineGroups=[cerrado, abierto]))):
            assert not cerrado.isCollapsed and not abierto.isCollapsed
            raise KeyError   # aunque falle lo de adentro
    except KeyError:
        pass
    assert cerrado.isCollapsed and not abierto.isCollapsed


def placa(v):
    """Pieza sin cajas: solo lo que miden las reglas nuevas."""
    return dict(caja(dict(v, radio=5, fondo=10, ancho=30)), radios_internos=[], cavidades=[],
                pieza_mm=[900.0, 100.0, 20.0],
                agujeros=[{'diametro_mm': 2.0, 'profundidad_mm': 4.0, 'caras': [2], 'donde': [40, 0, 0]}],
                paredes=[{'espesor_mm': v['pared'], 'caras': [0, 1], 'donde': [0, 0, 0]}],
                paredes_altas=[{'altura_mm': 40.0, 'espesor_mm': 2.0, 'caras': [0, 1], 'donde': [0, 9, 0]}],
                roscas=[{'operacion': 'Rosca1', 'diametro_mm': 6.0, 'largo_mm': 6.0, 'caras': [3], 'donde': [60, 0, 0]}])


def test_las_reglas_nuevas_se_leen_en_el_panel_y_se_corrigen():
    u = umbrales_fresado({'fresado': {'herramientas': [{'diametro_mm': 6.0, 'alcance_mm': 19.99}],
                                      'maquina': {'recorridos_mm': [762, 406, 508]}}})
    b = probar(Diseno(placa, pared=0.4), umbrales=u)
    assert not b.v.estado['mensaje'].startswith('Error'), b.e['mensaje']
    textos = {i['regla']: i['texto'] for i in b.e['items']}
    assert set(textos) == {'recorridos', 'diametro_agujero', 'pared', 'altura_pared_limite', 'rosca_corta'}
    assert textos['pared'].startswith('Pared de 0.4 mm') and 'Rosca D6' in textos['rosca_corta']
    b.aconsejar([i['regla'] for i in b.e['items']].index('pared'))
    c = b.esperar('propuesta')
    assert c['parametro'] == 'pared' and float(c['a'].split()[0]) >= 0.5
    b.v.cerrar()


def test_una_pared_que_mide_cero_no_se_anuncia_como_esquina():
    b = probar(Diseno(lambda v: dict(placa(dict(v, pared=0.0)), pieza_mm=None, agujeros=[], paredes_altas=[],
                                     roscas=[]), radio=1.0))
    item, = b.e['items']
    assert item['regla'] == 'pared' and 'Esquina' not in item['texto']
    b.aconsejar()
    assert 'redondeo' not in b.e['consejo'].get('texto', '')
    b.v.cerrar()


def test_las_paredes_verticales_se_miden_con_su_altura():
    """Bloque de 40 x 30 x 30 mm (en cm, como Fusion) con una caja de 20 mm de fondo cerca de un borde."""
    c = cargar_comun(DEMOS)

    def cara(n, x, y, z):
        esquinas = [N(geometry=N(x=a, y=b, z=d)) for a in x for b in y for d in z]
        return N(tempId=(n, x, y), geometry='plano', vertices=esquinas, pointOnFace=esquinas[0].geometry,
                 evaluator=N(getNormalAtPoint=lambda p: (True, N(x=n[0], y=n[1], z=n[2]))))
    x, y = (0.2, 2.0), (0.5, 2.5)
    caras = [cara((-1, 0, 0), (0,), (0, 3), (0, 3)), cara((1, 0, 0), (4,), (0, 3), (0, 3)),
             cara((0, -1, 0), (0, 4), (0,), (0, 3)), cara((0, 1, 0), (0, 4), (3,), (0, 3)),
             cara((1, 0, 0), (x[0],), y, (1, 3)), cara((-1, 0, 0), (x[1],), y, (1, 3)),
             cara((0, 1, 0), x, (y[0],), (1, 3)), cara((0, -1, 0), x, (y[1],), (1, 3)),
             cara((0, 0, 1), x, y, (1,)), N(tempId='curva', geometry=None, vertices=[])]
    dentro = c.adsk.fusion.PointContainment.PointInsidePointContainment

    def contiene(p):
        en_caja = x[0] < p[0] < x[1] and y[0] < p[1] < y[1] and p[2] > 1
        return dentro if 0 < p[0] < 4 and 0 < p[1] < 3 and 0 < p[2] < 3 and not en_caja else 'fuera'
    c.P = lambda *p: p
    antes, c.adsk.core.Plane.cast = c.adsk.core.Plane.cast, lambda g: g
    try:
        paredes = c.paredes_verticales(N(faces=caras, pointContainment=contiene), N(x=0, y=0, z=1))
    finally:
        c.adsk.core.Plane.cast = antes
    assert sorted((p['espesor_mm'], p['altura_mm']) for p in paredes) == [(2, 20), (5, 20), (5, 20), (20, 20)]
    delgada = min(paredes, key=lambda p: p['espesor_mm'])
    assert delgada['donde'] == [1.0, 15.0, 20.0] and len(delgada['caras']) == 2


def test_las_roscas_interiores_se_leen_del_historial():
    """El doble se comporta como Fusion (demo 23): pedir inputCylindricalFaces falla si no se retrocede el historial,
    y el diámetro mayor de un M6 interior es 6.147 mm."""
    c = cargar_comun(DEMOS)
    c.info_cilindro = lambda f, arriba: f.cil

    class Rosca:
        isSuppressed, isFullLength, threadLength, timelineObject = False, True, None, N(isRolledBack=False)
        threadInfo = N(isInternal=True, majorDiameter=0.6147, threadSize='6.0')

        def __init__(self, nombre, *caras, **cambios):
            self.name, self.faces = nombre, caras
            vars(self).update(cambios)

        @property
        def inputCylindricalFaces(self):
            raise RuntimeError("3 : Didn't roll editing feature back.")

    def cara(i, alto, centro=0):
        return N(tempId=i, pointOnFace=N(x=i / 10, y=0, z=0), cil={'radio': 0.25, 'altura': alto, 'centro': centro})

    def con_largo(cm):
        return {'isFullLength': False, 'threadLength': N(value=cm)}
    helicoide = N(tempId=9, cil=None)
    filas = c.roscas(N(rootComponent=N(features=N(threadFeatures=[
        Rosca('Entera', cara(1, 1.2)), Rosca('Parcial', cara(2, 1.5), **con_largo(0.6)),
        Rosca('Recortada', cara(3, 0.5), **con_largo(1.0)),              # una caja le quitó parte del hueco
        Rosca('Dos huecos', cara(4, 1.0, 'a'), cara(5, 0.8, 'b')),
        Rosca('Partida', cara(6, 0.3, 'c'), cara(7, 1.0, 'c')),          # el mismo hueco en dos caras
        Rosca('Modelada', helicoide, cara(8, 1.0)), Rosca('Sin cilindro', helicoide),
        Rosca('Perno', cara(10, 1.0), threadInfo=N(isInternal=False)), Rosca('Vieja', cara(11, 1.0), isSuppressed=True),
        Rosca('Por venir', cara(12, 1.0), timelineObject=N(isRolledBack=True))]))), None)
    assert [(f['operacion'], f['largo_mm'], f['caras']) for f in filas if 'nota' not in f] == [
        ('Entera', 12, [1]), ('Parcial', 6, [2]), ('Recortada', 5, [3]), ('Dos huecos', 10, [4]), ('Dos huecos', 8, [5]),
        ('Partida', 10, [6, 7]), ('Modelada', 10, [8])]
    assert {f['diametro_mm'] for f in filas if 'nota' not in f} == {6.0}
    assert [f['operacion'] for f in filas if 'nota' in f] == ['Sin cilindro']


def test_el_largo_de_la_rosca_de_un_taladro_se_encuentra_aunque_su_cara_sea_del_taladro():
    """Nombres tal como los da Fusion (demo 23): la cara es de Hole1, pero el largo es de Hole1-Thread1."""
    b = probar(Diseno(lambda v: dict(caja(dict(v, radio=5, fondo=10, ancho=30)), radios_internos=[], cavidades=[], roscas=[
        {'operacion': 'Hole1-Thread1', 'diametro_mm': 6.0, 'largo_mm': 6.0, 'caras': [0], 'donde': [0, 0, 0]}])))
    violacion = b.v._plana(b.v._violaciones[0])
    b.v.cerrar()
    cargar_comun(DEMOS).trazar([violacion], {0: ['Hole1']}, {'Hole1': [{'nombre': 'd3'}], 'Hole1-Thread1': [{'nombre': 'd7'}],
                                                             'Base': [{'nombre': 'd1'}]}, {})
    assert {p['nombre'] for p in violacion['parametros_candidatos']} == {'d3', 'd7'}


def test_el_diametro_nominal_sale_en_mm_aunque_la_rosca_sea_en_pulgadas():
    c = cargar_comun(DEMOS)   # tamaño y diámetro mayor (cm) tal como los da Fusion

    def nominal(tamano, mayor):
        return c.diametro_nominal(N(threadSize=tamano, majorDiameter=mayor))
    assert nominal('6.0', 0.6147) == 6.0 and nominal('0.25', 0.0266) == 0.25
    assert nominal('1/4', 0.6731) == 6.35 and nominal('1 3/8', 3.5687) == 34.925
    assert nominal('1/16', 0.7723) == 7.723   # rosca de tubo: el tamaño no es su diámetro
    assert nominal('raro', 0.5) == 5.0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    pruebas = [n for n in list(globals()) if n.startswith('test_')]
    for n in pruebas:
        globals()[n]()
        print('ok', n)
    print(len(pruebas), 'pruebas')
