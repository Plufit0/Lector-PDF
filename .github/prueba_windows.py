# -*- coding: utf-8 -*-
"""
prueba_windows.py — lo que autotest.py no puede probar solo: el programa en un
Windows de verdad. Lo corre .github/workflows/windows.yml, no quien usa el programa.

    python .github/prueba_windows.py escala 150            (100, 125, 150...)
    python .github/prueba_windows.py capturas CARPETA 150  (mira cada pantalla)
    python .github/prueba_windows.py uso CARPETA NOMBRE COMANDO...
        abre el programa como lo abriría una persona (el .exe o pythonw), con un
        escaneo; dibuja con el mouse, guarda con Ctrl+S y revisa lo guardado.
    python .github/prueba_windows.py abre CARPETA NOMBRE COMANDO...
        solo comprueba que abre y cierra sin errores (el acceso directo).

Ninguna espera es fija: se pregunta hasta que pasa o se agota el plazo.
"""

import ctypes
import io
import os
import re
import subprocess
import sys
import time
import types

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ESCALAS = (100, 125, 150, 175, 200, 225, 250, 300, 350, 400, 450, 500)
ERRORES = os.path.join(os.environ.get("LOCALAPPDATA", ""), "LectorPDF",
                       "errores_de_la_ultima_sesion.txt")


def esperar_a(que, plazo, descripcion):
    fin = time.monotonic() + plazo
    while time.monotonic() < fin:
        r = que()
        if r:
            return r
        time.sleep(0.1)
    raise SystemExit("FALLA: no paso en %d s: %s" % (plazo, descripcion))


# --------------------------------------------------------- pantalla y escala --

def _pantalla(ancho, alto):
    class DEVMODE(ctypes.Structure):
        _fields_ = [("nombre", ctypes.c_wchar * 32), ("ver", ctypes.c_ushort * 2),
                    ("tam", ctypes.c_ushort), ("extra", ctypes.c_ushort),
                    ("campos", ctypes.c_uint32), ("varios", ctypes.c_byte * 16),
                    ("mas", ctypes.c_short * 5), ("forma", ctypes.c_wchar * 32),
                    ("logpixels", ctypes.c_ushort), ("bits", ctypes.c_uint32),
                    ("w", ctypes.c_uint32), ("h", ctypes.c_uint32),
                    ("resto", ctypes.c_uint32 * 10)]
    dm = DEVMODE()
    dm.tam = ctypes.sizeof(DEVMODE)
    dm.campos, dm.w, dm.h = 0x80000 | 0x100000, ancho, alto     # DM_PELSWIDTH | HEIGHT
    return ctypes.windll.user32.ChangeDisplaySettingsW(ctypes.byref(dm), 0)


def _escala(porciento):
    """Cambia la escala como el panel de Configuración, sin cerrar sesión.

    Windows no lo documenta: son los tipos -3 (leer) y -4 (poner) de
    DisplayConfig, y el valor va en pasos contados desde la escala recomendada.
    """
    u32 = ctypes.windll.user32
    n_caminos, n_modos = ctypes.c_uint32(), ctypes.c_uint32()
    u32.GetDisplayConfigBufferSizes(2, ctypes.byref(n_caminos), ctypes.byref(n_modos))
    caminos = (ctypes.c_byte * (72 * n_caminos.value))()
    modos = (ctypes.c_byte * (64 * n_modos.value))()
    r = u32.QueryDisplayConfig(2, ctypes.byref(n_caminos), caminos,
                               ctypes.byref(n_modos), modos, None)
    if r or not n_caminos.value:
        raise SystemExit("FALLA: Windows no informa la pantalla (codigo %d)" % r)
    fuente = bytes(caminos)[:12]            # LUID de la placa + número de salida

    def cabeza(tipo, tam):
        return tipo.to_bytes(4, "little", signed=True) + tam.to_bytes(4, "little") + fuente
    leer = ctypes.create_string_buffer(cabeza(-3, 32), 32)
    r = u32.DisplayConfigGetDeviceInfo(leer)
    minimo, actual, maximo = (int.from_bytes(leer.raw[k:k + 4], "little", signed=True)
                              for k in (20, 24, 28))
    print("escala: codigo %d, recomendada %d%%, actual %+d, permitidas %+d a %+d" % (
        r, ESCALAS[-minimo], actual, minimo, maximo))
    pasos = ESCALAS.index(porciento) + minimo
    poner = ctypes.create_string_buffer(
        cabeza(-4, 24) + pasos.to_bytes(4, "little", signed=True), 24)
    r = u32.DisplayConfigSetDeviceInfo(poner)
    print("poner %d%%: codigo %d" % (porciento, r))


