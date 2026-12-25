"""El verificador: une extractor, motor, rastreo, asesor y corrección.

No importa Fusion. El add-in le pasa las funciones de demos/ ('c'), cómo
obtener el diseño, cómo pintar el panel y cómo despertar al hilo principal.

Reglas de hilos: 'encolar' se puede llamar desde cualquier hilo; 'atender'
solo desde el principal, que es el único que toca el modelo.

Quién decide qué: el motor detecta, rastrea, calcula el valor y verifica; el
modelo de lenguaje solo elige entre los candidatos; el diseñador aprueba.
"""
import math
import os
import re
import time
from collections import deque
from types import ModuleType, SimpleNamespace

from agente.segundo_plano import AsesorEnSegundoPlano
from extractor import extraer
from motor.catalogo import REGLAS
from motor.nucleo import evaluar

TEXTOS = {
    'radio_herramienta': 'Radio interno de {medido:g} mm: más cerrado que la fresa (R{umbral:g})',
    'radio_limite': 'Radio interno de {medido:g} mm: muy cerrado para {profundidad_mm:g} mm de fondo',
    'radio_recomendado': 'Radio interno de {medido:g} mm: se recomienda un tercio del fondo',
    'ancho_ranura': 'Cavidad de {medido:g} mm de ancho: no entra ninguna fresa del perfil',
    'alcance_herramienta': 'Cavidad de {medido:g} mm de fondo: la fresa no llega',
    'relacion_cavidad': 'Cavidad profunda: {profundidad_mm:g} mm de fondo por {ancho_mm:g} de ancho',
    'relacion_agujero': 'Agujero D{diametro_mm:g} x {profundidad_mm:g} mm: pide una broca especial',
    'relacion_agujero_recomendada': 'Agujero D{diametro_mm:g} x {profundidad_mm:g} mm: más hondo que lo recomendado',
}
TOPOLOGIA = {
    'sin_cuerpo': ('No hay un cuerpo sólido en el componente raíz', 'El verificador revisa un solo cuerpo, en la raíz.'),
    'cuerpos_de_mas': ('La pieza quedó en más de un cuerpo', 'Revisa el último corte o la última unión: algo la separó.'),
    'vacios_internos': ('Hay un vacío cerrado dentro de la pieza', 'Ninguna herramienta llega ahí. Ábrelo o elimínalo.'),
    'aristas_no_variedad': ('Hay aristas donde la pieza se toca sin espesor',
                            'Separa los rasgos que se tocan, o haz que se solapen de verdad.'),
}


def cargar_comun(carpeta, archivos=('comun.py', 'procesos.py')):
    """Carga las funciones de demos/ en un solo espacio de nombres, igual que puente.py."""
    c = ModuleType('dfm_comun')
    for archivo in archivos:
        ruta = os.path.join(carpeta, archivo)
        with open(ruta, encoding='utf-8') as f:
            exec(compile(f.read(), ruta, 'exec'), c.__dict__)
    return c


def es_directo(expresion):
    """True si es un número con unidad. Una fórmula (d1/2) no se toca: se perdería la relación."""
    return bool(re.fullmatch(r'\s*-?\d+([.,]\d+)?\s*[a-zA-Z°"\']*\s*', expresion))


def redondear(expresion, sube):
    """'2.0564371 mm' -> '2.1 mm': a la décima, hacia el lado que corrige. None si no cambia o no se entiende."""
    m = re.fullmatch(r'\s*(-?\d+(?:\.\d+)?)(\s*[a-zA-Z°"\']*)\s*', expresion)
    if not m:
        return None
    x = float(m[1])
    y = (math.ceil(x * 10 - 1e-6) if sube else math.floor(x * 10 + 1e-6)) / 10
    return None if y == x or y == 0 else '{:g}{}'.format(y, m[2])


def firma(diseno):
    """Barata: cambia cuando algún cuerpo se recalcula."""
    try:
        marcador = diseno.timeline.markerPosition
    except Exception:
        marcador = None   # modelado directo: no hay historial
    return (diseno.parentDocument.name, marcador,
            tuple(b.revisionId for b in diseno.rootComponent.bRepBodies))


