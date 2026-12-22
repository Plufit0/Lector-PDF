# -*- coding: utf-8 -*-
"""
ayudante.py — el trabajo pesado, afuera de la ventana.

Dibujar una hoja, leer una foto (OCR), buscar en 300 hojas o guardar puede llevar
segundos. Antes lo hacía la propia ventana y, mientras tanto, no atendía ni el
mouse ni el teclado: eso era "se traba" (medido con .github/medir_trabas.py).
Ahora lo hace otro proceso y la ventana solo pide y recibe.

DECISIONES DE DISENO:

1. PROCESO Y NO HILO. PyMuPDF no admite dos hilos a la vez y, además, mientras
   dibuja no suelta a Python: con un hilo aparte la ventana se quedaba igual de
   dura (medido: 399 de 407 ms). Cada ayudante abre su propia copia del PDF.

2. DOS AYUDANTES (los crea App): uno dibuja y el otro lee, busca y guarda. Con uno
   solo, leer una foto dejaba esperando a la hoja que se quiere mirar.

3. TK SOLO SE TOCA DESDE SU HILO. Los hilos de acá solo mueven mensajes: lo que
   llega queda en una cola, y lo atiende la ventana cuando puede (atender).

4. SI EL AYUDANTE NO ARRANCA, SE TRABAJA COMO ANTES, dentro de la ventana: más
   lento, pero nunca queda una hoja sin mostrar. Si se cae a mitad de un pedido
   (un PDF roto), ese pedido vuelve con error y se arranca otro.

5. NO DEJAR EL PDF TOMADO. Windows no deja borrar ni reemplazar un archivo
   abierto: al cerrar un PDF se espera a que lo suelten, y al que sigue ocupado
   se lo corta (soltar).
"""

import collections
import os
import queue
import subprocess
import sys
import threading
import time
from multiprocessing import connection

import idiomas

AQUI = os.path.dirname(os.path.abspath(__file__))
VARIABLE = "LECTORPDF_AYUDANTE"     # por donde se le pasa a que conectarse
ARGUMENTO = "--ayudante"            # en el .exe: es el mismo programa, sin ventana
PLAZO_ARRANQUE = 10.0               # un antivirus puede demorar el primer arranque
MAX_CAIDAS = 4


class Fallo(Exception):
    """Un pedido que terminó mal. El texto es el del error original."""


# -------------------------------------------------------- el trabajo en si ----

FOTOS_GRANDES = 8e6     # pixeles: a partir de ahi vale la pena soltarlas


def _soltar_fotos():
    """PyMuPDF se guarda hasta 256 MB de fotos ya abiertas."""
    import pymupdf
    pymupdf.TOOLS.store_shrink(100)


def _fotos_grandes(doc, pno):
    try:
        return sum(i[2] * i[3] for i in doc[pno].get_images()) > FOTOS_GRANDES
    except Exception:
        return False

class Obrero:
    """Lo que sabe hacer el ayudante. No sabe nada de procesos: la ventana usa
    esta misma clase cuando no hay ayudante (decisión 4)."""

    MAX_LISTAS = 6

    def __init__(self):
        self.doc = None
        self._cual = None
        self._listas = {}
        self._con_fotos = None      # la ultima hoja dibujada que tenia fotos grandes

    def cerrar(self):
        self._listas.clear()
        doc, self.doc, self._cual = self.doc, None, None
        if doc is not None:
            doc.close()
            # Las fotos ya abiertas de ese PDF: hasta 256 MB que no sirven mas.
            import pymupdf
            pymupdf.TOOLS.store_shrink(100)

    def abrir(self, cual):
        """cual: (número de apertura, ruta, contraseña). El número cambia cada vez
        que la ventana vuelve a abrir el archivo (por ejemplo, al guardar encima)."""
        if cual != self._cual:
            import anotaciones
            self.cerrar()
            self.doc, _ = anotaciones.abrir_para_editar(cual[1], cual[2])
            self._cual = cual
        return self.doc

    def abrir_ya(self, cual):
        self.abrir(cual)            # sin devolverlo: un documento no viaja

    def trozo(self, cual, pno, zoom, caja):
        """Un pedazo de la hoja: ((x, y, ancho, alto), píxeles RGB)."""
        self.abrir(cual)
        if self._con_fotos is not None and self._con_fotos != pno:
            _soltar_fotos()         # las de la hoja que ya no se dibuja
            self._con_fotos = None
        if self._con_fotos is None and _fotos_grandes(self.doc, pno):
            self._con_fotos = pno
        return dibujar_trozo(self.doc, self._listas, pno, zoom, caja, self.MAX_LISTAS)

    def palabras(self, cual, pno, leer):
        """Las palabras de la hoja, o None si hay que leer la foto y leer=False."""
        import ocr
        pagina = self.abrir(cual)[pno]
        if leer:
            salida = [tuple(w) for w in ocr.palabras(pagina)]
            _soltar_fotos()
            return salida
        sabidas = ocr.sabidas(pagina)
        return None if sabidas is None else [tuple(w) for w in sabidas]

    def buscar(self, cual, texto, desde, hasta):
        """(aciertos, hojas que hay que leer de la foto) entre esas hojas."""
        import ocr
        doc = self.abrir(cual)
        aciertos, faltan = [], []
        for pno in range(desde, min(hasta, doc.page_count)):
            sabidas = ocr.sabidas(doc[pno])
            if sabidas is None:
                faltan.append(pno)
            else:
                aciertos += [(pno, par) for par in ocr.buscar(sabidas, texto)]
        return aciertos, faltan

    def guardar(self, origen, destino, marcas, clave, idioma):
        """Devuelve la lista de marcas que no se pudieron escribir (vacía = todo
        bien). Cualquier otro problema sale como error."""
        import anotaciones
        idiomas.set_idioma(idioma, persistir=False)
        self.cerrar()
        try:
            anotaciones.guardar(origen, destino, marcas, clave)
        except anotaciones.MarcasNoGuardadas as err:
            return list(err.fallos)
        return []


