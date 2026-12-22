# -*- coding: utf-8 -*-
"""
medir_trabas.py — cuánto tiempo queda dura la ventana en cada acción.

    python .github/medir_trabas.py pdfs CARPETA              (arma los PDFs de prueba)
    python .github/medir_trabas.py medir PROGRAMA CARPETA SALIDA.json [PARTE...]
    python .github/medir_trabas.py tabla A.json B.json...    (una columna por versión)

PARTE: biblioteca, texto, fotos, escaneo, plano, memoria (sin nada, todas).
PROGRAMA es la carpeta donde está el lector.pyw a medir: así se comparan
versiones distintas con la misma vara. Todos los PDFs son inventados acá.

Qué se mide. Cada acción es una lista de gestos con su horario, como los haría una
persona: si la ventana está ocupada, los gestos que llegan mientras tanto se
juntan y se atienden de golpe, igual que en Windows. Dos números, en milisegundos:
  - pausa: la vez que más tardó la ventana en volver a estar libre y dibujada;
  - listo: desde el último gesto hasta que se ve el resultado final, nítido.
"""

import importlib.machinery
import importlib.util
import io
import json
import os
import random
import shutil
import sys
import tempfile
import time

PALABRAS = ("cada jugador elige una carta del mazo y la muestra al resto de la mesa "
            "antes de mover su ficha hasta el casillero siguiente").split()


# ---------------------------------------------------------- PDFs inventados --

def _texto(ruta, hojas):
    import pymupdf
    azar = random.Random(1)
    d = pymupdf.open()
    for n in range(hojas):
        p = d.new_page(width=595, height=842)
        lineas = ["Hoja %d. Reglas de la partida" % (n + 1)] + [
            " ".join(azar.choice(PALABRAS) for _ in range(15)) for _ in range(62)]
        p.insert_text((50, 50), lineas, fontsize=9)
    d.save(ruta, deflate=True)


def _imagenes(ruta, hojas, hacer):
    import pymupdf
    d = pymupdf.open()
    for n in range(hojas):
        b = io.BytesIO()
        hacer(n).save(b, "JPEG", quality=88)
        p = d.new_page(width=595, height=842)
        p.insert_image(p.rect, stream=b.getvalue(), keep_proportion=False)
    d.save(ruta)


def _foto(n):
    """Una foto de 24 megapíxeles, como las de un celular."""
    from PIL import Image
    r = [Image.effect_noise((53, 71), 40 + 12 * ((n + k) % 4)) for k in range(3)]
    grano = Image.effect_noise((1060, 1414), 9).resize((4242, 5656))
    lisa = Image.merge("RGB", r).resize((4242, 5656), Image.BICUBIC)
    return Image.blend(lisa, Image.merge("RGB", [grano] * 3), 0.25)


def _escaneo(n):
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("L", (2480, 3508), 250)
    letra, lapiz = ImageFont.load_default(size=44), ImageDraw.Draw(im)
    azar = random.Random(n)
    for y in range(200, 3300, 80):
        lapiz.text((200, y), " ".join(azar.choice(PALABRAS) for _ in range(14)), fill=20, font=letra)
    return im


def _plano(ruta, hojas):
    """Un plano: decenas de miles de líneas y curvas sueltas por hoja."""
    import pymupdf
    azar = random.Random(2)
    d = pymupdf.open()
    for _ in range(hojas):
        p = d.new_page(width=1190, height=842)
        partes = []
        for k in range(45000):
            x, y = azar.random() * 1190, azar.random() * 842
            partes.append("%.2f %.2f %.2f RG %.1f w %.1f %.1f m %.1f %.1f %.1f %.1f %.1f %.1f c S" % (
                azar.random(), azar.random(), azar.random(), 0.2 + azar.random(), x, y,
                x + 30, y, x, y + 30, x + azar.random() * 40, y + 20))
        x = d.get_new_xref()
        d.update_object(x, "<<>>")
        d.update_stream(x, "\n".join(partes).encode())
        p.set_contents(x)
    d.save(ruta, deflate=True)


