"""El verificador: une extractor, motor, rastreo, asesor y corrección.

No importa Fusion. El add-in le pasa las funciones de demos/ ('c'), cómo
obtener el diseño, cómo pintar el panel y cómo despertar al hilo principal.

Reglas de hilos: 'encolar' se puede llamar desde cualquier hilo; 'atender'
solo desde el principal, que es el único que toca el modelo.

Quién decide qué: el motor detecta, rastrea, calcula el valor y verifica; el
modelo de lenguaje solo elige entre los candidatos; el diseñador aprueba.

Para aconsejar hay que mover parámetros y medir. Eso se hace en un 'ensayo':
el add-in lo corre en una transacción de Fusion que se descarta, así la pieza
vuelve exacta y no quedan pasos en Ctrl+Z (demo 19). Como es diferido, cada
ensayo tiene un 'después', y mientras dura no se atiende nada más.

Lo que quizá solo falta terminar (una esquina sin redondear, cuerpos sin unir, un
documento vacío) sale como 'pendiente'. Solo la revisión final, que pide el
diseñador, lo cuenta como violación; al siguiente cambio vuelve a ser pendiente.
"""
import math
import os
import re
import time
from collections import Counter, deque
from types import ModuleType, SimpleNamespace

from agente.asesor import asesorar
from agente.configurador import configurar
from agente.segundo_plano import EnSegundoPlano
from extractor import extraer
from motor.catalogo import REGLAS
from motor.nucleo import evaluar
from motor.umbrales import comparar, con_ajustes, revisar_ajustes, tabla