def _medir():
    """Escala que ve un programa que se abre ahora (por eso, en otro proceso)."""
    return int(subprocess.check_output([sys.executable, "-c", (
        "import ctypes; ctypes.windll.shcore.SetProcessDpiAwareness(1);"
        "u=ctypes.windll.user32; d=u.GetDC(0);"
        "print(round(ctypes.windll.gdi32.GetDeviceCaps(d, 88) / 0.96))")]))


def escala(porciento):
    print("pantalla 1920x1080: codigo", _pantalla(1920, 1080))
    if _medir() != porciento:
        _escala(porciento)
    esperar_a(lambda: _medir() == porciento, 15, "escala al %d%%" % porciento)
    print("Windows %s, escala %d%%" % (sys.getwindowsversion()[:3], porciento))


# -------------------------------------------------------- documentos de prueba --

def documentos(carpeta):
    import pymupdf
    from PIL import Image, ImageDraw, ImageFont
    os.makedirs(carpeta, exist_ok=True)
    manual, foto = (os.path.join(carpeta, n) for n in ("Manual del juego.pdf", "Escaneo.pdf"))
    d = pymupdf.open()
    for i in range(3):
        p = d.new_page(width=595, height=842)
        p.insert_text((72, 90), "Capítulo %d: reglas de la partida" % (i + 1), fontsize=20)
        for k in range(12):
            p.insert_text((72, 140 + 45 * k), "Párrafo %d.%d — cada jugador elige una carta y "
                          "la muestra al resto." % (i + 1, k + 1), fontsize=12)
    d.save(manual)
    d.close()
    # Un escaneo girado, como los del celular: toda la hoja con texto, así un
    # trazo cae siempre sobre alguna palabra.
    im = Image.new("L", (1240, 1754), 255)
    letra = ImageFont.load_default(size=44)
    for y in range(120, 1650, 90):
        ImageDraw.Draw(im).text((120, y), "Perro amarillo corre rapido por la plaza",
                                fill=0, font=letra)
    b = io.BytesIO()
    im.rotate(270, expand=True).save(b, "PNG")
    d = pymupdf.open()
    p = d.new_page(width=842, height=595)
    p.insert_image(p.rect, stream=b.getvalue())
    p.set_rotation(270)
    d.save(foto)
    d.close()
    return manual, foto


# ------------------------------------------------------------------ capturas --