def pdfs(carpeta):
    os.makedirs(carpeta, exist_ok=True)
    en = lambda n: os.path.join(carpeta, n)
    _texto(en("texto.pdf"), 300)
    _imagenes(en("fotos.pdf"), 8, _foto)
    _imagenes(en("escaneo.pdf"), 6, _escaneo)
    _plano(en("plano.pdf"), 4)
    os.makedirs(en("biblioteca"), exist_ok=True)
    for k in range(1500):
        with open(os.path.join(en("biblioteca"), "Apunte %04d.pdf" % k), "wb") as f:
            f.write(b"%PDF-1.4\n")


# ----------------------------------------------------------------- medición --

PARTES = ("biblioteca", "texto", "fotos", "escaneo", "plano", "memoria")


def cargar_programa(carpeta):
    ruta = os.path.join(carpeta, "lector.pyw")
    sys.path.insert(0, carpeta)
    spec = importlib.util.spec_from_file_location(
        "lector", ruta, loader=importlib.machinery.SourceFileLoader("lector", ruta))
    m = importlib.util.module_from_spec(spec)
    sys.modules["lector"] = m
    spec.loader.exec_module(m)
    for n in ("showerror", "showwarning", "showinfo"):
        setattr(m.messagebox, n, lambda *a, **k: print("CARTEL", a))
    m.messagebox.askyesno = lambda *a, **k: False
    m.messagebox.askyesnocancel = lambda *a, **k: False
    return m


def falta(app):
    """True si la ventana todavía debe algo (solo en versiones que avisan)."""
    v = app.visor
    return bool(v is not None and getattr(v, "trabajando", lambda: False)())


def correr(app, gestos, cola=0.25, tope=60.0):
    """Hace los gestos [(segundo, función)] y devuelve (pausa, listo) en ms."""
    t0 = time.perf_counter()
    gestos, fin = list(gestos), t0
    # Cada vuelta de la ventana es un latido, también las que da el programa por su
    # cuenta mientras espera algo: lo que importa es el hueco más largo.
    latido = {"ultimo": t0, "peor": 0.0}

    def update():
        type(app).update(app)
        ahora = time.perf_counter()
        latido["peor"] = max(latido["peor"], ahora - latido["ultimo"])
        latido["ultimo"] = ahora
    app.update = update
    ultimo = t0 + (gestos[-1][0] if gestos else 0.0)
    while True:
        a = time.perf_counter()
        while gestos and t0 + gestos[0][0] <= a:
            gestos.pop(0)[1]()
        app.update()
        b = time.perf_counter()
        if gestos or falta(app) or b - a > 0.02:
            fin = b
        elif b - max(fin, ultimo) > cola:
            break
        if b - t0 > tope:
            fin = b
            break
        time.sleep(0.001)
        latido["ultimo"] = time.perf_counter()
    del app.update
    return round(latido["peor"] * 1000), round(max(0.0, fin - ultimo) * 1000)


def memoria_mb(pid):
    """Memoria propia de un proceso, en MB."""
    if sys.platform != "win32":
        with open("/proc/%d/statm" % pid) as f:
            return int(f.read().split()[1]) * 4096 // 2 ** 20
    import ctypes
    from ctypes import wintypes

    class PMC(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("fallos", wintypes.DWORD)] + [
            (n, ctypes.c_size_t) for n in ("pico", "ws", "a", "b", "c", "d", "privada", "e")]
    m = PMC()
    m.cb = ctypes.sizeof(m)
    k = ctypes.windll.kernel32
    k.OpenProcess.restype = wintypes.HANDLE
    h = k.OpenProcess(0x410, False, pid)
    k.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
    k.K32GetProcessMemoryInfo(h, ctypes.byref(m), m.cb)
    k.CloseHandle(wintypes.HANDLE(h))
    return m.privada // 2 ** 20


