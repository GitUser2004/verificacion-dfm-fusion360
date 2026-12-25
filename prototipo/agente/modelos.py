"""Los modelos que puede usar el asesor. Todos tienen el mismo método, así que se intercambian."""
import json
import urllib.request


class Modelo:
    def pedir(self, sistema, pedido, esquema):
        """Devuelve un dict que cumple 'esquema'. Lanza excepción si no puede."""
        raise NotImplementedError


class Respaldo(Modelo):
    """Sin modelo: el primer candidato, el que más mueve la medida. Es la vara a superar."""

    def pedir(self, sistema, pedido, esquema):
        return {'parametro': pedido['candidatos'][0]['parametro'], 'explicacion': ''}


class Ollama(Modelo):
    """Modelo local. No probado: Ollama no está instalado en esta PC."""

    def __init__(self, modelo='qwen3.5:4b', url='http://localhost:11434'):
        self.modelo, self.url = modelo, url

    def pedir(self, sistema, pedido, esquema):
        cuerpo = {'model': self.modelo, 'stream': False, 'format': esquema, 'think': False,
                  'options': {'temperature': 0},
                  'messages': [{'role': 'system', 'content': sistema},
                               {'role': 'user', 'content': json.dumps(pedido, ensure_ascii=False)}]}
        req = urllib.request.Request(self.url + '/api/chat', json.dumps(cuerpo).encode('utf-8'),
                                     {'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(json.load(r)['message']['content'])


class LMStudio(Modelo):
    """Modelo local servido por LM Studio (lms server start). Se nombra 'modelo' o 'modelo@puerto'."""

    def __init__(self, modelo='nvidia-nemotron-3-nano-4b', url=None, razonar=False):
        self.modelo, _, puerto = modelo.partition('@')
        self.url, self.razonar = url or 'http://localhost:' + (puerto or '1234'), razonar

    def pedir(self, sistema, pedido, esquema):
        cuerpo = {'model': self.modelo, 'temperature': 0, 'max_tokens': 2000,
                  'messages': [{'role': 'system', 'content': sistema},
                               {'role': 'user', 'content': json.dumps(pedido, ensure_ascii=False)}],
                  'response_format': {'type': 'json_schema',
                                      'json_schema': {'name': 'consejo', 'strict': True, 'schema': esquema}}}
        if not self.razonar:   # tarda el triple y no hace falta: el motor ya hizo el análisis
            cuerpo['reasoning_effort'] = 'none'
        req = urllib.request.Request(self.url + '/v1/chat/completions', json.dumps(cuerpo).encode('utf-8'),
                                     {'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(json.load(r)['choices'][0]['message']['content'])


class Haiku(Modelo):
    """Claude Haiku 5.5 por la API. No probado: falta iniciar sesión (ant auth login) o una clave."""

    def __init__(self, modelo='claude-haiku-5-5'):
        import anthropic   # se importa aquí: sin la librería, los demás modelos siguen funcionando
        self.cliente, self.modelo = anthropic.Anthropic(), modelo

    def pedir(self, sistema, pedido, esquema):
        r = self.cliente.messages.create(
            model=self.modelo, max_tokens=2000, system=sistema,
            messages=[{'role': 'user', 'content': json.dumps(pedido, ensure_ascii=False)}],
            output_config={'effort': 'low', 'format': {'type': 'json_schema', 'schema': esquema}})
        if r.stop_reason != 'end_turn':
            raise RuntimeError('stop_reason ' + str(r.stop_reason))
        return json.loads(next(b.text for b in r.content if b.type == 'text'))


def crear(nombre):
    """'respaldo', 'haiku', 'ollama:<modelo>' o 'lmstudio:<modelo>[@puerto]'."""
    clase, _, arg = nombre.partition(':')
    return {'respaldo': Respaldo, 'ollama': Ollama, 'lmstudio': LMStudio, 'haiku': Haiku}[clase](*([arg] if arg else []))