TEXTOS = {
    'radio_herramienta': 'Radio interno de {medido:g} mm: más cerrado que la fresa (R{umbral:g})',
    'radio_limite': 'Radio interno de {medido:g} mm: muy cerrado para {profundidad_mm:g} mm de fondo',
    'radio_recomendado': 'Radio interno de {medido:g} mm: más cerrado que lo recomendado',
    'ancho_ranura': 'Cavidad de {medido:g} mm de ancho: no entra ninguna fresa del perfil',
    'alcance_herramienta': 'Cavidad de {medido:g} mm de fondo: la fresa no llega',
    'alcance_en_radio': 'Radio interno de {radio_mm:g} mm a {medido:g} mm de fondo: la fresa que cabe ahí no llega',
    'relacion_cavidad': 'Cavidad profunda: {profundidad_mm:g} mm de fondo por {ancho_mm:g} de ancho',
    'relacion_agujero': 'Agujero D{diametro_mm:g} x {profundidad_mm:g} mm: pide una broca especial',
    'relacion_agujero_recomendada': 'Agujero D{diametro_mm:g} x {profundidad_mm:g} mm: más hondo que lo recomendado',
    'profundidad_fresa': 'Cavidad de {medido:g} mm de fondo: muy honda para la fresa que cabe',
    'diametro_agujero': 'Agujero de {medido:g} mm: más chico que el mínimo',
    'diametro_agujero_recomendado': 'Agujero de {medido:g} mm: más chico que lo recomendado',
    'pared': 'Pared de {medido:g} mm: más delgada que el mínimo',
    'pared_recomendada': 'Pared de {medido:g} mm: más delgada que lo recomendado',
    'altura_pared': 'Pared esbelta: {altura_mm:g} mm de alto por {espesor_mm:g} de espesor',
    'altura_pared_limite': 'Pared demasiado esbelta: {altura_mm:g} mm de alto por {espesor_mm:g} de espesor',
    'rosca_corta': 'Rosca D{diametro_mm:g} de {largo_mm:g} mm: más corta que el mínimo',
    'rosca_recomendada': 'Rosca D{diametro_mm:g} de {largo_mm:g} mm: más corta que lo recomendado',
    'recorridos': 'La pieza mide {medido:g} mm de un lado: no entra en la máquina',
}
CONSEJOS = {   # cuando no hay un parámetro que mover
    'radio_herramienta': 'Cambia el radio en la operación que lo crea.',
    'radio_limite': 'Agranda el radio o reduce el fondo.',
    'radio_recomendado': 'Agranda el radio o reduce el fondo.',
    'alcance_en_radio': 'Reduce el fondo, agranda el radio o usa una fresa más larga.',
    'ancho_ranura': 'Agranda la ranura o usa una fresa más chica.',
    'alcance_herramienta': 'Reduce el fondo o usa una fresa más larga.',
    'relacion_cavidad': 'Reduce el fondo o agranda el ancho: depende de la función de la pieza.',
    'relacion_agujero': 'Agranda el agujero, reduce su fondo o usa una broca especial.',
    'relacion_agujero_recomendada': 'Agranda el agujero o reduce su fondo.',
    'profundidad_fresa': 'Reduce el fondo o ensancha la cavidad para usar una fresa más gruesa.',
    'diametro_agujero': 'Agranda el agujero.',
    'diametro_agujero_recomendado': 'Agranda el agujero.',
    'pared': 'Engrosa la pared: separa los cortes que la forman.',
    'pared_recomendada': 'Engrosa la pared: separa los cortes que la forman.',
    'altura_pared': 'Engrosa la pared o reduce su altura.',
    'altura_pared_limite': 'Engrosa la pared o reduce su altura.',
    'rosca_corta': 'Alarga la rosca o usa un diámetro menor.',
    'rosca_recomendada': 'Alarga la rosca o usa un diámetro menor.',
    'recorridos': 'Reduce esa medida, parte la pieza o usa una máquina más grande.',
}
TOPOLOGIA = {
    'vacio': ('Todavía no hay un sólido que revisar', 'Modela la pieza en el componente raíz: es donde revisa el verificador.'),
    'sin_cuerpo': ('No hay un cuerpo sólido en el componente raíz',
                   'La pieza está dentro de otro componente. El verificador revisa un solo cuerpo, en la raíz.'),
    'cuerpos_sin_unir': ('Hay cuerpos sin unir: por ahora reviso solo el primero',
                         'Únelos con Combinar cuando termines de modelarlos.'),
    'cuerpos_de_mas': ('La pieza quedó en más de un cuerpo', 'Revisa el último corte o la última unión: algo la separó.'),
    'vacios_internos': ('Hay un vacío cerrado dentro de la pieza', 'Ninguna herramienta llega ahí. Ábrelo o elimínalo.'),
    'aristas_no_variedad': ('Hay aristas donde la pieza se toca sin espesor',
                            'Separa los rasgos que se tocan, o haz que se solapen de verdad.'),
}


GRAVEDAD = ('violacion', 'aviso', 'pendiente')
TODOS = 12   # con más parámetros directos que estos, primero se prueban los de la operación de origen
MIDE_RADIOS = next(r.medir for r in REGLAS if r.id == 'radio_herramienta')


def es_esquina_viva(v):
    """Radio 0: no hay parámetro de radio que mover. Otra medida en 0 no es una esquina."""
    return v.regla.medir is MIDE_RADIOS and v.hallazgo.medido == 0


def directo(trabajo, al_terminar):
    """Ensayo sin transacción, para piezas desechables (demo 18). El add-in pasa el suyo."""
    trabajo()
    al_terminar()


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
    for v in sorted(violaciones, key=lambda v: GRAVEDAD.index(v.nivel)):
        x = v.hallazgo.extra
        clave = (v.nivel, v.regla.id, round(v.hallazgo.medido, 4), round(v.limite, 4), x.get('operacion'), x.get('tipo'))
        grupos.setdefault(clave, []).append(v)
    return list(grupos.values())


def contar(n, uno, varios):
    return '{} {}'.format(n, uno if n == 1 else varios)


def cuenta(violaciones):
    n = Counter(v.nivel for v in violaciones)
    texto = '{}, {}'.format(contar(n['violacion'], 'violación', 'violaciones'), contar(n['aviso'], 'aviso', 'avisos')) \
        if n['violacion'] or n['aviso'] else 'Ninguna regla violada'
    return texto + (', ' + contar(n['pendiente'], 'pendiente', 'pendientes') if n['pendiente'] else '')


