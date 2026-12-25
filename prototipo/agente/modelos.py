"""Los modelos que se pueden usar. Todos tienen el mismo método, así que se intercambian."""
import json
import urllib.error
import urllib.request


def turnos(pedido, ejemplos=()):
    """La conversación: ejemplos resueltos y al final el pedido. Lo que no es texto va como JSON."""
    def texto(x):
        return x if isinstance(x, str) else json.dumps(x, ensure_ascii=False)
    pares = [m for p, r in ejemplos for m in ({'role': 'user', 'content': texto(p)},
                                              {'role': 'assistant', 'content': texto(r)})]
    return pares + [{'role': 'user', 'content': texto(pedido)}]


class Modelo:
    def pedir(self, sistema, pedido, esquema, ejemplos=()):
        """Devuelve un dict que cumple 'esquema'. Lanza excepción si no puede."""
        raise NotImplementedError


class Respaldo(Modelo):
    """Sin modelo: el primer candidato, el que más mueve la medida. Es la vara a superar."""

    def pedir(self, sistema, pedido, esquema, ejemplos=()):
        return {'parametro': pedido['candidatos'][0]['parametro'], 'explicacion': ''}


class Ollama(Modelo):
    """Modelo local. No probado: Ollama no está instalado en esta PC."""

    def __init__(self, modelo='qwen3.5:4b', url='http://localhost:11434'):
        self.modelo, self.url = modelo, url

    def pedir(self, sistema, pedido, esquema, ejemplos=()):
        cuerpo = {'model': self.modelo, 'stream': False, 'format': esquema, 'think': False,
                  'options': {'temperature': 0},
                  'messages': [{'role': 'system', 'content': sistema}] + turnos(pedido, ejemplos)}
        req = urllib.request.Request(self.url + '/api/chat', json.dumps(cuerpo).encode('utf-8'),
                                     {'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(json.load(r)['message']['content'])


class LMStudio(Modelo):
    """Modelo local servido por LM Studio (lms server start). Se nombra 'modelo' o 'modelo@puerto'."""

    CONTEXTO, DESCARGAR_TRAS_S = 4096, 1800

    def __init__(self, modelo='nvidia-nemotron-3-nano-4b', url=None, razonar=False):
        self.modelo, _, puerto = modelo.partition('@')
        self.url, self.razonar = url or 'http://127.0.0.1:' + (puerto or '1234'), razonar
        self.opciones = {}   # lo que recomiende cada fabricante: {'temperature': 1.0, 'top_p': 0.95}

    def _llamar(self, ruta, cuerpo=None, espera=120):
        datos = None if cuerpo is None else json.dumps(cuerpo).encode('utf-8')
        req = urllib.request.Request(self.url + ruta, datos, {'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=espera) as r:
            return json.load(r)

    def _cargar(self):
        """LM Studio carga solo, pero con un contexto enorme: ocupó 5.7 de los 6 GB de la GPU, que Fusion también
        usa. Se le pide antes con lo justo. Si esta API no está (versión vieja), que lo cargue como sepa."""
        try:
            modelos = self._llamar('/api/v1/models', espera=10)['models']
            if any(m['key'] == self.modelo and not m['loaded_instances'] for m in modelos):
                self._llamar('/api/v1/models/load', {'model': self.modelo, 'context_length': self.CONTEXTO,
                                                     'ttl_seconds': self.DESCARGAR_TRAS_S})
        except (urllib.error.HTTPError, ValueError, KeyError, TypeError):
            pass   # sin conexión no se atrapa: no hay a quién preguntarle

    def pedir(self, sistema, pedido, esquema, ejemplos=()):
        self._cargar()
        cuerpo = {'model': self.modelo, 'temperature': 0, 'max_tokens': 2000,
                  'messages': [{'role': 'system', 'content': sistema}] + turnos(pedido, ejemplos),
                  'response_format': {'type': 'json_schema',
                                      'json_schema': {'name': 'respuesta', 'strict': True, 'schema': esquema}}}
        if not self.razonar:   # tarda mucho más y no hace falta: el motor ya hizo el análisis
            cuerpo['reasoning_effort'] = 'none'
        cuerpo.update(self.opciones)
        return json.loads(self._llamar('/v1/chat/completions', cuerpo)['choices'][0]['message']['content'])


class Haiku(Modelo):
    """Claude Haiku 5.5 por la API. No probado: falta iniciar sesión (ant auth login) o una clave."""

    def __init__(self, modelo='claude-haiku-5-5'):
        import anthropic   # se importa aquí: sin la librería, los demás modelos siguen funcionando
        self.cliente, self.modelo = anthropic.Anthropic(), modelo

    def pedir(self, sistema, pedido, esquema, ejemplos=()):
        r = self.cliente.messages.create(
            model=self.modelo, max_tokens=2000, system=sistema,
            messages=turnos(pedido, ejemplos),
            output_config={'effort': 'low', 'format': {'type': 'json_schema', 'schema': esquema}})
        if r.stop_reason != 'end_turn':
            raise RuntimeError('stop_reason ' + str(r.stop_reason))
        return json.loads(next(b.text for b in r.content if b.type == 'text'))


def crear(nombre):
    """'respaldo', 'haiku', 'ollama:<modelo>' o 'lmstudio:<modelo>[@puerto]'."""
    clase, _, arg = nombre.partition(':')
    return {'respaldo': Respaldo, 'ollama': Ollama, 'lmstudio': LMStudio, 'haiku': Haiku}[clase](*([arg] if arg else []))