def capturas(carpeta, porciento):
    import importlib.machinery
    import importlib.util
    from PIL import ImageGrab
    os.makedirs(carpeta, exist_ok=True)
    sys.path.insert(0, RAIZ)
    ruta = os.path.join(RAIZ, "lector.pyw")
    cargador = importlib.machinery.SourceFileLoader("lector", ruta)
    lector = importlib.util.module_from_spec(
        importlib.util.spec_from_file_location("lector", ruta, loader=cargador))
    cargador.exec_module(lector)
    manual, foto = documentos(os.path.join(carpeta, "pdf"))
    lector.CARPETA_INICIAL = os.path.dirname(manual)
    app = lector.App()

    def correr(segundos=0.4):
        fin = time.monotonic() + segundos
        while time.monotonic() < fin:
            app.update()
            time.sleep(0.01)

    def captura(nombre):
        correr()
        ImageGrab.grab().save(os.path.join(carpeta, "%d-%s.png" % (porciento, nombre)))
        print("captura", nombre)

    def raton(x, y):
        return types.SimpleNamespace(x=int(x), y=int(y), state=0, delta=0)

    visto = app.winfo_fpixels("1i") / 0.96
    from tkinter import font as tkfont
    letra = tkfont.Font(app, font=("Segoe UI", 9)).actual("family")
    print("el programa ve la escala al %.0f%%, letra %s" % (visto, letra))
    app.attributes("-topmost", True)
    app.abrir_pdf(manual)
    correr()
    v = app.visor
    v.set_modo("seleccionar")
    ws = v._palabras_pagina()
    v._click(raton(*v._a_canvas(ws[8][0] + 1, ws[8][1] + 1)))
    v._arrastre(raton(*v._a_canvas(ws[13][2] - 1, ws[13][3] - 1)))
    v._soltar(raton(0, 0))
    captura("texto-elegido")
    v.resaltar_seleccion()
    rojo, azul = lector.COLORES[0][1], lector.COLORES[3][1]
    v._agregar({"tipo": "lapiz", "color": rojo, "grosor": 2.0, "trazos": [
        [(70 + 3 * k, 236 + (k % 2)) for k in range(60)]]})
    v._agregar({"tipo": "texto", "x": 300.0, "y": 262.0, "color": azul, "ancho": 220.0,
                "texto": "Acá falta decir qué pasa si dos jugadores empatan."})
    v.set_modo("seleccionar")
    v.seleccion = [len(v.marcas[0]) - 1]
    v.render()
    v._refrescar_panel()
    captura("nota-elegida")
    v._limpiar_seleccion()
    v.set_modo("texto")
    v._click(raton(v.canvas.winfo_width() // 2, v.canvas.winfo_height() * 2 // 3))
    v._editor.insert("1.0", "Nota a medio escribir")
    captura("escribiendo")
    v._cerrar_editor(confirmar=True)
    v.set_modo("seleccionar")
    v.toggle_lista()
    v.abrir_busqueda()
    v.entrada_buscar.insert(0, "jugador")
    v.buscar(1)
    captura("mis-marcas-y-buscar")
    v.cerrar_busqueda()
    v.toggle_lista()
    destino = manual[:-4] + "-devolucion.pdf"
    lector.filedialog.asksaveasfilename = lambda **kw: destino
    v.guardar()
    captura("guardado")
    v.dialogo_guardado.destroy()
    app.abrir_pdf(foto)
    correr()
    app.visor._agregar({"tipo": "texto", "x": 150.0, "y": 200.0, "color": rojo,
                        "texto": "Nota derecha sobre un escaneo girado"})
    captura("escaneo-girado")
    app.visor.firma_guardada = app.visor._firma()
    app.mostrar_ayuda()
    captura("ayuda")
    for w in app.winfo_children():
        if w.winfo_class() == "Toplevel":
            w.pestanas.select(1)
            captura("ayuda-atajos")
            w.destroy()
    app.mostrar_biblioteca(seleccionar=destino)
    captura("lista")
    # La ventana más chica que se permite: no se puede perder ningún botón.
    app.abrir_pdf(manual)
    app.state("normal")
    app.geometry("%dx%d+40+40" % app.minsize())
    captura("ventana-minima")
    app.destroy()
    if abs(visto - porciento) > 2 or letra != "Segoe UI":
        raise SystemExit("FALLA: se esperaba escala %d%% y letra Segoe UI" % porciento)
    _sin_errores()


# ----------------------------------------------- el programa desde afuera ------

def _ventanas():
    u32, salida = ctypes.windll.user32, []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def una(h, _):
        if u32.IsWindowVisible(ctypes.c_void_p(h)):
            b = ctypes.create_unicode_buffer(300)
            u32.GetWindowTextW(ctypes.c_void_p(h), b, 300)
            salida.append((h, b.value))
        return True
    u32.EnumWindows(una, None)
    return salida


def _ventana(patron, plazo=90):
    def buscar():
        for h, titulo in _ventanas():
            if "no pudo arrancar" in titulo:
                raise SystemExit("FALLA: el programa aviso que no pudo arrancar")
            if re.search(patron, titulo):
                return h, titulo
    return esperar_a(buscar, plazo, "ventana %r; hay %s" % (patron, _ventanas()))


def _teclas(*vks):
    for vk in vks:
        ctypes.windll.user32.keybd_event(vk, 0, 0, 0)
    for vk in reversed(vks):
        ctypes.windll.user32.keybd_event(vk, 0, 2, 0)


def _sin_errores():
    if os.path.exists(ERRORES):
        with open(ERRORES, encoding="utf-8") as f:
            print(f.read())
        raise SystemExit("FALLA: el programa anoto errores (arriba)")
    print("OK: sin errores anotados")


def _ayudantes():
    """Los procesos ayudantes que hay corriendo (ver ayudante.py)."""
    salida = subprocess.check_output(["powershell", "-NoProfile", "-Command", (
        "Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^(pythonw?|LectorPDF)[.]exe$'"
        " -and $_.CommandLine -match 'ayudante' } | ForEach-Object { $_.Name }")], text=True)
    return salida.split()


def usar(carpeta, nombre, comando, completo):
    from PIL import ImageGrab
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
    u32 = ctypes.windll.user32
    os.makedirs(carpeta, exist_ok=True)
    _, foto = documentos(os.path.join(carpeta, "pdf-" + nombre))
    idioma = os.path.join(os.path.dirname(ERRORES), "idioma.txt")
    if completo:
        # La primera vez sale en el idioma de Windows (aca, ingles); los carteles
        # que se esperan mas abajo estan en espanol.
        os.makedirs(os.path.dirname(idioma), exist_ok=True)
        with open(idioma, "w") as f:
            f.write("es")
    elif os.path.isdir(os.path.dirname(idioma)):
        print("(ya habia datos del programa:", os.listdir(os.path.dirname(idioma)), ")")

    def captura(que):
        time.sleep(0.6)     # que termine de dibujarse
        ImageGrab.grab().save(os.path.join(carpeta, "%s-%s.png" % (nombre, que)))

    t0 = time.monotonic()
    if comando[0].endswith(".lnk"):
        os.startfile(comando[0])
    else:
        subprocess.Popen(comando + ([foto] if completo else []))
    h, titulo = _ventana(r"Escaneo\.pdf.*Lector PDF" if completo else r"^Lector PDF  ")
    print("OK: abrio en %.1f s: %s" % (time.monotonic() - t0, titulo))
    esperar_a(lambda: len(_ayudantes()) >= 2, 30, "que arranquen los dos ayudantes")
    print("OK: ayudantes andando:", _ayudantes())
    u32.SetForegroundWindow(ctypes.c_void_p(h))
    captura("abierto")
    if completo:
        # Como una persona: D (Dibujar), un trazo con el mouse y Ctrl+S.
        x, y = u32.GetSystemMetrics(0) // 2, u32.GetSystemMetrics(1) // 2
        u32.SetCursorPos(x - 150, y)
        _teclas(0x44)
        time.sleep(0.3)
        u32.mouse_event(2, 0, 0, 0, 0)
        for k in range(30):
            u32.SetCursorPos(x - 150 + 10 * k, y + k % 3)
            time.sleep(0.01)
        u32.mouse_event(4, 0, 0, 0, 0)
        _ventana(r"^\* Escaneo\.pdf", 10)
        captura("dibujado")
        _teclas(0x11, 0x53)
        _ventana("^Guardar devoluci", 15)
        captura("guardar-como")
        _teclas(0x0D)
        destino = foto[:-4] + "-devolucion.pdf"
        _ventana("^Guardado$", 60)
        captura("guardado")
        _teclas(0x0D)
        import pymupdf
        d = pymupdf.open(destino)
        texto = " ".join(p.get_text() for p in d).lower()
        dibujos = sum(1 for p in d for a in p.annots() or [] if a.type[1] == "Ink")
        d.close()
        # La hoja original es una foto: si la guia cita alguna de sus palabras,
        # la leyo el OCR que viaja adentro del programa.
        leidas = re.findall("perro|amarillo|rapido|plaza", texto)
        if dibujos != 1 or not leidas:
            raise SystemExit("FALLA: la devolucion tiene %d dibujos y dice %r"
                             % (dibujos, texto))
        print("OK: guardo el dibujo y el OCR leyo lo que hay debajo:", sorted(set(leidas)))
        h, _ = _ventana(r"^Escaneo\.pdf", 10)
    u32.PostMessageW(ctypes.c_void_p(h), 0x10, None, None)      # la cruz de cerrar
    esperar_a(lambda: not [t for _, t in _ventanas() if "Lector PDF" in t], 15, "que cierre")
    esperar_a(lambda: not _ayudantes(), 15, "que se vayan los ayudantes")
    print("OK: cerro, y no quedo ningun ayudante")
    if not completo:
        with open(idioma) as f:
            elegido = f.read()
        lengua = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        if elegido != ("es" if lengua & 0x3FF == 0x0A else "en"):
            raise SystemExit("FALLA: Windows en 0x%04x y arranco en %r" % (lengua, elegido))
        print("OK: la primera vez arranco en el idioma de Windows:", elegido)
    _sin_errores()


if __name__ == "__main__":
    que, resto = sys.argv[1], sys.argv[2:]
    if que == "escala":
        escala(int(resto[0]))
    elif que == "capturas":
        capturas(resto[0], int(resto[1]))
    elif que in ("uso", "abre"):
        usar(resto[0], resto[1], resto[2:], que == "uso")
    else:
        raise SystemExit(__doc__)