def agrupar(violaciones):
    """Junta las que dicen lo mismo (las cuatro esquinas de una caja): [[violación, ...], ...], graves primero."""
    grupos = {}
    for v in sorted(violaciones, key=lambda v: v.regla.nivel != 'violacion'):
        x = v.hallazgo.extra
        clave = (v.regla.id, round(v.hallazgo.medido, 4), round(v.limite, 4), x.get('operacion'), x.get('tipo'))
        grupos.setdefault(clave, []).append(v)
    return list(grupos.values())


def contar(n, uno, varios):
    return '{} {}'.format(n, uno if n == 1 else varios)


class Verificador:
    def __init__(self, c, umbrales, modelo, obtener_diseno, pintar, despertar, libre=lambda: True,
                 eje=(0, 0, 1), pausa_ms=1500, reglas=REGLAS, extraer=extraer):
        self.c, self.umbrales, self.reglas, self.eje = c, umbrales, reglas, eje
        self.obtener_diseno, self.pintar, self.despertar, self.libre = obtener_diseno, pintar, despertar, libre
        self.pausa_ms, self.extraer = pausa_ms, extraer
        self.asesor = AsesorEnSegundoPlano(modelo, lambda v, r: self.encolar('consejo', version=v, respuesta=r))
        self._cola, self._atendiendo, self._firma = deque(), False, None
        self._violaciones, self._tokens, self._filas, self._pedido = [], [], [], None
        self._reversible = None
        self.estado = {'revision': 0, 'documento': None, 'mensaje': 'Sin revisar', 'items': [], 'no_medido': [],
                       'ms': None, 'auto': True, 'consejo': None, 'reversible': None}

    # ------------------------------------------------------------- entradas

    def encolar(self, tarea, **datos):
        self._cola.append((tarea, datos))
        self.despertar()

    def quiza_cambio(self):
        """Tras cada comando: si la pieza cambió, pide una revisión."""
        d = self.obtener_diseno()
        if self.estado['auto'] and d and firma(d) != self._firma:
            self.encolar('revisar')

    def atender(self):
        """Corre lo pendiente. Solo en el hilo principal."""
        if self._atendiendo:   # recalcular puede disparar eventos; ya se atenderá en este mismo bucle
            return
        self._atendiendo = True
        try:
            while self._cola:
                tarea, datos = self._cola.popleft()
                if tarea == 'revisar' and any(t == 'revisar' for t, _ in self._cola):
                    continue
                try:
                    getattr(self, '_' + tarea)(**datos)
                except Exception as e:
                    self.estado['mensaje'] = 'Error en {}: {}'.format(tarea, str(e).splitlines()[0] if str(e) else repr(e))
                    if tarea != 'revisar' and self.estado['consejo']:
                        self.estado['consejo'].update(fase='error', texto=self.estado['mensaje'])
                self.pintar(self.estado)
        finally:
            self._atendiendo = False

    def cerrar(self):
        self._cola.clear()
        self.asesor.cerrar()

    # ------------------------------------------------------------- revisión

    def _evaluar(self, diseno):
        ctx = self.extraer(diseno, self.c, self.eje)
        return ctx, evaluar(ctx, self.reglas, self.umbrales)

    def _medir(self, diseno):
        return [self._plana(v) for v in self._evaluar(diseno)[1].violaciones]

    @staticmethod
    def _plana(v):
        """La violación con los nombres que usan el rastreo y la corrección de procesos.py."""
        return {'regla': v.regla.id, 'nivel': v.regla.nivel, 'sentido': v.regla.sentido,
                'medido': v.hallazgo.medido, 'umbral': v.limite, 'unidad': v.regla.unidad,
                'ubicacion_mm': list(v.hallazgo.donde or (0, 0, 0)), 'caras': list(v.hallazgo.caras)}

    def _revisar(self, conservar_consejo=False):
        if not conservar_consejo:
            self.asesor.cancelar()   # la pieza cambió: ese consejo ya no vale
            self._pedido = None
        e = self.estado
        e.update(revision=e['revision'] + 1, items=[], no_medido=[], documento=None, ms=None)
        if not conservar_consejo:
            e['consejo'] = None
        self._violaciones, self._tokens, self._filas = [], [], []
        d = self.obtener_diseno()
        if not d:
            self._firma, e['mensaje'] = None, 'Abre un diseño para revisarlo'
            self._reversible = e['reversible'] = None
            return
        if self._reversible:   # otro documento, o el parámetro ya no tiene el valor aplicado (Ctrl+Z)
            p = d.userParameters.itemByName(self._reversible['parametro'])
            if self._reversible['documento'] != d.parentDocument.name or not p or p.expression != self._reversible['a']:
                self._reversible = e['reversible'] = None
        inicio = time.perf_counter()
        self._firma = firma(d)   # antes de medir: si algo falla, no se reintenta en bucle
        ctx, res = self._evaluar(d)
        grupos = agrupar(res.violaciones)
        self._violaciones = [g[0] for g in grupos]   # una por grupo; las demás se corrigen igual
        tokens = {f.tempId: f.entityToken for b in d.rootComponent.bRepBodies for f in b.faces} \
            if self._violaciones else {}
        self._tokens = [[tokens[i] for v in g for i in v.hallazgo.caras if i in tokens] for g in grupos]
        ms = round((time.perf_counter() - inicio) * 1000)
        graves = sum(v.regla.nivel == 'violacion' for v in res.violaciones)
        mensaje = '{}, {}'.format(contar(graves, 'violación', 'violaciones'),
                                 contar(len(res.violaciones) - graves, 'aviso', 'avisos')) \
            if res.violaciones else 'Ninguna regla violada'
        if res.fallos:
            mensaje += '. No corrieron: ' + ', '.join(r for r, _ in res.fallos)
        if res.omitidas:
            mensaje += '. Corrige la topología para revisar el resto'
        if e['auto'] and ms > self.pausa_ms:
            e['auto'] = False
            mensaje += '. Tardó {} ms: pasé a revisión manual'.format(ms)
        e.update(documento=d.parentDocument.name, ms=ms, mensaje=mensaje, no_medido=ctx.get('no_medido', []),
                 items=[dict(self._item(g[0]), veces=len(g), caras=len(t)) for g, t in zip(grupos, self._tokens)])

    def _item(self, v):
        r = v.resumen()
        if v.regla.id == 'topologia':
            texto = TOPOLOGIA[r['tipo']][0]
        elif v.hallazgo.medido == 0:
            texto = 'Esquina interna viva: una fresa siempre deja radio'
        else:
            texto = TEXTOS[v.regla.id].format(**r)
        detalle = '' if v.regla.id == 'topologia' else 'Mide {:g}, se pide {} {:.4g} {}'.format(
            r['medido'], 'al menos' if v.regla.sentido == 'min' else 'como máximo', self._objetivo(v), v.regla.unidad)
        return {'regla': v.regla.id, 'nivel': v.regla.nivel, 'texto': texto, 'detalle': detalle,
                'operacion': r.get('operacion')}

    def _objetivo(self, v):
        """El límite más exigente de las reglas graves que miran lo mismo, para no corregir dos veces."""
        limites = [v.limite] + [r.limite(self.umbrales, v.hallazgo) for r in self.reglas
                                if r.medir is v.regla.medir and r.sentido == v.regla.sentido
                                and r.nivel == 'violacion']
        return (max if v.regla.sentido == 'min' else min)(limites) if v.regla.nivel == 'violacion' else v.limite

    def _automatico(self, activo):
        self.estado['auto'] = bool(activo)
        if activo:
            self._revisar()

    # --------------------------------------------------------------- consejo

    def tokens(self, revision, i):
        """Caras a señalar, o [] si la lista del panel ya es vieja."""
        return self._tokens[i] if revision == self.estado['revision'] and 0 <= i < len(self._tokens) else []

    def _diseno_vigente(self):
        """El diseño, si se puede modificar y es el mismo que se revisó."""
        if not self.libre():
            self.estado['mensaje'] = 'Termina el comando activo y vuelve a intentar'
            return None
        d = self.obtener_diseno()
        if not d or firma(d) != self._firma:
            self._revisar()
            self.estado['mensaje'] = 'La pieza cambió: revisé de nuevo. ' + self.estado['mensaje']
            return None
        return d

    def _aconsejar(self, revision, i):
        if revision != self.estado['revision'] or not 0 <= i < len(self._violaciones):
            return
        v = self._violaciones[i]
        consejo = {'i': i, 'fase': 'sin_parametro', 'texto': self._consejo_fijo(v)}
        if v.regla.id == 'topologia' or v.hallazgo.medido == 0:
            self.asesor.cancelar()   # no hay parámetro que mover: basta el motor
            self._pedido = None
            self.estado['consejo'] = consejo
            return
        d = self._diseno_vigente()
        if not d:
            return
        antes = self.c.huella_del_diseno(d)
        try:
            self._filas = self._sensibilidad(d, self._plana(v))
        finally:
            intacta = self._tras_probar(d, antes)
        if not intacta:
            return
        self.estado['consejo'] = consejo
        if not self._filas:
            consejo['texto'] = 'Ningún parámetro de usuario con valor directo mueve esta medida. ' + consejo['texto']
            return
        candidatos = []
        for f in self._filas:
            p = d.userParameters.itemByName(f['parametro'])
            candidatos.append({'parametro': p.name, 'accion': 'aumentar' if self._sube(v, f) else 'reducir',
                               'valor': p.expression, 'comentario': p.comment,
                               'cambio_por_1pct': f['por_1pct']})
        consejo.update(fase='pensando', candidatos=[c['parametro'] for c in candidatos],
                       texto='Eligiendo entre: ' + ', '.join(c['parametro'] for c in candidatos))
        self._pedido = self.asesor.pedir(dict(v.resumen(), que_pasa=self._item(v)['texto']), candidatos)

    def _consejo_fijo(self, v):
        if v.regla.id == 'topologia':
            return TOPOLOGIA[v.hallazgo.extra['tipo']][1]
        if v.hallazgo.medido == 0:
            return 'Agrega un redondeo de al menos R{:.3g} mm en esa arista.'.format(self._objetivo(v))
        return {'corregir': 'Cambia el radio en la operación que lo crea.',
                'elegir': 'Reduce el fondo o agranda el ancho: depende de la función de la pieza.'}[v.regla.respuesta]

    def _sensibilidad(self, d, violacion):
        """Parámetros que mueven la medida. Primero los de la operación de origen; si ninguno sirve, el resto."""
        directos = [p for p in d.userParameters if es_directo(p.expression)]
        try:
            cerca = set(self.c.rastrear_por_caras(d, dict(violacion))['parametros_de_usuario'])
        except Exception:
            cerca = set()   # el rastreo por caras no cubre todas las operaciones
        for grupo in ([p for p in directos if p.name in cerca], [p for p in directos if p.name not in cerca]):
            filas = self.c.rastrear_por_sensibilidad(SimpleNamespace(userParameters=grupo),
                                                     lambda: self._medir(d), violacion)
            filas = [f for f in filas if f['efecto'] == 'mueve']
            if filas:
                return filas
        return []

    def _tras_probar(self, d, huella):
        """Las pruebas mueven parámetros y los devuelven; en Fusion eso no garantiza la misma pieza (demo 09)."""
        self._firma = firma(d)
        if self.c.huella_del_diseno(d) == huella:
            return True
        self._revisar()
        self.estado['mensaje'] = ('ATENCIÓN: al devolver los parámetros la pieza no quedó igual. '
                                  'Usa Deshacer (Ctrl+Z) hasta recuperarla. ' + self.estado['mensaje'])
        return False

    def _consejo(self, version, respuesta):
        """Llegó la elección del modelo: el motor calcula el valor y lo verifica."""
        consejo = self.estado['consejo']
        if version != self._pedido or not consejo:
            return
        self._pedido = None
        d = self._diseno_vigente()
        if not d:
            if self.estado['consejo']:
                self.estado['consejo'].update(fase='error', texto=self.estado['mensaje'])
            return
        v = self._violaciones[consejo['i']]
        elegido, antes, propuesta = respuesta['parametro'], self.c.huella_del_diseno(d), None
        try:
            for f in sorted(self._filas, key=lambda f: f['parametro'] != elegido):   # el elegido va primero
                propuesta = self._probar(d, v, f)
                if propuesta:
                    break
        finally:
            intacta = self._tras_probar(d, antes)
        if not intacta:
            return
        if not propuesta:
            consejo.update(fase='sin_parametro', texto='Probé {}: no se resuelve sin romper otra regla. {}'.format(
                ' y '.join(f['parametro'] for f in self._filas), self._consejo_fijo(v)))
            return
        otro = propuesta['parametro'] != elegido
        consejo.update(propuesta, fase='propuesta', fuente='motor' if otro else respuesta['fuente'],
                       texto='Cambiar {parametro} de {de} a {a}'.format(**propuesta),
                       explicacion='{} no lo resolvía sin romper otra regla.'.format(elegido) if otro
                       else respuesta.get('explicacion') or 'Es el parámetro que más mueve esta medida.')

    def _probar(self, d, v, fila):
        """Calcula el valor, lo aplica, mide y lo devuelve. None si no resuelve o rompe algo."""
        previas, ultimas = self._medir(d), []

        def medir():
            ultimas[:] = self._medir(d)
            return ultimas
        objetivo = dict(self._plana(v), umbral=self._objetivo(v))
        r = self.c.sugerir_correccion(d, medir, objetivo, fila, previas)
        if not r or not r['resuelve'] or r.get('avisos_de_fusion'):
            return None
        ok, avisos = self._comparar(previas, ultimas, v.regla.id)
        if not ok:
            return None
        limpio = redondear(r['a'], self._sube(v, fila))
        if limpio:   # nadie acota 2.0564371 mm; el valor redondeado también se verifica
            p = d.userParameters.itemByName(r['parametro'])
            try:
                p.expression = limpio
                ok, otros = self._comparar(previas, self._medir(d), v.regla.id)
                if ok and not self.c.aviso_de_fusion(d):
                    r['a'], avisos = limpio, otros
            except Exception:
                pass   # queda el valor sin redondear, que ya se verificó
            finally:
                p.expression = r['de']
        return {'parametro': r['parametro'], 'de': r['de'], 'a': r['a'], 'avisos': avisos}

    @staticmethod
    def _sube(v, fila):
        """¿Hay que aumentar el parámetro para corregir? Sale de la pendiente medida."""
        return (fila['cambio'] / fila['delta_interno'] > 0) == (v.regla.sentido == 'min')

    @staticmethod
    def _comparar(previas, despues, regla):
        """(¿resuelta sin violaciones nuevas?, avisos nuevos). Cuenta por regla: las caras cambian de lugar."""
        def cuenta(vs, r):
            return sum(x['regla'] == r for x in vs)
        mas = {x['regla']: x['nivel'] for x in despues if cuenta(despues, x['regla']) > cuenta(previas, x['regla'])}
        ok = cuenta(despues, regla) < cuenta(previas, regla) and 'violacion' not in mas.values()
        return ok, sorted(mas)

    # ------------------------------------------------- aplicar y revertir

    def _aplicar(self, revision):
        consejo = self.estado['consejo']
        if revision != self.estado['revision'] or not consejo or consejo['fase'] != 'propuesta':
            return
        d = self._diseno_vigente()
        if not d:
            return
        regla = self._violaciones[consejo['i']].regla.id
        p, huella, previas = d.userParameters.itemByName(consejo['parametro']), self.c.huella_del_diseno(d), self._medir(d)
        try:
            p.expression = consejo['a']
            ok = self._comparar(previas, self._medir(d), regla)[0] and not self.c.aviso_de_fusion(d)
        except Exception:
            ok = False
        if not ok:
            p.expression = consejo['de']
            if self._tras_probar(d, huella):
                consejo.update(fase='error', texto='Al aplicarlo no se cumplió lo previsto; dejé {} en {}.'.format(
                    p.name, consejo['de']))
            return
        self._reversible = {'documento': d.parentDocument.name, 'parametro': p.name, 'de': consejo['de'],
                            'a': p.expression, 'huella': huella}
        self.estado['reversible'] = '{} a {}'.format(p.name, consejo['de'])
        consejo.update(fase='aplicada', texto='{} quedó en {}. Verificado.'.format(p.name, p.expression))
        self._revisar(conservar_consejo=True)

    def _revertir(self):
        r = self._reversible
        if not r:
            return
        if not self.libre():
            self.estado['mensaje'] = 'Termina el comando activo y vuelve a intentar'
            return
        d = self.obtener_diseno()
        p = d.userParameters.itemByName(r['parametro']) if d and d.parentDocument.name == r['documento'] else None
        self._reversible = self.estado['reversible'] = None
        if not p or p.expression != r['a']:
            self._revisar()
            self.estado['mensaje'] = 'No revertí: el parámetro ya no tiene el valor que apliqué. ' + self.estado['mensaje']
            return
        p.expression = r['de']
        igual = self.c.huella_del_diseno(d) == r['huella']
        self._revisar()
        self.estado['mensaje'] = ('Revertido. ' if igual else
                                  'ATENCIÓN: {} volvió a {}, pero la pieza no quedó como antes. Si no hiciste otros '
                                  'cambios, usa Deshacer (Ctrl+Z). '.format(p.name, r['de'])) + self.estado['mensaje']