def dibujar_trozo(doc, listas, pno, zoom, caja, tope=6):
    """listas: las hojas ya interpretadas. Interpretar un plano cuesta tanto como
    dibujarlo, y es lo mismo para todos sus pedazos y para cualquier zoom."""
    import pymupdf
    lista = listas.pop(pno, None)
    if lista is None:
        lista = doc[pno].get_displaylist()
    listas[pno] = lista             # al final: la mas reciente
    while len(listas) > tope:
        del listas[next(iter(listas))]
    pix = lista.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=0,
                           clip=pymupdf.Rect(*(v / zoom for v in caja)))
    return (pix.x, pix.y, pix.width, pix.height), pix.samples


# ----------------------------------------------------- del lado del proceso --

def trabajar():
    """El proceso ayudante: atiende pedidos hasta que la ventana se va."""
    direccion, _, llave = os.environ.pop(VARIABLE).rpartition("|")
    con = connection.Client(direccion, authkey=bytes.fromhex(llave))
    obrero, cola = Obrero(), collections.deque()
    try:
        while True:
            while not cola or con.poll():
                n, que, datos = con.recv()
                if que == "olvidar":
                    cola = collections.deque(p for p in cola if p[0] not in datos)
                else:
                    cola.append((n, que, datos))
            n, que, datos = cola.popleft()
            pixeles = None
            try:
                valor, bien = getattr(obrero, que)(*datos), True
                if que == "trozo":
                    valor, pixeles = valor
            except Exception as err:        # noqa: BLE001 - lo informa la ventana
                valor, bien = "%s" % (err or type(err).__name__), False
            con.send((n, bien, valor, pixeles is not None))
            if pixeles is not None:
                con.send_bytes(pixeles)
    except (EOFError, OSError):
        pass                    # la ventana se cerró


# ------------------------------------------------------ del lado de la ventana --