class Verificador:
    def __init__(self, c, umbrales, modelo, obtener_diseno, pintar, despertar, libre=lambda: True,
                 eje=(0, 0, 1), pausa_ms=1500, reglas=REGLAS, extraer=extraer, ensayar=directo,
                 ajustes=None, guardar=lambda ajustes: None, anotar=lambda fila: None):
        self.c, self.reglas, self.eje, self.modelo, self.guardar = c, reglas, eje, modelo, guardar
        self.anotar = anotar
        self.base, self.ajustes = umbrales, revisar_ajustes(umbrales, ajustes or {})[0]   # el archivo también se revisa
        self.umbrales = con_ajustes(umbrales, self.ajustes)
        self.obtener_diseno, self.pintar, self.despertar, self.libre = obtener_diseno, pintar, despertar, libre
        self.pausa_ms, self.extraer, self.ensayar, self._ensayo = pausa_ms, extraer, ensayar, None
        self.asesor = EnSegundoPlano(lambda v, r: self.encolar('consejo', version=v, respuesta=r))
        self.traductor = EnSegundoPlano(lambda v, r: self.encolar('umbrales', version=v, respuesta=r))
        self._lectura, self._propuestos = None, {}
        self._cola, self._atendiendo, self._firma = deque(), False, None
        self._violaciones, self._tokens, self._filas, self._pedido = [], [], [], None
        self._reversible = None
        self.estado = {'revision': 0, 'documento': None, 'mensaje': 'Sin revisar', 'items': [], 'no_medido': [],
                       'ms': None, 'auto': True, 'consejo': None, 'reversible': None,
                       'umbrales': tabla(self.umbrales, self.ajustes), 'config': None}

    # ------------------------------------------------------------- entradas

    def encolar(self, tarea, **datos):
        self._cola.append((tarea, datos))
        self.despertar()

    def quiza_cambio(self):
        """Tras cada comando: si la pieza cambió, pide una revisión."""
        if self._ensayo:   # los cambios son del ensayo
            return
        d = self.obtener_diseno()
        if self.estado['auto'] and d and firma(d) != self._firma:
            self.encolar('revisar')

    def atender(self):
        """Corre lo pendiente. Solo en el hilo principal."""
        if self._atendiendo:   # recalcular puede disparar eventos; ya se atenderá en este mismo bucle
            return
        self._atendiendo = True
        try:
            while self._cola or self._ensayo:
                if self._ensayo:
                    if not self._ensayo['listo']:   # hay valores de prueba puestos: nadie más mira la pieza
                        return
                    tarea, datos = 'cerrar_ensayo', {}
                else:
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
        self.traductor.cerrar()

    # ------------------------------------------------------------- revisión

    def _evaluar(self, diseno, final=False):
        ctx = self.extraer(diseno, self.c, self.eje)
        return ctx, evaluar(ctx, self.reglas, self.umbrales, terminada=final)

    def _medir(self, diseno, base=None):
        return [self._plana(v, base) for v in self._evaluar(diseno)[1].violaciones]

    def _plana(self, v, base=None):
        """La violación con los nombres que usan el rastreo y la corrección de procesos.py.

        'base' es el límite al empezar a probar. Se compara la distancia al límite, no la medida: así cuenta
        igual subir el radio que bajar el fondo que lo exige, y la relación sigue siendo recta (como
        cociente, la secante se pasaba y pedía mucho más de lo necesario).

        El nivel es el de la regla, sin pendientes: una corrección no puede dejar una esquina viva."""
        limite = self._objetivo(v)
        base = limite if base is None else base
        return {'regla': v.regla.id, 'nivel': v.regla.nivel, 'sentido': v.regla.sentido,
                'medido': v.hallazgo.medido - limite + base, 'umbral': base, 'unidad': v.regla.unidad,
                'ubicacion_mm': list(v.hallazgo.donde or (0, 0, 0)), 'caras': list(v.hallazgo.caras),
                'operacion': v.hallazgo.extra.get('operacion')}

    def _revision_final(self):
        self._revisar(final=True)

    def _revisar(self, conservar_consejo=False, final=False):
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
            p = d.allParameters.itemByName(self._reversible['parametro'])
            if self._reversible['documento'] != d.parentDocument.name or not p or p.expression != self._reversible['a']:
                self._reversible = e['reversible'] = None
        inicio = time.perf_counter()
        self._firma = firma(d)   # antes de medir: si algo falla, no se reintenta en bucle
        ctx, res = self._evaluar(d, final)
        grupos = agrupar(res.violaciones)
        self._violaciones = [g[0] for g in grupos]   # una por grupo; las demás se corrigen igual
        tokens = {f.tempId: f.entityToken for b in d.rootComponent.bRepBodies for f in b.faces} \
            if self._violaciones else {}
        self._tokens = [[tokens[i] for v in g for i in v.hallazgo.caras if i in tokens] for g in grupos]
        try:
            origen = self.c.origen_de_caras(d)[0] if res.violaciones else {}
        except Exception:
            origen = {}   # sin historial no hay operación de origen
        items = []
        for g, t in zip(grupos, self._tokens):
            nombres = [n for v in g for i in v.hallazgo.caras for n in origen.get(i, ())]
            item = dict(self._item(g[0]), veces=len(g), caras=len(t))
            item['operacion'] = item['operacion'] or ', '.join(dict.fromkeys(nombres)) or None
            items.append(item)
        ms = round((time.perf_counter() - inicio) * 1000)
        mensaje = ('Revisión final. ' if final else '') + cuenta(res.violaciones)
        if res.fallos:
            mensaje += '. No corrieron: ' + ', '.join(r for r, _ in res.fallos)
        if res.omitidas:
            mensaje += '. Corrige la topología para revisar el resto'
        if e['auto'] and ms > self.pausa_ms:
            e['auto'] = False
            mensaje += '. Tardó {} ms: pasé a revisión manual'.format(ms)
        e.update(documento=d.parentDocument.name, ms=ms, mensaje=mensaje, no_medido=ctx.get('no_medido', []),
                 items=items)
        try:
            self.anotar({'documento': e['documento'], 'marcador': self._firma[1], 'ms': ms, 'final': final,
                         'avisos': [[i['regla'], i['nivel'], i['operacion'], i['veces']] for i in items]})
        except Exception:
            pass   # el registro es para medir después: si no se puede escribir, la revisión sigue

    def _item(self, v):
        r = v.resumen()
        if v.regla.id == 'topologia':
            texto = TOPOLOGIA[r['tipo']][0]
        elif es_esquina_viva(v):
            texto = 'Esquina interna {}: una fresa siempre deja radio'.format(
                'sin redondear' if v.hallazgo.sin_terminar else 'viva')
        else:
            texto = TEXTOS[v.regla.id].format(**r)
        detalle = '' if v.regla.id == 'topologia' else 'Mide {:g}, se pide {} {:.4g} {}'.format(
            r['medido'], 'al menos' if v.regla.sentido == 'min' else 'como máximo', self._objetivo(v), v.regla.unidad)
        return {'regla': v.regla.id, 'nivel': v.nivel, 'texto': texto, 'detalle': detalle,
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

    # -------------------------------------------------------------- umbrales

    def _configurar(self, texto):
        """Lo que escribió el diseñador, a traducir en segundo plano. No cambia nada todavía."""
        texto = texto.strip()[:500]
        if not texto:
            return
        self.estado['config'] = {'fase': 'pensando', 'texto': texto}
        vigentes = self.umbrales
        self._lectura = self.traductor.pedir(lambda: configurar(self.modelo, texto, vigentes))

    def _umbrales(self, version, respuesta):
        """Llegó la traducción, ya revisada por el motor: se muestra con su efecto y se espera la aprobación."""
        config = self.estado['config']
        if version != self._lectura or not config:
            return
        if 'ajustes' not in respuesta:   # error inesperado en el hilo: que el panel no se quede esperando
            respuesta = {'ajustes': {}, 'dudas': [], 'fuente': 'motor',
                         'rechazos': ['no pude leer el texto ({})'.format(respuesta.get('error'))]}
        self._lectura, self._propuestos = None, respuesta['ajustes']
        config.update(fase='propuesta' if self._propuestos else 'nada', rechazos=respuesta['rechazos'],
                      dudas=respuesta['dudas'], fuente=respuesta['fuente'],
                      cambios=comparar(self.umbrales, self._propuestos), efecto='')
        d = self.obtener_diseno()
        if self._propuestos and d:
            ctx, antes = self._evaluar(d)
            despues = evaluar(ctx, self.reglas, con_ajustes(self.umbrales, self._propuestos))
            a, b = ('ninguna alerta' if not vs else cuenta(vs).replace(', ', ' y ')
                    for vs in ([v for v in r.violaciones if v.nivel != 'pendiente'] for r in (antes, despues)))
            config['efecto'] = 'En esta pieza no cambia nada.' if a == b else 'En esta pieza: de {} a {}.'.format(a, b)

    def _aceptar_umbrales(self):
        config = self.estado['config']
        if config and config['fase'] == 'propuesta':
            self._fijar(dict(self.ajustes, **self._propuestos))

    def _descartar_umbrales(self):
        self.traductor.cancelar()
        self._lectura, self._propuestos, self.estado['config'] = None, {}, None

    def _restablecer_umbrales(self):
        self._fijar({})

    def _fijar(self, ajustes):
        self._descartar_umbrales()
        self.ajustes = revisar_ajustes(self.base, ajustes)[0]   # lo que volvió al valor del perfil deja de ser ajuste
        self.umbrales = con_ajustes(self.base, self.ajustes)
        self.estado['umbrales'] = tabla(self.umbrales, self.ajustes)
        self._revisar()
        self.guardar(self.ajustes)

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

    def _ensayar(self, d, trabajo, despues):
        """Corre 'trabajo' (mueve parámetros), descarta los cambios y sigue con despues(diseño, resultado)."""
        e = self._ensayo = {'listo': False, 'huella': self.c.huella_del_diseno(d), 'despues': despues}

        def probar():
            inicio = time.perf_counter()
            try:
                e['resultado'] = trabajo()
            except Exception as error:
                e['error'] = error
            consejo = self.estado['consejo']
            consejo['ms_pruebas'] = consejo.get('ms_pruebas', 0) + round((time.perf_counter() - inicio) * 1000)

        def al_terminar():
            e['listo'] = True
            self.despertar()
        try:
            self.ensayar(probar, al_terminar)
        except Exception:
            self._ensayo = None
            raise

    def _cerrar_ensayo(self):
        e, self._ensayo = self._ensayo, None
        d = self.obtener_diseno()
        if not d or self.c.huella_del_diseno(d) != e['huella']:
            self._revisar()
            self.estado['mensaje'] = ('ATENCIÓN: después de probar, la pieza no quedó igual. Si no la cambiaste tú, '
                                      'usa Deshacer (Ctrl+Z). ' + self.estado['mensaje'])
            return
        self._firma = firma(d)
        if 'error' in e:
            raise e['error']
        if 'resultado' not in e:
            self.estado['consejo'].update(fase='error', texto='Otro comando interrumpió la prueba. Vuelve a intentar.')
            return
        e['despues'](d, e['resultado'])

    def _aconsejar(self, revision, i):
        if revision != self.estado['revision'] or not 0 <= i < len(self._violaciones):
            return
        v = self._violaciones[i]
        self.asesor.cancelar()
        self._pedido = None
        if v.regla.id == 'topologia' or es_esquina_viva(v):   # no hay parámetro que mover: basta el motor
            self.estado['consejo'] = {'i': i, 'fase': 'sin_parametro', 'texto': self._consejo_fijo(v)}
            return
        d = self._diseno_vigente()
        if not d:
            return
        self.estado['consejo'] = {'i': i, 'fase': 'probando', 'texto': 'Probando qué parámetros la corrigen…'}
        self._ensayar(d, lambda: self._sensibilidad(d, self._plana(v)), self._elegir)

    def _elegir(self, d, filas):
        """Con los parámetros que sirven ya medidos, el modelo elige uno en segundo plano."""
        consejo = self.estado['consejo']
        v, self._filas = self._violaciones[consejo['i']], filas
        if not filas:
            consejo.update(fase='sin_parametro', texto='Ninguna cota con valor directo la corrige. '
                           + self._consejo_fijo(v))
            return
        candidatos = []
        for f in filas:
            p = d.allParameters.itemByName(f['parametro'])
            candidatos.append({'parametro': p.name, 'accion': 'aumentar' if self._sube(v, f) else 'reducir',
                               'valor': p.expression, 'comentario': p.comment, 'operacion': self._origen(p),
                               'cambio_por_1pct': f['por_1pct']})
        nombres = [c['parametro'] for c in candidatos]
        consejo.update(fase='pensando', candidatos=nombres, texto='Eligiendo entre: ' + ', '.join(nombres))
        violacion = dict(v.resumen(), que_pasa=self._item(v)['texto'])
        self._pedido = self.asesor.pedir(lambda: asesorar(self.modelo, violacion, candidatos))

    def _consejo_fijo(self, v):
        if v.regla.id == 'topologia':
            return TOPOLOGIA[v.hallazgo.extra['tipo']][1]
        if es_esquina_viva(v):
            r = self._objetivo(v)
            return ('Agrega un redondeo de al menos R{:.3g} mm en esa arista. Si ya tiene uno, no cabe: en una ranura '
                    'hacen falta al menos {:.3g} mm de ancho.').format(r, 2 * r)
        if v.regla.medir is MIDE_RADIOS and v.regla.sentido == 'min':
            return '{} En una ranura hacen falta al menos {:.3g} mm de ancho.'.format(
                CONSEJOS[v.regla.id], 2 * self._objetivo(v))
        return CONSEJOS[v.regla.id]

    def _sensibilidad(self, d, violacion):
        """Cotas y parámetros que acercan la medida a su límite, el más influyente primero.

        Primero se sigue la cadena cara -> operación -> cotas. Los parámetros de usuario que no salen de ahí
        también se prueban: el límite puede depender de otra operación (el fondo que exige el radio)."""
        try:
            r = self.c.rastrear_por_caras(d, dict(violacion))
            nombres = r.get('cotas', []) + r['parametros_de_usuario']
        except Exception:
            nombres = []   # el rastreo por caras no cubre todas las operaciones
        propios = self._editables(d, nombres)
        ya = {p.name for p in propios}
        resto = [p for p in d.userParameters if es_directo(p.expression) and p.name not in ya]
        # cada parámetro cuesta un recálculo: si son muchos, primero los de la cadena
        grupos = [propios + resto] if len(propios) + len(resto) <= TODOS else [propios, resto]
        for grupo in grupos:
            filas = self.c.rastrear_por_sensibilidad(SimpleNamespace(userParameters=grupo),
                                                     lambda: self._medir(d, violacion['umbral']), violacion)
            filas = [f for f in filas if f['efecto'] == 'mueve']
            if filas:
                return filas
        return []

    @staticmethod
    def _editables(d, nombres):
        """Los parámetros con valor directo detrás de esos nombres: de una fórmula se sube a lo que la alimenta."""
        cola, vistos, salida = deque(nombres), set(), []
        while cola:
            nombre = cola.popleft()
            p = None if nombre in vistos else d.allParameters.itemByName(nombre)
            vistos.add(nombre)
            if not p:
                continue
            if es_directo(p.expression):
                salida.append(p)
            else:
                cola.extend(q.name for q in p.dependencyParameters)
        return salida

    def _origen(self, p):
        """La operación o el boceto de una cota. Un parámetro de usuario no tiene."""
        return self.c.nombre_creador(getattr(p, 'createdBy', None))

    def _tras_probar(self, d, huella):
        """Devolver el valor no garantiza la misma pieza (demo 09): se compara con la huella anterior."""
        self._firma = firma(d)
        if self.c.huella_del_diseno(d) == huella:
            return True
        self._revisar()
        self.estado['mensaje'] = ('ATENCIÓN: al devolver los parámetros la pieza no quedó igual. '
                                  'Usa Deshacer (Ctrl+Z) hasta recuperarla. ' + self.estado['mensaje'])
        return False

    def _consejo(self, version, respuesta):
        """Llegó la elección del modelo: el motor calcula el valor y lo verifica."""
        if version != self._pedido or not self.estado['consejo']:
            return
        self._pedido = None
        d = self._diseno_vigente()
        if not d:
            if self.estado['consejo']:
                self.estado['consejo'].update(fase='error', texto=self.estado['mensaje'])
            return
        self._proponer(d, respuesta, sorted(self._filas, key=lambda f: f['parametro'] != respuesta['parametro']))

    def _proponer(self, d, respuesta, filas):
        """Prueba el elegido y, si no sirve, los demás. Un ensayo por parámetro: cada uno parte de la pieza intacta."""
        consejo, elegido = self.estado['consejo'], respuesta['parametro']
        v, resto = self._violaciones[consejo['i']], filas[1:]

        def seguir(d, propuesta):
            if not propuesta and resto:
                self._proponer(d, respuesta, resto)
            elif not propuesta:
                consejo.update(fase='sin_parametro', texto='Probé {}: no se resuelve sin romper otra regla. {}'.format(
                    ' y '.join(f['parametro'] for f in self._filas), self._consejo_fijo(v)))
            else:
                otro = propuesta['parametro'] != elegido
                origen = self._origen(d.allParameters.itemByName(propuesta['parametro']))
                consejo.update(propuesta, fase='propuesta', fuente='motor' if otro else respuesta['fuente'],
                               texto='Cambiar {}{} de {} a {}'.format(
                                   propuesta['parametro'], ' ({})'.format(origen) if origen else '',
                                   propuesta['de'], propuesta['a']),
                               explicacion='{} no lo resolvía sin romper otra regla.'.format(elegido) if otro
                               else respuesta.get('explicacion') or 'Es el parámetro que más mueve esta medida.')
        self._ensayar(d, lambda: self._probar(d, v, filas[0]), seguir)

    def _probar(self, d, v, fila):
        """Calcula el valor, lo aplica, mide y lo devuelve. None si no resuelve o rompe algo."""
        plana, ultimas, avisaba = self._plana(v), [], set(self.c.aviso_de_fusion(d))
        previas = self._medir(d, plana['umbral'])

        def medir():
            ultimas[:] = self._medir(d, plana['umbral'])
            return ultimas
        r = self.c.sugerir_correccion(d, medir, plana, fila, previas)
        if not r or not r['resuelve'] or set(r.get('avisos_de_fusion') or ()) - avisaba:
            return None
        ok, avisos = self._comparar(previas, ultimas, v.regla.id)
        if not ok:
            return None
        limpio = redondear(r['a'], self._sube(v, fila))
        if limpio:   # nadie acota 2.0564371 mm; el valor redondeado también se verifica
            p = d.allParameters.itemByName(r['parametro'])
            try:
                p.expression = limpio
                ok, otros = self._comparar(previas, self._medir(d), v.regla.id)
                if ok and not set(self.c.aviso_de_fusion(d)) - avisaba:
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
        p, huella, previas = d.allParameters.itemByName(consejo['parametro']), self.c.huella_del_diseno(d), self._medir(d)
        avisaba = set(self.c.aviso_de_fusion(d))   # solo cuentan las advertencias que cause este cambio
        try:
            p.expression = consejo['a']
            ok = self._comparar(previas, self._medir(d), regla)[0] and not set(self.c.aviso_de_fusion(d)) - avisaba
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
        p = d.allParameters.itemByName(r['parametro']) if d and d.parentDocument.name == r['documento'] else None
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
