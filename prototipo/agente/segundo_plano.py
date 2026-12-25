"""Corre el asesor en un hilo aparte para que Fusion no se congele.

El hilo NO puede tocar la API de Fusion: recibe datos ya extraídos y avisa con
'al_terminar'. En el add-in, 'al_terminar' solo debe llamar a
app.fireCustomEvent; el resultado se lee en el hilo principal.
"""
import threading

from .asesor import asesorar


class AsesorEnSegundoPlano:
    """Atiende solo el último pedido: si la pieza cambió, el consejo anterior ya no sirve."""

    def __init__(self, modelo, al_terminar):
        self._modelo, self._al_terminar = modelo, al_terminar
        self._cond = threading.Condition()
        self._pendiente, self._version, self._cerrado = None, 0, False
        self._hilo = threading.Thread(target=self._trabajar, daemon=True)
        self._hilo.start()

    def pedir(self, violacion, candidatos, notas=''):
        """Vuelve enseguida. Devuelve la versión, que acompaña al resultado."""
        with self._cond:
            self._version += 1
            self._pendiente = (self._version, violacion, candidatos, notas)
            self._cond.notify()
            return self._version

    def cancelar(self):
        """La pieza cambió: descarta lo pendiente y lo que esté en curso."""
        with self._cond:
            self._version += 1
            self._pendiente = None

    def cerrar(self, espera=1.0):
        """Llamar en stop(). No espera al modelo: el hilo es daemon y su resultado se descarta."""
        with self._cond:
            self._cerrado = True
            self._version += 1
            self._pendiente = None
            self._cond.notify()
        self._hilo.join(espera)

    def _trabajar(self):
        while True:
            with self._cond:
                while not (self._pendiente or self._cerrado):
                    self._cond.wait()
                if self._cerrado:
                    return
                version, *pedido = self._pendiente
                self._pendiente = None
            r = asesorar(self._modelo, *pedido)   # ya trae su respaldo si el modelo falla
            with self._cond:
                vigente = version == self._version
            if vigente:
                try:
                    self._al_terminar(version, r)
                except Exception:   # un aviso fallido no debe matar al hilo
                    pass
