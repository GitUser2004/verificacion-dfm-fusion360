"""Motor de reglas. Python puro: no importa Fusion.

Recibe un contexto (dict con las mediciones ya extraídas de la pieza), una
lista de reglas y un perfil de umbrales, y devuelve las violaciones. No
modifica nada, no habla con el modelo de lenguaje y no tiene interfaz.
"""
from dataclasses import dataclass, field
from typing import Callable

TOL = 1e-6


@dataclass
class Hallazgo:
    """Lo que una regla mide en un lugar de la pieza."""
    medido: float
    caras: tuple = ()
    donde: tuple = None            # mm; para resaltar y reconocer la misma violación tras recalcular
    extra: dict = field(default_factory=dict)
    sin_terminar: bool = False     # quizá el diseñador todavía no llegó a hacerlo: es pendiente hasta la revisión final

    def __post_init__(self):
        self.caras = tuple(self.caras)
        self.donde = tuple(self.donde) if self.donde else None


@dataclass(eq=False)
class Regla:
    id: str
    medir: Callable                # contexto -> [Hallazgo]
    limite: Callable               # (perfil, Hallazgo) -> número
    sentido: str                   # 'min': debe ser >= límite; 'max': debe ser <= límite
    nivel: str                     # 'violacion' | 'aviso'
    respuesta: str                 # 'corregir' | 'elegir' | 'aconsejar' | 'preguntar'
    unidad: str = ''
    activa_con: frozenset = frozenset()   # tipos de operación que la disparan; vacío = siempre
    bloquea: bool = False          # si falla, las demás mediciones no son confiables


@dataclass
class Violacion:
    regla: Regla
    hallazgo: Hallazgo
    limite: float
    nivel: str                     # el de la regla, o 'pendiente'

    def texto(self):
        r, h = self.regla, self.hallazgo
        pide = '>=' if r.sentido == 'min' else '<='
        tipo = ' [{}]'.format(h.extra['tipo']) if 'tipo' in h.extra else ''
        return '{} {}{}: {:g} {} (se pide {} {:.4g})'.format(self.nivel, r.id, tipo, h.medido, r.unidad, pide, self.limite)

    def resumen(self):
        """Lo que ven el diseñador y el modelo de lenguaje."""
        r, h = self.regla, self.hallazgo
        return {'regla': r.id, 'nivel': self.nivel, 'respuesta': r.respuesta, 'sentido': r.sentido,
                'medido': round(h.medido, 4), 'umbral': round(self.limite, 4), 'unidad': r.unidad,
                'caras': list(h.caras), 'donde': h.donde, **h.extra}


@dataclass
class Resultado:
    violaciones: list = field(default_factory=list)
    fallos: list = field(default_factory=list)     # [(id de regla, mensaje)]
    omitidas: list = field(default_factory=list)   # ids de reglas que no corrieron


def aplicables(reglas, operacion=None):
    """Selector: con una operación, solo las reglas que ella puede afectar y las que corren siempre."""
    return [r for r in reglas if not operacion or not r.activa_con or operacion in r.activa_con]


def evaluar(contexto, reglas, perfil, operacion=None, terminada=False):
    """Con terminada=True (la revisión final), lo que quizá faltaba terminar ya cuenta como violación."""
    res, memo = Resultado(), {}
    # Las reglas que bloquean (topología) corren primero: si la pieza está rota,
    # el resto de las mediciones puede engañar. Una sin terminar no está rota.
    for r in sorted(aplicables(reglas, operacion), key=lambda r: not r.bloquea):
        if not r.bloquea and any(v.regla.bloquea and not v.hallazgo.sin_terminar for v in res.violaciones):
            res.omitidas.append(r.id)
            continue
        try:
            if r.medir not in memo:                 # una medición sirve a varias reglas
                memo[r.medir] = r.medir(contexto)
            for h in memo[r.medir]:
                lim = r.limite(perfil, h)
                falta = lim - h.medido if r.sentido == 'min' else h.medido - lim
                if falta > TOL:
                    nivel = 'pendiente' if h.sin_terminar and not terminada else r.nivel
                    res.violaciones.append(Violacion(r, h, lim, nivel))
        except Exception as e:                      # una regla rota no detiene a las demás
            res.fallos.append((r.id, repr(e)))
    res.violaciones = _una_por_lugar(res.violaciones)
    return res


def _una_por_lugar(violaciones):
    """Si dos reglas señalan el mismo hallazgo (aviso y violación), queda la más grave."""
    mejor = {}
    for v in violaciones:
        k = id(v.hallazgo)
        if k not in mejor or (mejor[k].regla.nivel == 'aviso' and v.regla.nivel == 'violacion'):
            mejor[k] = v
    return list(mejor.values())