def medir(programa, carpeta, salida, *partes):
    partes = partes or PARTES
    tmp = tempfile.mkdtemp(prefix="medir_")
    os.environ["LOCALAPPDATA"] = tmp            # no tocar nada recordado
    lector = cargar_programa(os.path.abspath(programa))
    if hasattr(lector, "memoria"):
        lector.memoria.ACTIVA = True
    en = lambda n: os.path.join(os.path.abspath(carpeta), n)
    res = {}

    def anotar(nombre, valor):
        res[nombre] = valor
        print("%-46s %s" % (nombre, valor), flush=True)

    app = lector.App()
    correr(app, [])
    b = app.biblioteca
    b.carpeta = tmp
    if "biblioteca" in partes:
        b.carpeta = en("biblioteca")
        anotar("Lista de 1500 PDFs: mostrarla", correr(app, [(0, b.refrescar)]))
        anotar("Lista de 1500 PDFs: filtrar escribiendo", correr(
            app, [(k * 0.12, lambda t="apunte"[:k + 1]: b.filtro.set(t)) for k in range(6)]))
        b.filtro.set("")

    def rueda(delta, ctrl=True):
        c = app.visor.canvas
        c.event_generate("<MouseWheel>", delta=delta, state=4 if ctrl else 0,
                         x=c.winfo_width() // 2, y=c.winfo_height() // 2)

    def raton(tipo, x, y, **k):
        # Con la hora de verdad: sin ella, Tk toma dos clics por un doble clic.
        k["time"] = int(time.perf_counter() * 1000) % 10 ** 9 + 10 ** 6
        c = app.visor.canvas
        c.event_generate(tipo, x=int(c.winfo_width() * x), y=int(c.winfo_height() * y), **k)

    def tecla(k):
        app.visor.canvas.focus_force()
        app.visor.canvas.event_generate("<%s>" % k)

    for nombre in [p for p in partes if p in ("texto", "fotos", "escaneo", "plano")]:
        origen = os.path.join(tmp, nombre + ".pdf")
        shutil.copy(en(nombre + ".pdf"), origen)
        N = nombre.capitalize() + ": "
        anotar(N + "abrir", correr(app, [(0, lambda: app.abrir_pdf(origen))]))
        v = app.visor
        # Pasar el mouse por una hoja recién abierta, sin apretar nada.
        anotar(N + "pasar el mouse", correr(app, [
            (k * 0.016, lambda k=k: raton("<Motion>", 0.4 + k * 0.004, 0.5)) for k in range(30)]))
        n = min(3, v.doc.page_count - 1)
        ida = [(k * 0.6, lambda: tecla("Next")) for k in range(n)]
        anotar(N + "pasar de hoja", correr(app, ida))
        anotar(N + "volver a hojas ya vistas", correr(
            app, [(t, lambda: tecla("Prior")) for t, _ in ida]))
        v.zoom_ancho()
        anotar(N + "Ctrl+rueda, 12 tirones", correr(app, [
            (k * 0.04, lambda: rueda(120)) for k in range(12)]))
        anotar(N + "leer con la rueda, con zoom", correr(app, [
            (k * 0.04, lambda: rueda(-120, False)) for k in range(12)]))
        v.zoom_ancho()
        correr(app, [])
        # Marcar: 60 trazos ya hechos, y mover uno.
        v.marcas[v.pno] = [{"tipo": "lapiz", "color": (1, 0, 0), "grosor": 2.0, "nombre": "",
                            "trazos": [[(60 + 7 * k + 3 * j, 60 + (j * k) % 70 + 5 * k)
                                        for j in range(40)]]} for k in range(60)]
        v.set_modo("dibujar")
        anotar(N + "dibujar un trazo", correr(app, [(0, lambda: raton("<ButtonPress-1>", .3, .5))] + [
            (.02 + k * 0.016, lambda k=k: raton("<B1-Motion>", .3 + k * .005, .5, state=0x100))
            for k in range(40)] + [(.7, lambda: raton("<ButtonRelease-1>", .5, .5, state=0x100))]))
        v.set_modo("seleccionar")
        v.seleccionar_todo()
        anotar(N + "mover marcas elegidas", correr(app, [
            (k * 0.03, lambda: tecla("Right")) for k in range(20)]))
        v._soltar_todo()
        if hasattr(v, "_escribir_borrador"):
            anotar(N + "borrador automático", correr(app, [(0, v._escribir_borrador)]))
        una, v.marcas[v.pno] = v.marcas[v.pno][:1], []
        v.render(0.0)
        anotar(N + "elegir texto arrastrando", correr(
            app, [(0, lambda: raton("<ButtonPress-1>", .3, .2))] + [
                (.02 + k * 0.016, lambda k=k: raton("<B1-Motion>", .3 + k * .006, .2 + k * .01,
                                                    state=0x100)) for k in range(50)] + [
                (.9, lambda: raton("<ButtonRelease-1>", .6, .7, state=0x100))]))

        v._soltar_todo()
        v.marcas[v.pno] = una
        if nombre == "escaneo":
            v.marcas[1], v.marcas[2] = [dict(una[0])], [dict(una[0])]
            v.ruta_guardado = origen + "-devolucion.pdf"
            anotar(N + "guardar con 2 hojas marcadas sin leer", correr(app, [(0, v.guardar)]))

        def buscar():
            v.abrir_busqueda()
            v.entrada_buscar.delete(0, "end")
            v.entrada_buscar.insert(0, "casillero")
            v.buscar(1)
        anotar(N + "buscar una palabra", correr(app, [(0, buscar)]))
        v.cerrar_busqueda()
        v.ruta_guardado = origen + "-devolucion.pdf"
        anotar(N + "guardar", correr(app, [(0, v.guardar)]))
        anotar(N + "cerrar", correr(app, [(0, app.volver_biblioteca)]))

    if "memoria" in partes:
        # Un rato largo: ir y venir por las hojas con fotos y con zoom.
        app.abrir_pdf(en("fotos.pdf"))
        correr(app, [])
        app.visor.zoom_ancho()
        mb = []
        for vuelta in range(16):
            for k in range(app.visor.doc.page_count):
                app.visor.ir_pagina(k)
                correr(app, [], cola=0.0)
            # La ventana y, en las versiones que los tienen, sus ayudantes.
            mb.append((memoria_mb(os.getpid()), sum(
                memoria_mb(a._proceso.pid) for a in getattr(app, "ayudantes", ()) if a._proceso)))
        for que, k in (("la ventana", 0), ("los ayudantes", 1)):
            anotar("Memoria de %s tras 1, 4, 8, 12 y 16 recorridas (MB)" % que,
                   [mb[n - 1][k] for n in (1, 4, 8, 12, 16)])
    app._soltar_visor()
    app.destroy()
    with open(salida, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    shutil.rmtree(tmp, ignore_errors=True)


def tabla(*archivos):
    """Cada argumento es una versión: un archivo, o varios unidos con comas."""
    datos = []
    for a in archivos:
        datos.append({})
        for parte in a.split(","):
            with open(parte, encoding="utf-8") as f:
                datos[-1].update(json.load(f))
    nombres = [os.path.splitext(os.path.basename(a.split(",")[0]))[0] for a in archivos]
    print("| Acción | " + " | ".join("%s: pausa / listo" % n for n in nombres) + " |")
    print("|---|" + "---:|" * len(nombres))
    for k in datos[-1]:
        celdas = []
        for d in datos:
            x = d.get(k)
            celdas.append("no tiene" if x is None else " / ".join(str(n) for n in x))
        print("| %s | %s |" % (k, " | ".join(celdas)))


if __name__ == "__main__":
    {"pdfs": pdfs, "medir": medir, "tabla": tabla}[sys.argv[1]](*sys.argv[2:])