class Ayudante:
    """Un ayudante visto desde la ventana. Todos los métodos se llaman desde el
    hilo de Tk, y los avisos (al) corren ahí mismo, dentro de atender o esperar."""

    def __init__(self):
        self._n = 0
        self._pedidos = {}          # número -> a quién avisar
        self._caidas = 0
        self._local = None          # Obrero, si hubo que trabajar sin ayudante
        self._proceso = None
        self._arrancar()

    # --- arranque y final ---

    def _arrancar(self):
        self._llegadas = queue.SimpleQueue()
        self._salidas = queue.SimpleQueue()
        self._conectado = threading.Event()
        self._nacio = time.monotonic()
        try:
            llave = os.urandom(24)
            oyente = connection.Listener(authkey=llave)
            entorno = dict(os.environ)
            entorno[VARIABLE] = "%s|%s" % (oyente.address, llave.hex())
            orden = [sys.executable, ARGUMENTO] if getattr(sys, "frozen", False) \
                else [sys.executable, os.path.abspath(__file__)]
            nada = subprocess.DEVNULL
            self._proceso = subprocess.Popen(
                orden, env=entorno, stdin=nada, stdout=nada, stderr=nada,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except Exception:           # noqa: BLE001 - decisión 4
            self._trabajar_aca()
            return
        threading.Thread(target=self._conectar, daemon=True, args=(
            oyente, self._llegadas, self._salidas, self._conectado)).start()

    @staticmethod
    def _conectar(oyente, llegadas, salidas, conectado):
        """Hilo que recibe. Otro hilo manda: si mandara la ventana, con el ayudante
        ocupado y el caño lleno se quedaría esperando ella."""
        try:
            con = oyente.accept()
            oyente.close()
            conectado.set()
        except Exception:           # noqa: BLE001
            llegadas.put(None)
            return

        def mandar():
            try:
                while True:
                    m = salidas.get()
                    if m is None:
                        return
                    con.send(m)
            except (OSError, ValueError):
                pass
        threading.Thread(target=mandar, daemon=True).start()
        try:
            while True:
                n, bien, valor, hay = con.recv()
                llegadas.put((n, bien, valor, con.recv_bytes() if hay else None))
        except Exception:           # noqa: BLE001 - se cerró o se cayó
            llegadas.put(None)
            salidas.put(None)
            con.close()

    def _trabajar_aca(self):
        self._cortar()
        self._local = Obrero()

    def _cortar(self):
        p, self._proceso = self._proceso, None
        if p is not None:
            try:
                p.kill()
                p.wait(3)
            except Exception:       # noqa: BLE001
                pass

    def terminar(self):
        """Al cerrar el programa. Se espera a que el proceso se vaya: en el .exe
        tiene tomada la carpeta temporal que hay que borrar."""
        self._pedidos.clear()
        self._cortar()
        if self._local is not None:
            self._local.cerrar()

    def soltar(self, plazo=0.15):
        """Que nadie tenga abierto el PDF (decisión 5)."""
        if self._local is not None:
            self._local.cerrar()
            return
        self.olvidar(list(self._pedidos))
        if self._conectado.is_set() and not self.esperar(self.pedir("cerrar"), plazo):
            self._cortar()
            self._pedidos.clear()
            self._arrancar()

    # --- pedidos ---

    def pedir(self, que, *datos, al=None):
        """Encarga un trabajo. al(bien, valor, pixeles) se llama al terminar."""
        self._n += 1
        self._pedidos[self._n] = al
        if self._local is not None:
            self._llegadas.put(self._hacer_aca(self._n, que, datos))
        else:
            self._salidas.put((self._n, que, datos))
        return self._n

    def _hacer_aca(self, n, que, datos):
        try:
            valor, pixeles = getattr(self._local, que)(*datos), None
            if que == "trozo":
                valor, pixeles = valor
            return n, True, valor, pixeles
        except Exception as err:    # noqa: BLE001
            return n, False, "%s" % (err or type(err).__name__), None

    def olvidar(self, numeros):
        """Ya no hacen falta: no se avisa y, si no empezaron, no se hacen."""
        numeros = [n for n in numeros if self._pedidos.pop(n, 0) != 0]
        if numeros and self._local is None:
            self._salidas.put((0, "olvidar", numeros))

    def ocupado(self):
        return bool(self._pedidos)

    def listo(self):
        """True si hay un proceso aparte y ya arrancó."""
        return self._local is None and self._conectado.is_set()

    def _recibir(self, m):
        if m is None:
            self._caido()
            return
        n, bien, valor, pixeles = m
        al = self._pedidos.pop(n, None)
        if al is not None:
            al(bien, valor, pixeles)

    def _caido(self):
        pendientes, self._pedidos = self._pedidos, {}
        self._caidas += 1
        conecto = self._conectado.is_set()
        self._cortar()
        if conecto and self._caidas < MAX_CAIDAS:
            self._arrancar()
        else:
            self._trabajar_aca()
        for al in pendientes.values():
            if al is not None:
                al(False, idiomas.t("ayudante_caido"), None)

    def _vigilar(self):
        """Un ayudante que nunca llegó a conectarse no manda aviso de caída."""
        if self._local is None and not self._conectado.is_set() and (
                self._proceso.poll() is not None
                or time.monotonic() - self._nacio > PLAZO_ARRANQUE):
            self._caido()

    def atender(self, tope=0.012):
        """Reparte lo que haya llegado, sin pasarse de 'tope' segundos."""
        fin = time.perf_counter() + tope
        while True:
            try:
                m = self._llegadas.get_nowait()
            except queue.Empty:
                self._vigilar()
                return
            self._recibir(m)
            if time.perf_counter() > fin:
                return

    def esperar(self, n, plazo):
        """Espera hasta 'plazo' segundos a que termine el pedido n. True si terminó."""
        fin = time.perf_counter() + plazo
        while n in self._pedidos:
            queda = fin - time.perf_counter()
            try:
                m = self._llegadas.get(timeout=max(0.0, min(queda, 0.25)))
            except queue.Empty:
                self._vigilar()
                if fin - time.perf_counter() <= 0:
                    return n not in self._pedidos
                continue
            self._recibir(m)
        return True


if __name__ == "__main__":
    trabajar()
