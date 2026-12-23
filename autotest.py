# -*- coding: utf-8 -*-
"""
autotest.py — prueba el programa entero sin que nadie tenga que hacer clic.

Abre la ventana de verdad, simula trazos y notas sobre un PDF de prueba,
guarda, vuelve a abrir lo guardado y comprueba que todo cayo donde debia.
Es la red de seguridad del programa: si algo de esto falla, la devolucion que
se mande va a llegar incompleta o corrida de lugar.

    python autotest.py
    python autotest.py trabas      (solo la parte que mide las pausas)
    python autotest.py principal | marcas | resto      (las otras partes, para
                                    correrlas a la vez en ventanas distintas)
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import importlib.machinery
import importlib.util

import pymupdf

AQUI = os.path.dirname(os.path.abspath(__file__))
# El programa es para Windows, pero la prueba tambien corre en Linux (con una
# pantalla virtual). Lo que es propio de Windows ahi se saltea, avisando.
WINDOWS = sys.platform == "win32"
sys.path.insert(0, AQUI)
import anotaciones as A
import guia as G

# lector.pyw no se puede importar con import normal por la extension. El
# cargador va explicito: fuera de Windows ".pyw" no figura entre las extensiones
# de Python y, sin el, la prueba no arrancaba (por ejemplo en una nube Linux).
_spec = importlib.util.spec_from_file_location(
    "lector", os.path.join(AQUI, "lector.pyw"),
    loader=importlib.machinery.SourceFileLoader("lector", os.path.join(AQUI, "lector.pyw")))
lector = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lector)

fallos = []
hechos = []

# Ningun cuadro de dialogo puede frenar la prueba esperando un clic. Si el
# programa necesita mostrar uno, se anota y se sigue: un error que aparece en un
# cartel es igual de grave que uno que revienta, y asi la prueba lo cuenta.
dialogos = []


def _falso(nombre, devuelve=None):
    def f(*a, **kw):
        dialogos.append("%s: %s" % (nombre, " | ".join(str(x)[:160] for x in a)))
        return devuelve
    return f


lector.messagebox.showerror = _falso("showerror")
lector.messagebox.showwarning = _falso("showwarning")
lector.messagebox.showinfo = _falso("showinfo")
lector.messagebox.askyesno = _falso("askyesno", True)
lector.messagebox.askyesnocancel = _falso("askyesnocancel", True)


def check(condicion, descripcion, detalle=""):
    (hechos if condicion else fallos).append(descripcion + (("  -> " + detalle) if detalle and not condicion else ""))
    print(("  OK   " if condicion else "  FALLA ") + descripcion + (("  -> " + detalle) if detalle else ""))
    return bool(condicion)


def check_windows(condicion, descripcion, detalle=""):
    """Comprobacion de algo que solo existe en Windows (cursores, portapapeles)."""
    if WINDOWS:
        check(condicion, descripcion, detalle)
    else:
        print("  (salteada, es de Windows) " + descripcion)


CARTEL_GUARDADO = lector.DialogoGuardado     # probar_principal lo reemplaza
COLOR_VERDE = (0.18, 0.62, 0.27)


class Evento:
    """Un evento de mouse falso, con lo unico que miran los handlers."""

    def __init__(self, x, y, delta=0, state=0):
        self.x, self.y, self.delta, self.state = x, y, delta, state


def esperar(app, segundos):
    """Deja correr la ventana un ratito (para lo que se programa con after)."""
    fin = time.monotonic() + segundos
    while time.monotonic() < fin:
        app.update()
        time.sleep(0.01)


def pdf_de_prueba(ruta, paginas=3):
    d = pymupdf.open()
    for i in range(paginas):
        p = d.new_page(width=595, height=842)
        p.insert_text((72, 90), "PAGINA %d DEL MANUAL" % (i + 1), fontsize=20)
        p.insert_text((72, 300), "Parrafo tres punto dos sobre el anticheat", fontsize=11)
        p.insert_text((72, 500), "Segundo parrafo que habla de otra cosa", fontsize=11)
    d.save(ruta)
    d.close()


def peor_pausa(app, gestos, tope=90.0):
    """Hace los gestos [(segundo, funcion)] como los haria una persona (los que
    llegan con la ventana ocupada se juntan) y devuelve, en segundos, la vez que
    la ventana mas tardo en volver a atender, hasta que no quede nada pendiente."""
    gestos, latido = list(gestos), [time.perf_counter(), 0.0]
    t0 = quieta = latido[0]

    def update():       # tambien cuentan las vueltas que da el programa al esperar
        type(app).update(app)
        ahora = time.perf_counter()
        latido[1] = max(latido[1], ahora - latido[0])
        latido[0] = ahora
    app.update = update
    try:
        while time.perf_counter() - t0 < tope:
            while gestos and t0 + gestos[0][0] <= time.perf_counter():
                gestos.pop(0)[1]()
            app.update()
            if gestos or app.visor.trabajando():
                quieta = latido[0]
            elif latido[0] - quieta > 0.2:
                break
            time.sleep(0.001)
            latido[0] = time.perf_counter()
    finally:
        del app.update
    return latido[1]


def probar_trabas(app, tmp):
    """La ventana sigue atendiendo aunque el trabajo sea pesado (decision 12).

    El limite es holgado a proposito, para una maquina lenta: con el trabajo hecho
    en la ventana, cada una de estas pausas era de varios segundos.
    """
    print("\n== 25. La ventana no se traba ==")
    import io
    import random
    from PIL import Image, ImageDraw, ImageFont
    azar = random.Random(3)
    plano, escaneo = os.path.join(tmp, "plano.pdf"), os.path.join(tmp, "escaneo-pesado.pdf")
    d = pymupdf.open()
    for _ in range(3):
        p = d.new_page(width=1190, height=842)
        lineas = []
        for _ in range(40000):
            x, y = azar.random() * 1190, azar.random() * 842
            lineas.append("%.2f 0 .5 RG 1 w %.1f %.1f m %.1f %.1f %.1f %.1f %.1f %.1f c S" % (
                azar.random(), x, y, x + 30, y, x, y + 30, x + azar.random() * 40, y + 20))
        x = d.get_new_xref()
        d.update_object(x, "<<>>")
        d.update_stream(x, "\n".join(lineas).encode())
        p.set_contents(x)
    t0 = time.perf_counter()
    d[0].get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5))
    una = time.perf_counter() - t0
    d.save(plano)
    d.close()
    d = pymupdf.open()
    letra = ImageFont.load_default(size=44)
    for k in range(2):
        im = Image.new("L", (2480, 3508), 250)
        for y in range(200, 3300, 80):
            ImageDraw.Draw(im).text((200, y), "la ficha %d avanza al casillero siguiente de la "
                                    "mesa y espera su turno para jugar" % k, fill=20, font=letra)
        b = io.BytesIO()
        im.save(b, "JPEG")
        d.new_page(width=595, height=842).insert_image((0, 0, 595, 842), stream=b.getvalue())
    d.save(escaneo)
    d.close()
    LIMITE = 0.7

    def rapida(que, pausa):
        check(pausa < LIMITE, que, "peor pausa %.0f ms" % (pausa * 1000))

    print("  (dibujar una vez el plano lleva %.1f s en esta maquina)" % una)
    rapida("abrir un plano pesado", peor_pausa(app, [(0, lambda: app.abrir_pdf(plano))]))
    v = app.visor
    v.zoom_ancho()
    medio = (v.canvas.winfo_width() // 2, v.canvas.winfo_height() // 2)
    rapida("Ctrl+rueda, doce tirones seguidos", peor_pausa(app, [
        (k * 0.04, lambda: v._rueda(Evento(*medio, delta=120, state=4))) for k in range(12)]))
    fin = time.monotonic() + 60     # lo que no se ve llega despues
    while not v._hoja.completa() and time.monotonic() < fin:
        esperar(app, 0.05)
    check(v._hoja.completa() and not v.canvas.find_withtag("provisoria"),
          "y termina mostrando la hoja nitida, entera")
    v.zoom_pagina()
    rapida("pasar de hoja y volver", peor_pausa(app, [
        (0, lambda: v.ir_pagina(1)), (0.3, lambda: v.ir_pagina(2)), (0.6, lambda: v.ir_pagina(0))]))
    z = v.zoom
    entera = v.doc[0].get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False)
    suma = v._hoja.recorte((0, 0) + v._hoja.tam)
    from PIL import ImageChops
    distinta = ImageChops.difference(suma, Image.frombytes(
        "RGB", (entera.width, entera.height), entera.samples)).getextrema()
    check(max(m for _, m in distinta) < 60, "los pedazos arman la misma hoja", str(distinta))

    app.abrir_pdf(escaneo)
    v = app.visor
    peor_pausa(app, [])
    rapida("pasar el mouse por un escaneo", peor_pausa(app, [
        (k * 0.02, lambda k=k: v._al_mover_mouse(Evento(300 + 5 * k, 300))) for k in range(20)]))
    a, b = v._a_canvas(60, 60), v._a_canvas(400, 200)
    rapida("elegir texto en un escaneo que no se habia leido", peor_pausa(app, [
        (0, lambda: v._click(Evento(*a))), (0.02, lambda: v._arrastre(Evento(*b))),
        (0.04, lambda: v._soltar(Evento(*b)))]))
    check("casillero" in v._texto_sel and v.panel.winfo_manager(),
          "y el texto queda elegido cuando termina de leerlo", repr(v._texto_sel)[:60])
    v._limpiar_seleccion()
    v.marcas[1] = [{"tipo": "lapiz", "color": (1, 0, 0), "grosor": 2.0, "nombre": "",
                    "trazos": [[(60, 100), (300, 102)]]}]
    v.ruta_guardado = os.path.join(tmp, "escaneo-pesado-devolucion.pdf")
    rapida("guardar un escaneo que no se habia leido", peor_pausa(app, [(0, v.guardar)]))
    d = pymupdf.open(v.ruta_guardado)
    check(d.page_count == 3 and "casillero" in d[0].get_text(), "y la guia cita lo que dice la foto")
    d.close()

    # Cerrar un PDF suelta sus imagenes: antes cada uno dejaba decenas de MB
    # ocupados y, despues de abrir varios, el programa se arrastraba.
    viejo = v
    app.abrir_pdf(escaneo)
    v = app.visor
    peor_pausa(app, [])
    check(not viejo._hojas and not viejo._fotos, "un PDF cerrado no deja sus hojas en la memoria")

    # Un PDF que tumba al ayudante no deja la ventana sin hoja.
    for a in app.ayudantes:
        a._proceso.kill()
    v.ir_pagina(1)
    esperar(app, 0.3)
    peor_pausa(app, [])
    check(v._hoja.completa() and v.pno == 1, "si el ayudante se cae, la hoja se ve igual")
    v.set_zoom(v.zoom * 1.1)
    peor_pausa(app, [])
    check(v._hoja.completa() and app.dibujo.listo(), "y arranca otro")
    for a in app.ayudantes:
        a._trabajar_aca()
    v.ir_pagina(0)
    v.set_zoom(v.zoom * 1.1)
    peor_pausa(app, [])
    check(v._hoja.completa() and "casillero" in " ".join(w[4] for w in v._palabras_pagina()),
          "sin ayudante el programa anda igual, solo que mas lento")


def probar_guia():
    """Los casos en que la hoja-guía se entendía mal (vuelta completa, dic-2026)."""
    import ocr
    print("\n== 26. La guia no se malinterpreta ==")
    R = (0.88, 0.19, 0.19)

    def renglon(x, y, texto):
        salida = []
        for p in texto.split():
            salida.append((pymupdf.Rect(x, y, x + 6 * len(p), y + 12), p))
            x += 6 * len(p) + 4
        return salida

    def raya(x0, y0, x1, y1, color=R, **kw):
        # con el temblor de una mano: ida y vuelta de medio punto
        pts = [(x0 + (x1 - x0) * i / 20, y0 + (y1 - y0) * i / 20 + (i % 2) * 0.6) for i in range(21)]
        return dict(tipo="lapiz", color=color, grosor=2.0, trazos=[pts], **kw)

    def guia(marcas, palabras):
        return [e["det"] for e in G.armar({0: marcas}, {0: palabras}, A.rect_marca,
                                          {0: pymupdf.Rect(0, 0, 595, 842)})]

    pal = []
    for k in range(8):
        pal += renglon(50, 100 + 16 * k, "izquierda uno dos tres cuatro %d" % k)
        pal += renglon(310, 100 + 16 * k, "derecha cinco seis siete ocho %d" % k)
    d = guia([raya(40, 100, 41, 140)], pal)
    check("izquierda" in d[0] and "derecha" not in d[0],
          "una raya al margen cita solo su columna", d[0][:120])
    d = guia([raya(50, 106, 150, 106), raya(50, 122, 150, 122)], pal)
    check(len(d) == 2 and all("tachado" in x for x in d),
          "dos renglones seguidos tachados son dos tachados", str(d)[:160])
    d = guia([raya(50, 100, 98, 112), raya(50, 112, 98, 100)], pal)
    check(len(d) == 1 and "cruz (X)" in d[0], "una X sobre una palabra dice que es una cruz", d[0][:120])
    d = guia([raya(400, 400, 200, 300)], pal)
    check("subrayado" not in d[0] and "tachado" not in d[0] and "recta" in d[0],
          "una raya en diagonal no es un subrayado", d[0][:120])
    d = guia([raya(200, 300, 300, 300), raya(288, 296, 300, 300), raya(288, 304, 300, 300)], pal)
    check("flecha" in d[0], "una flecha acostada con la punta fina no es un tachado", d[0][:120])
    una = raya(400, 400, 320, 214)
    una["trazos"][0] += [(330, 222), (320, 214), (321, 227)]
    d = guia([una], pal)
    check("flecha" in d[0], "una flecha de un solo trazo se reconoce", d[0][:120])
    d = guia([raya(50, 106, 90, 106, nombre="a"),
              dict(tipo="texto", x=300.0, y=500.0, color=R, texto="igual que alla", ref="a")], pal)
    check("se refiere a la marca 1" in d[1], "la referencia a otra marca llega a la IA", d[1][-90:])
    d = guia([dict(tipo="texto", x=300.0, y=500.0, color=R, texto="mal"),
              raya(310, 495, 340, 215), raya(340, 215, 332, 226), raya(340, 215, 343, 228)], pal)
    check(any("flecha de la marca" in x for x in d), "la nota sabe que de ella sale una flecha",
          str(d)[-200:])
    d = guia([raya(400, 700, 460, 700)], [])
    check("abajo" in d[0], "sin texto cerca, dice en que parte de la hoja esta", d[0][-80:])
    def leidas(*renglones):
        return [(0, 0, 1, 1, p, 0, n, k) for n, r in enumerate(renglones)
                for k, p in enumerate(r.split())]
    bien = leidas("FACTURA B N° 0001-00023456", "2 Caja de fichas $ 1.500,00 $ 3.000,00",
                  "el perro amarillo corre por la plaza")
    check(ocr.sin_basura(bien) == bien, "de un escaneo no se pierde nada de lo leido")
    check(ocr.sin_basura(leidas("ie eae eeeeoe E eeee", "Pe Pe ee SESS pe See Cee",
                                "~ | _» mw \\e ot")) == [],
          "lo que el OCR inventa en una foto no se cita como texto")
    check("\ufb01" not in G._guia_pdf([{"pagina": 0, "cab": "", "det": "flecha refiere"}], 1,
                                      595, 842)[0].get_text().replace("\ufb02", "\ufb01"),
          "la guia se guarda sin letras pegadas")


def probar_raros(app, tmp):
    """PDFs raros: ni marcas perdidas, ni el original tocado, ni guardados colgados."""
    print("\n== 27. PDFs raros ==")
    marca = {"tipo": "lapiz", "color": (1, 0, 0), "grosor": 2.0, "trazos": [[(5, 5), (30, 30)]]}
    chico = os.path.join(tmp, "carta chica.pdf")
    d = pymupdf.open()
    d.new_page(width=72, height=72)
    d.new_page(width=595, height=842)
    d.set_page_labels([{"startpage": 0, "style": "r", "firstpagenum": 1}])
    d.save(chico)
    d.close()
    copia = chico[:-4] + "-devolucion.pdf"
    A.guardar(chico, copia, {0: [dict(marca)]})
    A.guardar(copia, copia, {0: [dict(marca)]})
    d = pymupdf.open(copia)
    check(d.page_count == 3, "con una primera hoja chiquita se guarda igual", str(d.page_count))
    G.quitar_hojas(d)
    check([d[i].get_label() for i in range(d.page_count)] == ["i", "ii"],
          "los numeros de pagina propios quedan como estaban",
          str([d[i].get_label() for i in range(d.page_count)]))
    d.close()
    try:
        A.guardar(chico, copia, {0: [dict(marca)], 7: [dict(marca)]})
        aviso = ""
    except A.MarcasNoGuardadas as e:
        aviso = str(e)
    check("página 8" in aviso, "una marca en una hoja que ya no existe se avisa", aviso)

    with open(chico, "rb") as f:
        antes = f.read()
    app.abrir_pdf(chico)
    v = app.visor
    v._agregar(dict(marca))
    otra = chico[:-4] + "-otra.pdf"
    respuestas = [chico, otra]
    pedir = lector.filedialog.asksaveasfilename
    lector.filedialog.asksaveasfilename = lambda **kw: respuestas.pop(0)
    v.guardar()
    lector.filedialog.asksaveasfilename = pedir
    if v.dialogo_guardado is not None:
        v.dialogo_guardado.destroy()
    with open(chico, "rb") as f:
        check(f.read() == antes and os.path.exists(otra),
              "eligiendo el nombre del original, no se pisa y se pide otro")
    app.mostrar_biblioteca()
    cortado = os.path.join(tmp, "cortado.pdf")
    with open(cortado, "wb") as f:
        f.write(antes[:12])          # una descarga que no termino
    n = len(dialogos)
    app.abrir_pdf(cortado)
    dijo = " ".join(dialogos[n:])
    check(app.visor is None and "dañado" in dijo and "Failed" not in dijo,
          "un PDF cortado se explica en castellano", dijo[:200])


def probar_memoria(tmp):
    """Las fotos abiertas de una hoja que ya no se mira no se quedan en memoria."""
    import io
    from PIL import Image
    import ayudante
    print("\n== 28. Memoria con fotos grandes ==")
    b = io.BytesIO()
    Image.new("RGB", (3000, 3000), (200, 120, 40)).save(b, "JPEG")
    ruta = os.path.join(tmp, "fotos grandes.pdf")
    d = pymupdf.open()
    for _ in range(2):
        d.new_page().insert_image(pymupdf.Rect(0, 0, 500, 500), stream=b.getvalue())
    d.new_page().insert_text((72, 72), "solo texto")
    d.save(ruta)
    d.close()
    sueltas, soltar = [], ayudante._soltar_fotos
    ayudante._soltar_fotos = lambda: (sueltas.append(1), soltar())
    obrero, cual = ayudante.Obrero(), (1, ruta, None)
    cuenta = []
    for pno in (0, 0, 1, 2, 2):
        obrero.trozo(cual, pno, 1.0, (0, 0, 400, 400))
        cuenta.append(len(sueltas))
    ayudante._soltar_fotos = soltar
    obrero.cerrar()
    check(cuenta == [0, 0, 1, 2, 2], "al pasar de hoja se sueltan las fotos de la anterior, y solo ahi",
          str(cuenta))


def probar_teclado(app, tmp):
    """Sin mouse: poner una nota, moverla y recorrer la lista."""
    print("\n== 29. Sin mouse ==")
    ruta = os.path.join(tmp, "sin mouse.pdf")
    pdf_de_prueba(ruta)
    app.abrir_pdf(ruta)
    v = app.visor
    esperar(app, 0.3)

    def tecla(w, seq):
        w.focus_force()
        app.update()
        w.event_generate(seq, when="now")
        esperar(app, 0.15)

    tecla(v.canvas, "<KeyPress-t>")
    tecla(v.canvas, "<Return>")
    check(v._editor is not None, "T y Enter abren una nota")
    if v._editor is None:
        return
    v._editor.insert("1.0", "por teclado")
    tecla(v._editor, "<Escape>")
    check(v.cuenta_marcas() == 1 and v.marcas[0][0]["texto"] == "por teclado"
          and v.seleccion == [0], "queda puesta y elegida", str((v.marcas, v.seleccion)))
    x = v.marcas[0][0]["x"]
    tecla(v.canvas, "<Right>")
    check(v.marcas[0][0]["x"] > x, "las flechas la mueven")
    v._limpiar_seleccion()
    v.ir_pagina(1)
    v._agregar({"tipo": "texto", "x": 50.0, "y": 50.0, "color": (0, 0, 0), "texto": "en la dos"})
    v.ir_pagina(0)
    tecla(v.canvas, "<Control-l>")
    check(v.ver_lista and app.focus_get() is v.arbol, "Ctrl+L deja el teclado en la lista")
    tecla(v.arbol, "<Down>")
    tecla(v.arbol, "<Down>")
    tecla(v.arbol, "<Return>")
    check(v.pno == 1 and v.seleccion == [0] and app.focus_get() is v.canvas,
          "con flechas y Enter se llega a la marca", str((v.pno, v.seleccion)))
    tecla(v.canvas, "<Control-l>")
    v.firma_guardada = v._firma()
    app.mostrar_biblioteca()


def probar_aviso_copia(app, tmp):
    print("\n== 30. Abrir el original cuando ya hay una copia marcada ==")
    ruta = os.path.join(tmp, "informe.pdf")
    pdf_de_prueba(ruta)
    marca = {0: [{"tipo": "texto", "x": 50.0, "y": 50.0, "color": (0, 0, 0), "texto": "ojo"}]}
    copia = os.path.join(tmp, "informe-devolucion.pdf")
    A.guardar(ruta, copia, marca)
    app.abrir_pdf(ruta)
    esperar(app, 0.6)
    v = app.visor
    check("informe-devolucion.pdf" in str(v.pie.cget("text")),
          "al abrir el original dice donde quedaron las marcas", str(v.pie.cget("text")))
    v.pie.event_generate("<Button-1>", when="now")
    esperar(app, 0.6)
    check(app.visor.ruta == copia and app.visor.cuenta_marcas() == 1,
          "y un clic abre la copia con las marcas", app.visor.ruta)
    check("informe" not in str(app.visor.pie.cget("text")), "en la copia no avisa nada")
    app.mostrar_biblioteca()


def probar_marcas():
    """Marcas al azar, como las hace una persona, sobre hojas de decision con
    opciones A, B y C (prueba_marcas.py): la guia nombra la opcion que se marco o
    dice que no esta segura; nunca otra."""
    import prueba_marcas as P
    print("\n== 31. Lo que se marca llega como se quiso decir ==")
    for que, (cuenta, malas) in (("una marca", P.medir(360, "autotest")),
                                 ("varias a la vez", P.medir_varias(90, "autotest"))):
        total = P.tabla(cuenta)
        n = sum(total.values())
        check(total["mal"] == 0, "%s al azar: ninguna llega con otro sentido" % que,
              "%d de %d" % (total["mal"], n) + (" " + str(
                  [m for m in malas if "mal" in (m[0], m[1])][0])[:300] if total["mal"] else ""))
        check(total["bien"] >= 0.9 * n, "%s al azar: casi todas nombran la opcion exacta" % que,
              "%d de %d" % (total["bien"], n))

    # Los casos que encontro la revision, tal como salieron.
    import math
    doc = pymupdf.open()
    p = doc.new_page(width=595, height=842)
    for k, texto in enumerate(("A) Comprar la mesa verde", "B) Pintar el tablero viejo",
                               "C) Vender las cartas usadas")):
        p.insert_text((100, 200 + 26 * k), texto, fontsize=11)
        p.draw_rect(pymupdf.Rect(80, 191 + 26 * k, 90, 201 + 26 * k))
        p.insert_text((100, 400 + 16 * k), texto, fontsize=11)
        p.draw_rect(pymupdf.Rect(80, 391 + 16 * k, 90, 401 + 16 * k))
    palabras = G.palabras_de(p)
    casillas = {"casillas": {0: G.casillas_de(p)}} if hasattr(G, "casillas_de") else {}

    def guia(*trazos):
        marcas = [dict(tipo="lapiz", color=(0.88, 0.19, 0.19), grosor=2.0, trazos=[t]) for t in trazos]
        return [e["det"] for e in G.armar({0: marcas}, {0: palabras}, A.rect_marca,
                                          {0: pymupdf.Rect(p.rect)}, **casillas)]

    def ovalo(x0, y0, x1, y1, hasta=1.0):
        return [((x0 + x1) / 2 + (x1 - x0) / 2 * math.cos(6.283 * hasta * i / 48),
                 (y0 + y1) / 2 + (y1 - y0) / 2 * math.sin(6.283 * hasta * i / 48)) for i in range(49)]

    def recta(x0, y0, x1, y1):
        return [(x0 + (x1 - x0) * i / 20, y0 + (y1 - y0) * i / 20 + (i % 2) * 0.5) for i in range(21)]

    for hasta in (1.0, 0.94):
        d = guia(ovalo(94, 212, 240, 232, hasta))
        check(len(d) == 1 and "círculo" in d[0] and "tablero" in d[0] and "tachado" not in d[0],
              "un circulo alrededor de un renglon entero es un circulo", d[0][:140])
    ida = recta(100, 222, 230, 222) + recta(230, 224, 100, 224)
    d = guia(ida)
    check("tachado" in d[0] and "círculo" not in d[0], "un tachado de ida y vuelta sigue siendo tachado",
          d[0][:140])
    for y, que in ((228.0, "subrayado"), (226.6, "subrayado"), (222.5, "tachado"), (224.0, "tachado")):
        d = guia(recta(100, y, 230, y))
        otro = "tachado" if que == "subrayado" else "subrayado"
        check(que in d[0] and otro not in d[0] and "tablero" in d[0],
              "una raya a %.1f del renglon de 226 es un %s" % (y, que), d[0][:140])
    for y0, paso in ((200, 26), (400, 16)):
        tildes = [[(80, y0 + paso * k - 5), (84, y0 + paso * k), (92, y0 + paso * k - 11)]
                  for k in (0, 1)]
        d = guia(*tildes)
        check(len(d) == 2 and "mesa" in d[0] and "tablero" in d[1] and "tablero" not in d[0].split(
              "Contexto")[0], "dos tildes en casillas vecinas son dos, cada una con su opcion",
              str(d)[:260])
        y = y0 + 2 * paso
        d = guia(recta(80, y - 10, 90, y), recta(90, y - 10, 80, y))
        check(len(d) == 1 and "cruz" in d[0] and "cartas" in d[0], "una X en una casilla nombra su opcion",
              str(d)[:200])
    d = guia(recta(100, 225.4, 230, 225.4))
    check("no es seguro" in d[0] and "tablero" in d[0],
          "una raya justo sobre la linea de base: dice que no sabe si tacha o subraya", d[0][:200])
    d = guia(ovalo(76, 187, 95, 205, 0.8), recta(100, 228, 230, 228))
    check(len(d) == 2 and "mesa" in d[0] and "subrayado" in d[1] and "tablero" in d[1],
          "un circulo a medio cerrar en una casilla no se mezcla con la marca de abajo", str(d)[:300])
    # Opciones en un mismo renglon, con las marcas casi tocandose.
    x = 100
    for texto in ("A) Traer", "B) Dejar", "C) Ir"):
        p.insert_text((x, 600), texto, fontsize=11)
        x += pymupdf.get_text_length(texto, "helv", 11) + 19
    palabras = G.palabras_de(p)
    fin = [max(w[0].x1 for w in palabras if w[1] == t) for t in ("Traer", "Dejar", "Ir")]
    d = guia(recta(98, 596, fin[0] + 4, 596), recta(fin[0] + 15, 596, fin[1] + 4, 596))
    check(len(d) == 2 and any("Traer" in x and "Dejar" not in x for x in d)
          and any("Dejar" in x and "Traer" not in x for x in d),
          "tachar dos opciones seguidas de un renglon son dos tachados", str(d)[:300])
    d = guia(recta(98, 596, fin[0], 596), recta(99, 597, fin[0], 595))
    check(len(d) == 1 and "tachado" in d[0], "y repasar el mismo sigue siendo uno", str(d)[:200])
    x = fin[1] + 3
    d = guia([(x - 3, 596), (x, 601), (x + 9, 587)])
    check("no está claro" in d[0] and "Dejar" in d[0] and "Ir" in d[0],
          "una tilde entre dos opciones pegadas no elige una", d[0][:250])
    doc.close()


def probar_fieles(app, tmp):
    """Lo que hacia que una marca se perdiera, se corriera o no llegara."""
    print("\n== 32. Lo marcado no se pierde por el camino ==")
    mb, fd = lector.messagebox, lector.filedialog
    carpeta = os.path.join(tmp, "fieles")
    os.makedirs(carpeta)
    ruta = os.path.join(carpeta, "hoja.pdf")
    pdf_de_prueba(ruta)
    copia = os.path.join(carpeta, "hoja-devolucion.pdf")
    app.mostrar_biblioteca()
    app.biblioteca.carpeta = carpeta
    app.abrir_pdf(ruta)
    esperar(app, 0.3)
    v = app.visor
    v.zoom_ancho()
    app.update()

    def ev(px, py):
        cx, cy = v._a_canvas(px, py)
        return Evento(int(cx - v.canvas.canvasx(0)), int(cy - v.canvas.canvasy(0)))

    def clic(px, py):
        v._click(ev(px, py))
        v._soltar(ev(px, py))
        app.update()

    # --- dos notas en renglones vecinos
    v.set_modo("texto")
    clic(200, 130)
    v._editor.insert("1.0", "no")
    v._cerrar_editor(confirmar=True)
    v.set_modo("texto")
    clic(200, 156)
    v._editor.insert("end-1c", "si, esta")
    v._cerrar_editor(confirmar=True)
    textos = [m["texto"] for m in v.marcas.get(0, [])]
    check(textos == ["no", "si, esta"], "dos notas en renglones vecinos son dos notas", str(textos))
    r = A.rect_marca(v.marcas[0][0])
    check(abs((r.y0 + r.y1) / 2 - 130) < 3, "la nota queda a la altura del clic",
          "centro en %.1f" % ((r.y0 + r.y1) / 2))
    v.set_modo("texto")
    clic(205, 130)
    check(v._editor is not None and v._editor.get("1.0", "end-1c") == "no",
          "y un clic encima de una nota la sigue reabriendo")

    # --- la rueda con una nota abierta
    v.zoom_pagina()
    app.update()
    if v._editor is None:
        v.set_modo("texto")
        clic(300, 400)
    antes = v.pno
    for _ in range(6):
        v._ultimo_salto = (0, 0)
        v._rueda(Evento(200, 200, delta=-120))
        app.update()
        time.sleep(0.12)
    check(v.pno == antes and v._editor is not None,
          "la rueda con una nota abierta no cambia de hoja ni la cierra",
          "hoja %d, nota %s" % (v.pno + 1, "abierta" if v._editor else "cerrada"))
    v._cerrar_editor(confirmar=True)
    v.ir_pagina(0)

    # --- el temblor de la mano
    v.set_modo("seleccionar")
    v._limpiar_seleccion()
    x0, y0 = v.marcas[0][-1]["x"], v.marcas[0][-1]["y"]
    r = A.rect_marca(v.marcas[0][-1])
    e = ev((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2)
    v._click(e)
    v._arrastre(Evento(e.x + 1, e.y + 1))
    v._soltar(Evento(e.x + 1, e.y + 1))
    m = v.marcas[0][-1]
    check(v.seleccion == [len(v.marcas[0]) - 1] and (m["x"], m["y"]) == (x0, y0), "un temblor de un pixel no mueve la marca",
          str((v.seleccion, m["x"] - x0, m["y"] - y0)))
    foto = v.canvas.find_withtag("seleccion")
    check(any(v.canvas.type(i) == "rectangle" and v.canvas.itemcget(i, "dash") for i in foto)
          and not any(v.canvas.type(i) == "image" for i in foto)
          and not any(v.canvas.type(i) == "rectangle" and v.canvas.itemcget(i, "fill")
                  and v.canvas.coords(i)[0] < v.canvas.canvasx(e.x) < v.canvas.coords(i)[2]
                  and v.canvas.coords(i)[1] < v.canvas.canvasy(e.y) < v.canvas.coords(i)[3]
                  for i in foto),
          "lo elegido lleva solo el recuadro punteado, sin un bloque de color encima")
    v._click(e)
    v._arrastre(Evento(e.x + 5, e.y))
    v._arrastre(Evento(e.x + 20, e.y))
    v._soltar(Evento(e.x + 20, e.y))
    m = v.marcas[0][-1]
    check(abs((m["x"] - x0) * v.zoom - 20) < 1.5, "y arrastrarla la lleva justo hasta el mouse",
          "%.1f px" % ((m["x"] - x0) * v.zoom))

    # --- copiar el archivo
    copiados, copiar = [], lector.copiar_archivo
    anda = [True]

    def copiar_falso(ruta_copia):
        copiados.append(ruta_copia)
        return anda[0]
    lector.copiar_archivo = copiar_falso
    pedir = fd.asksaveasfilename
    elegidos = [copia]
    fd.asksaveasfilename = lambda **kw: elegidos.pop(0) if elegidos else ""

    def notas_en(archivo):
        d, marcas = A.abrir_para_editar(archivo)
        d.close()
        return [mk.get("texto") for n in sorted(marcas) for mk in marcas[n]]
    try:
        v.guardar()
        v.set_modo("texto")
        clic(200, 560)
        v._editor.insert("1.0", "la ultima")
        v._copiar_archivo_guardado()
        check(copiados == [copia] and "la ultima" in notas_en(copia) and not v.sucio,
              "copiar el archivo guarda antes lo que falta, tambien la nota abierta", str(notas_en(copia)))
        v._agregar({"tipo": "texto", "x": 50.0, "y": 700.0, "color": (0, 0, 0), "texto": "otra"})
        guardar_en, v._guardar_en = v._guardar_en, _reventar
        del copiados[:]
        v._copiar_archivo_guardado()
        v._guardar_en = guardar_en
        check(not copiados and dialogos and dialogos.pop().startswith("showerror"),
              "si no se pudo guardar, no copia la version de antes")
        anda[0] = False
        v._copiar_archivo_guardado()
        check("No se pudo copiar" in str(v.pie.cget("text")) and carpeta in str(v.pie.cget("text")),
              "si la copia falla lo dice", str(v.pie.cget("text")))

        # --- otro programa cambio la copia
        def tocar(archivo):
            d = pymupdf.open(archivo)
            nota = d[d.page_count - 1].add_text_annot((300, 300), "de otro")
            nota.set_info(title="Ana")
            d.saveIncr()
            d.close()
        tocar(copia)
        v._agregar({"tipo": "texto", "x": 50.0, "y": 740.0, "color": (0, 0, 0), "texto": "una mas"})
        preguntas, preguntar = [], mb.askyesnocancel
        respuesta = [None]
        mb.askyesnocancel = lambda *a, **kw: preguntas.append(a[0]) or respuesta[0]
        antes = os.stat(copia).st_mtime_ns
        v.guardar()
        check(len(preguntas) == 1 and os.stat(copia).st_mtime_ns == antes and v.sucio,
              "si otro programa cambio la copia, pregunta antes de guardar encima", str(preguntas))
        respuesta[0] = True
        otra = os.path.join(carpeta, "hoja-otra.pdf")
        elegidos[:] = [otra]
        v.guardar()
        check(os.path.exists(otra) and os.stat(copia).st_mtime_ns == antes and v.ruta_guardado == otra,
              "y deja guardar con otro nombre sin tocar la cambiada")
        del preguntas[:]
        v._agregar({"tipo": "texto", "x": 50.0, "y": 770.0, "color": (0, 0, 0), "texto": "y otra"})
        v.guardar()
        check(not preguntas and not v.sucio, "lo que guardo este programa no cuenta como cambio")
        mb.askyesnocancel = preguntar

        # --- volver a la lista
        app.volver_biblioteca()
        esperar(app, 0.3)
        check(app.biblioteca._ruta_elegida() == otra, "al volver a la lista queda elegida la copia guardada",
              str(app.biblioteca._ruta_elegida()))

        # --- guardar como, desde la copia, encima del original
        app.abrir_pdf(copia)
        esperar(app, 0.3)
        with open(ruta, "rb") as f:
            original = f.read()
        n = len(dialogos)
        elegidos[:] = [ruta]
        app.visor.guardar(como=True)
        with open(ruta, "rb") as f:
            check(f.read() == original and any(d.startswith("showwarning: Ese es el original")
                                               for d in dialogos[n:]),
                  "guardar la copia con el nombre del original no lo pisa")
        elegidos[:] = [otra]
        app.visor.guardar(como=True)
        check(A.misma_ruta(app.visor.ruta_guardado, otra), "encima de otra copia con marcas si se puede")
        app.visor.firma_guardada = app.visor._firma()
        app.mostrar_biblioteca()
    finally:
        fd.asksaveasfilename = pedir
        lector.copiar_archivo = copiar

    # --- la respuesta de otra persona
    base, con = os.path.join(carpeta, "charla.pdf"), os.path.join(carpeta, "charla-devolucion.pdf")
    pdf_de_prueba(base)
    A.guardar(base, con, {0: [{"tipo": "texto", "x": 100.0, "y": 200.0, "color": (1, 0, 0), "texto": "ojo"}]})
    d = pymupdf.open(con)
    hoja = [p for p in d if any(a.info["title"] == A.AUTOR and a.info["content"] == "ojo"
                                for a in p.annots())][0]
    colgar = [a.xref for a in hoja.annots() if a.info["content"] == "ojo"][0]
    for quien, texto in (("Ana", "de acuerdo"), ("Beto", "yo tambien")):
        a = hoja.add_text_annot((300, 200), texto)
        a.set_info(title=quien)
        a.update()
        d.xref_set_key(a.xref, "IRT", "%d 0 R" % colgar)
        colgar = a.xref
    d.saveIncr()
    d.close()
    for vuelta in (1, 2):
        d, marcas = A.abrir_para_editar(con)
        d.close()
        A.guardar(con, con, marcas)
    d = pymupdf.open(con)
    por_xref = {a.xref: a.info["content"] for p in d for a in p.annots()}
    cuelga = {}
    for x, texto in por_xref.items():
        clase, valor = d.xref_get_key(x, "IRT")
        if texto in ("de acuerdo", "yo tambien"):
            cuelga[texto] = por_xref.get(int(valor.split()[0])) if clase == "xref" else None
    d.close()
    check(cuelga == {"de acuerdo": "ojo", "yo tambien": "de acuerdo"},
          "las respuestas de otra persona siguen ahi despues de guardar", str(cuelga))
    A.guardar(con, con, {})
    d = pymupdf.open(con)
    quedan = {a.info["content"] for p in d for a in p.annots()}
    d.close()
    check(quedan >= {"de acuerdo", "yo tambien"}, "y tambien si se borra la marca que contestaban", str(quedan))

    # --- una foto o una pagina web con nombre .pdf (aparte: antes cerraba el programa)
    foto = os.path.join(carpeta, "foto.pdf")
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 40, 30))
    pix.clear_with(200)
    falsos = {"png": pix.tobytes("png"), "jpg": pix.tobytes("jpg"),
              "html": b"<!DOCTYPE html><html><body><p>Hola</p></body></html>", "texto": b"hola que tal"}
    for que, bytes_ in falsos.items():
        with open(foto, "wb") as f:
            f.write(bytes_)
        r = subprocess.run([sys.executable, "-X", "utf8", "-c",
                            "import sys; sys.path.insert(0, sys.argv[1]); import anotaciones as A\n"
                            "try: A.abrir_para_editar(sys.argv[2])\n"
                            "except Exception as e: print(type(e).__name__)", AQUI, foto],
                           capture_output=True, text=True, timeout=60)
        if not check(r.stdout.strip() == "NoEsPDF", "un %s con nombre .pdf no cierra el programa" % que,
                     "salida %r, codigo %s" % (r.stdout.strip(), r.returncode)):
            return
    n = len(dialogos)
    app.abrir_pdf(foto)
    check(app.visor is None and len(dialogos) == n + 1 and "no es un PDF" in dialogos[-1],
          "y el cartel dice que no es un PDF", str(dialogos[n:]))

    # --- el idioma la primera vez
    import idiomas
    antes = idiomas.idioma_actual(), os.environ.get("LOCALAPPDATA"), idiomas._idioma_del_sistema
    try:
        for que, previo, sistema, quiere in (
                ("la primera vez, el idioma de Windows", None, "en", "en"),
                ("a quien ya lo usaba no se le cambia", ("carpeta.txt", "x"), "en", "es"),
                ("y el que eligio a mano manda", ("idioma.txt", "es"), "en", "es")):
            datos = tempfile.mkdtemp(dir=tmp)
            os.environ["LOCALAPPDATA"] = datos
            if previo:
                os.makedirs(os.path.join(datos, "LectorPDF"))
                with open(os.path.join(datos, "LectorPDF", previo[0]), "w") as f:
                    f.write(previo[1])
            idiomas._idioma = "es"
            idiomas._idioma_del_sistema = lambda s=sistema: s
            una = idiomas.cargar_idioma_guardado()
            idiomas._idioma = "es"
            check((una, idiomas.cargar_idioma_guardado()) == (quiere, quiere), que, una)
    finally:
        idiomas._idioma_del_sistema = antes[2]
        if antes[1] is None:
            os.environ.pop("LOCALAPPDATA", None)
        else:
            os.environ["LOCALAPPDATA"] = antes[1]
        idiomas._idioma = antes[0]

    # --- todo en ingles, sin restos de espanol
    vistos = []

    def recorrer(w):
        for hijo in w.winfo_children():
            try:
                vistos.append(str(hijo.cget("text")))
            except Exception:
                pass
            recorrer(hijo)
    vacia = os.path.join(tmp, "vacia")
    os.makedirs(vacia)
    try:
        idiomas.set_idioma("en", persistir=False)
        app.biblioteca.destroy()
        app.biblioteca = None
        app.mostrar_biblioteca()
        app.biblioteca.carpeta = vacia
        app.biblioteca.refrescar()
        esperar(app, 0.4)
        recorrer(app.biblioteca)
        check(any("Open file" in x and "no PDFs" in x for x in vistos),
              "una carpeta vacia dice que hacer", str([x for x in vistos if "PDF" in x]))
        b, elegidas = app.biblioteca, []
        b.elegir_carpeta = lambda: elegidas.append(1)
        b._boton_principal()
        check(b.principal.cget("text") == "Change folder…" and (b.principal.invoke(), elegidas)[1] == [1],
              "con la carpeta vacia, el boton azul lleva a cambiarla", b.principal.cget("text"))
        del b.elegir_carpeta
        b.carpeta = carpeta
        b.refrescar()
        esperar(app, 0.3)
        b.filtro.set("nada se llama asi")
        recorrer(b)
        check(b.principal.cget("text") == "Clear the filter" and "Clear the filter" in b.vacio.cget("text"),
              "con el filtro sin resultados, ofrece quitarlo", b.principal.cget("text"))
        b.principal.invoke()
        check(b.archivos and b.principal.cget("text") == "Open", "y al quitarlo vuelve a decir Abrir",
              b.principal.cget("text"))
        fechas = [b.tabla.item(i, "values")[1] for i in b.tabla.get_children()]
        check(fechas and all(re.match(r"\d{4}-\d\d-\d\d ", x) for x in fechas),
              "la fecha en ingles no lleva el dia primero", str(fechas[:1]))
        app.abrir_pdf(ruta)
        esperar(app, 0.3)
        recorrer(app.visor)
        # El guardado incompleto: marcas de una hoja que ya no esta.
        try:
            A.guardar(ruta, os.path.join(carpeta, "corta.pdf"), {9: [
                {"tipo": "texto", "x": 9.0, "y": 9.0, "color": (1, 0, 0), "texto": "x"}]})
        except A.MarcasNoGuardadas as err:
            vistos += [str(err), lector.t("dlg_incompleto_titulo"), lector.t("dlg_incompleto_cuerpo")] + err.fallos
        check("page 10, note-p10-1: the PDF no longer has that page" in vistos,
              "el aviso de guardado incompleto sale en ingles", str(vistos[-1:]))
        app.visor._agregar({"tipo": "lapiz", "color": (1, 0, 0), "grosor": 2.0,
                            "trazos": [[(50, 50), (80, 80)]]})
        vistos.append(A.nombre_por_defecto("lapiz", 0, 1))
        app.visor.firma_guardada = app.visor._firma()
        vistos = [re.sub("“.*?”", "", x) for x in vistos if x != "Español"]     # el boton y los nombres
        restos = [x for x in vistos if re.search(
            r"[áéíóúñ¿¡]|\b(de|la|el|los|una?|hoja|nota|dibujo|guardar|marcas?|abrir|carpeta)\b", x, re.I)]
        check(not restos, "en ingles no quedan restos de espanol", str(restos)[:300])
    finally:
        idiomas._idioma = antes[0]
        app.mostrar_biblioteca()
        app.biblioteca.destroy()
        app.biblioteca = None
        app.mostrar_biblioteca()
    import ayuda
    import errores
    check("Versión " + errores.VERSION in ayuda.como_texto("es") and errores.AVISOS in ayuda.como_texto("es"),
          "la ayuda dice la version y donde avisar un error")
    leeme = os.path.join(AQUI, "README.md")
    if os.path.exists(leeme):           # en la carpeta instalada no viaja
        with open(leeme, encoding="utf-8") as f:
            es, en = f.read().split("## 🇺🇸 English")
        for que, parte, dice in (("espanol", es, ("Windows de 64 bits", "No usa internet: nada sale de tu PC")),
                                 ("ingles", en, ("64-bit Windows", "nothing leaves your PC"))):
            arriba = parte.split("<img")[1]         # entre el cartel y la primera captura
            check(all(x in arriba for x in dice), "el README en %s dice arriba para que PC es y que no usa "
                  "internet" % que)
        check([es.count(x) for x in ("\n### ", "\n| ", "\n- **")] == [
            en.count(x) for x in ("\n### ", "\n| ", "\n- **")], "y en ingles tiene las mismas partes")


def probar_lo_que_llega():
    """Lo que encontro la busqueda nueva: hojas escaneadas torcidas, dos columnas,
    tablas, flechas a una nota, letra a mano, dibujos pegados."""
    import io
    import math
    from PIL import Image
    print("\n== 33. Escaneos torcidos, columnas, tablas y dibujos pegados ==")
    R = (0.88, 0.19, 0.19)

    def lapiz(*trazos, **kw):
        return [dict(tipo="lapiz", color=kw.get("color", R), grosor=2.0, trazos=[t]) for t in trazos]

    def nota(x, y, texto, **kw):
        return [dict(tipo="texto", x=float(x), y=float(y), texto=texto, color=R, **kw)]

    def recta(*puntos):
        salida = []
        for a, b in zip(puntos, puntos[1:]):
            n = max(2, int(math.dist(a, b) / 3))
            salida += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n + (i % 2) * 0.4)
                       for i in range(n)]
        return salida + [puntos[-1]]

    def flecha(cola, punta):
        a = math.atan2(cola[1] - punta[1], cola[0] - punta[0])
        p, q = [(punta[0] + 10 * math.cos(a + s), punta[1] + 10 * math.sin(a + s)) for s in (0.5, -0.5)]
        return lapiz(recta(cola, punta), recta(p, punta), recta(punta, q))

    opciones = ("A) Comprar la mesa verde", "B) Pintar el tablero viejo", "C) Vender las cartas usadas",
                "D) Esperar hasta el lunes")

    def hoja(paso=26, textos=opciones, letra=11):
        doc = pymupdf.open()
        p = doc.new_page(width=595, height=842)
        p.insert_text((100, 150), "1. ¿Qué hacemos con el juego?", fontsize=13)
        for k, texto in enumerate(textos):
            p.insert_text((100, 190 + paso * k), texto, fontsize=letra)
        return doc, p

    def guia(p, marcas):
        return [e["det"] for e in G.armar({0: marcas}, {0: G.palabras_de(p)}, A.rect_marca,
                                          {0: pymupdf.Rect(p.rect)}, {0: G.casillas_de(p)})]

    # --- una foto torcida: las palabras de cada punta estaban corridas un renglon
    largas = ("A) Comprar la mesa verde antes de que termine el mes con plata",
              "B) Pintar el tablero viejo y dejarlo secar toda la noche afuera",
              "C) Vender las cartas usadas a los chicos del club de la esquina",
              "D) Esperar hasta el lunes y volver a hablar con todo el grupo")
    doc, p = hoja(18, largas, 12)
    donde = {t: p.search_for(t)[0] for t in ("mesa", "noche", "cartas", "lunes")}
    pix = p.get_pixmap(dpi=200)
    foto = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    for grados in (0, 2):
        b = io.BytesIO()
        foto.rotate(grados, Image.BICUBIC, fillcolor=(250, 250, 246)).save(b, "JPEG", quality=85)
        scan = pymupdf.open()
        q = scan.new_page(width=595, height=842)
        q.insert_image(q.rect, stream=b.getvalue())
        c, s = math.cos(math.radians(grados)), math.sin(math.radians(grados))

        def en_foto(t):
            return [(297.5 + (x - 297.5) * c + (y - 421) * s, 421 - (x - 297.5) * s + (y - 421) * c)
                    for x, y in t]
        marcas = []
        for k, t in enumerate(("mesa", "noche", "cartas", "lunes")):
            y = 190 + 18 * k + (2.5 if k % 2 == 0 else -3.5)
            marcas += lapiz(en_foto(recta((donde[t].x0, y), (donde[t].x1, y))))
        d = " ".join(guia(q, marcas))
        check(all(re.search(como + r'\): <b>"%s"' % t, d) for t, como in (
            ("mesa", "subrayado"), ("noche", "tachado"), ("cartas", "subrayado"), ("lunes", "tachado"))),
            "escaneo torcido %d grados: cada subrayado y cada tachado, con su palabra" % grados,
            re.sub("<[^>]+>", "", d)[:330])
        d = guia(q, lapiz(en_foto([(80, 219), (84, 226), (92, 214)])))
        check("Vender" in d[0] and "Pintar" not in d[0] and "Esperar" not in d[0],
              "y una tilde al margen nombra la opcion de su renglon", d[0][:200])
        scan.close()

    # --- dibujos pegados del mismo color
    doc, p = hoja()
    mesa, tablero = p.search_for("mesa")[0], p.search_for("tablero")[0]
    tacha = recta((mesa.x0, 186.5), (mesa.x1, 186.5))
    d = guia(p, lapiz(tacha) + flecha((mesa.x1 + 2, 183), (mesa.x1 + 110, 156)) + nota(mesa.x1 + 114, 146, "silla"))
    check(any("tachado" in x and "mesa" in x for x in d) and any("apunta a la nota" in x and "silla" in x for x in d),
          "tachar una palabra y sacarle una flecha a la correccion: llegan las dos cosas", str(d)[:300])
    d = guia(p, lapiz(recta((tablero.x0, 212.5), (tablero.x1, 212.5)))
             + flecha((tablero.x0 + 10, 296), (tablero.x0 + 15, 222)))
    check(any("tachado" in x and "tablero" in x for x in d) and any("apunta a" in x and "tablero" in x for x in d),
          "una flecha que llega a algo tachado no se come el tachado", str(d)[:300])
    d = guia(p, lapiz(recta((100, 212.5), (235, 212.5)), recta((94, 204), (94, 246))))
    check(any("tachado" in x for x in d) and any("raya vertical" in x and "cartas" in x for x in d),
          "un renglon tachado y una raya al margen son dos marcas", str(d)[:300])
    d = guia(p, flecha((235, 190), (270, 212)) + nota(274, 204, "¿cuál mesa?"))
    check("apunta a la nota" in d[0] and "La flecha de la marca 1 apunta a esta nota" in d[1],
          "una flecha hacia una nota propia apunta a la nota y no al texto que quedo cerca", str(d)[:300])
    d = guia(p, lapiz(recta((250, 186), (330, 186)), recta((258, 180), (250, 186)), recta((250, 186), (258, 192)),
                      recta((322, 180), (330, 186)), recta((330, 186), (322, 192))))
    check(len(d) == 1 and "apunta a" not in d[0], "una flecha con dos puntas no apunta a un solo lado", d[0][:160])
    for letra, trazos in (("T", (recta((250, 170), (250, 200)), recta((242, 170), (259, 170)))),
                          ("i", (recta((250, 176), (250, 204)), recta((250, 168), (250, 171)))),
                          ("!", (recta((250, 165), (250, 193)), recta((250, 198), (251, 201))))):
        d = guia(p, lapiz(*trazos))
        check(len(d) == 1 and "flecha" not in d[0], "una %s escrita a mano no es una flecha" % letra, d[0][:160])
    doc, p = hoja(22)
    d = guia(p, lapiz([(84, 182), (87, 179), (90, 182), (84, 190), (91, 190)], [(84, 205), (87, 201), (87, 213)],
                      [(84, 223), (90, 223), (87, 228), (90, 231), (87, 234), (84, 233)]))
    check(len(d) == 3 and all(t in x for t, x in zip(("mesa", "tablero", "cartas"), d)),
          "un 2, un 1 y un 3 a mano al lado de tres opciones son tres respuestas", str(d)[:300])
    doc = pymupdf.open()
    p = doc.new_page(width=595, height=842)
    p.insert_text((100, 200), "Las fichas son rojo y verde como siempre", fontsize=11)
    a, b = p.search_for("rojo")[0], p.search_for("verde")[0]
    d = guia(p, lapiz(recta((a.x0, 196.5), (a.x1, 196.5)), recta((b.x0, 196.5), (b.x1, 196.5))))
    check("tachado" in d[0] and "rojo y verde</b>" not in d[0] and "rojo y verde\"</b>" not in d[0],
          "tachar dos palabras no tacha la del medio", d[0][:160])

    # --- unir con flechas, dos columnas y tablas
    p = doc.new_page(width=595, height=842)
    for k, (a, b) in enumerate((("Argentina", "Lima"), ("Perú", "Buenos Aires"), ("Chile", "Santiago"))):
        p.insert_text((100, 200 + 40 * k), a, fontsize=12)
        p.insert_text((330, 200 + 40 * k), b, fontsize=12)
    d = guia(p, lapiz(recta((156, 196), (326, 236)), recta((130, 236), (326, 196))))
    check(len(d) == 2 and any("Argentina" in x and "Buenos" in x for x in d)
          and any("Perú" in x and "Lima" in x for x in d) and "cruz" not in str(d),
          "dos lineas de unir que se cruzan no son una X", str(d)[:300])
    p = doc.new_page(width=595, height=842)
    p.insert_textbox((60, 100, 287, 600), "El tablero lleva doce piezas de madera que se encajan entre sí y forman "
                     "el mapa. Cada jugador pone una pieza por turno hasta completar la costa. " * 4, fontsize=10)
    p.insert_textbox((307, 100, 535, 600), "Los barcos salen del puerto con una sola carga y vuelven vacíos si "
                     "nadie compra. El viento cambia al final de cada ronda según el dado azul. " * 4, fontsize=10)
    borde = max(w[2] for w in p.get_text("words") if w[0] < 290)
    for x, propia, ajena in ((borde + 3, "pieza", "barcos"), (304, "barcos", "pieza")):
        d = guia(p, lapiz(recta((x, 130), (x, 175))))
        check("raya vertical" in d[0] and propia in d[0] and ajena not in d[0],
              "una raya entre dos columnas es de la que tiene pegada", d[0][:200])
    d = guia(p, lapiz(recta((170, 98), (171, 190))))
    check("por encima" in d[0] and "al costado" not in d[0], "una raya que cruza el parrafo no esta al costado",
          d[0][:120])
    p = doc.new_page(width=595, height=842)
    anchos, xs = (140, 80, 80, 80), (80, 220, 300, 380)
    for con_rayas, y0 in ((True, 100), (False, 400)):
        for i, fila in enumerate((("Producto", "Sí", "No", "Precio"), ("Mesa verde", "", "", "$ 100"),
                                  ("Silla azul", "", "", "$ 200"))):
            for j, t in enumerate(fila):
                if con_rayas:
                    p.draw_rect(pymupdf.Rect(xs[j], y0 + 24 * i, xs[j] + anchos[j], y0 + 24 + 24 * i))
                p.insert_text((xs[j] + 5, y0 + 16 + 24 * i), t, fontsize=11)
        x = 355 if con_rayas else 312
        d = guia(p, lapiz(recta((x, y0 + 54), (x + 12, y0 + 66)), recta((x + 12, y0 + 54), (x, y0 + 66))))
        check('columna <b>"No"' in d[0] and "Silla azul" in d[0] and "junto a" not in d[0],
              "una X en una tabla %s rayas dice el titulo de su columna" % ("con" if con_rayas else "sin"), d[0][:200])
    for k in range(14):
        x, y = 100 + 24 * (k % 7), 600 + 24 * (k // 7)
        p.draw_rect(pymupdf.Rect(x, y, x + 24, y + 24))
        p.insert_text((x + 5, y + 16), str(k + 1), fontsize=11)
    d = guia(p, lapiz(recta((175, 627), (193, 645)), recta((193, 627), (175, 645))))
    check('sobre <b>"11"' in d[0] and "casilla" not in d[0], "una X en un calendario nombra su dia", d[0][:200])

    # --- una captura pegada, los emojis y el numero de hoja
    p = doc.new_page(width=595, height=842)
    for k in range(9):
        p.insert_text((100, 100 + 16 * k), "un renglon de texto comun del documento %d" % k, fontsize=11)
    p.insert_image(pymupdf.Rect(100, 400, 500, 600), pixmap=pymupdf.open().new_page().get_pixmap(),
                   keep_proportion=False)
    vuelta = [(220 + 90 * math.cos(6.283 * i / 48), 480 + 14 * math.sin(6.283 * i / 48)) for i in range(49)]
    d = guia(p, lapiz(vuelta))
    check("imagen del documento" in d[0], "un circulo sobre una captura pegada dice que es una imagen", d[0][-160:])
    texto = G._guia_pdf([{"pagina": 0, "cab": "", "det": 'Dice: "\U0001F44D" y "\U0001F44E\U0001F3FD, no"'}],
                        1, 595, 842)[0].get_text()
    arriba, abajo = ("up", "down") if G.idiomas.idioma_actual() == "en" else ("arriba", "abajo")
    check(arriba + "]" in texto and abajo + "], no" in texto, "un pulgar arriba y uno abajo se distinguen",
          " ".join(texto.split())[-60:])
    hojas = {1: 2, 2: 3, 3: 3}
    real = G._guia_pdf

    def crece(_e, guias, ancho, alto):
        falsa = pymupdf.open()
        for _ in range(hojas[guias]):
            falsa.new_page(width=ancho, height=alto).insert_text((50, 50), "guias=%d" % guias)
        return falsa
    G._guia_pdf = crece
    try:
        final = pymupdf.open()
        final.new_page()
        n = G.poner_hoja(final, [])
        check(n == 3 and "guias=3" in final[0].get_text(),
              "si la guia ocupa una hoja mas al rehacerla, los numeros de hoja se corrigen", final[0].get_text())
    finally:
        G._guia_pdf = real

    # --- el lector de devoluciones no suma opciones vecinas
    import leer_devolucion
    doc, p = hoja(16)
    ws = leer_devolucion.palabras(p)
    circulo = [(168 + 72 * math.cos(6.283 * i / 48), 203 + 8 * math.sin(6.283 * i / 48)) for i in range(49)]
    dichos = [leer_devolucion.texto_del_dibujo(ws, [t])
              for t in (circulo, recta((100, 218.5), (235, 218.5)))]
    check("tablero" in dichos[0] and "mesa" not in dichos[0] and "cartas" not in dichos[0]
          and "cartas" in dichos[1] and "tablero" not in dichos[1],
          "leer_devolucion nombra solo la opcion marcada", str(dichos))


def probar_gestos(app, tmp):
    """Lo que encontro la busqueda nueva en la ventana."""
    print("\n== 34. La ventana: gestos, dos ventanas, archivos que se van ==")
    memoria = lector.memoria
    carpeta = os.path.join(tmp, "gestos")
    os.makedirs(carpeta)
    ruta = os.path.join(carpeta, "gestos.pdf")
    pdf_de_prueba(ruta)

    def trazo(y=400.0):
        return {"tipo": "lapiz", "trazos": [[(100.0, y), (200.0, y + 60)]], "color": (0.88, 0.19, 0.19), "grosor": 2.0}

    def nota(texto, y=200.0):
        return {"tipo": "texto", "x": 100.0, "y": y, "texto": texto, "color": (0.88, 0.19, 0.19)}

    def limpia():
        v.marcas.clear()
        del v.historial[:], v.rehacer_pila[:]
        v._limpiar_seleccion()
        v.set_modo("seleccionar")
        if v.pno:
            v.ir_pagina(0)
        v.render()

    # --- la lista: dos clics en el titulo ordenan, no abren
    app.mostrar_biblioteca()
    app.biblioteca.cambiar_carpeta(carpeta)
    esperar(app, 0.5)
    tabla = app.biblioteca.tabla
    app.biblioteca._doble_clic(Evento(60, 8))
    app.biblioteca._doble_clic(Evento(60, tabla.winfo_height() - 8))
    check(app.visor is None and app.biblioteca.archivos, "dos clics en el titulo de una columna no abren un PDF")
    caja = tabla.bbox(tabla.get_children()[0], "nombre")
    app.biblioteca._doble_clic(Evento(caja[0] + 10, caja[1] + caja[3] // 2))
    esperar(app, 0.4)
    v = app.visor
    check(v is not None, "y sobre un PDF si")
    if v is None:
        app.abrir_pdf(ruta)
        esperar(app, 0.4)
        v = app.visor
    c = v.canvas

    # --- dos trazos seguidos desde el mismo punto
    v.set_modo("dibujar")
    for empezar, hasta in ((v._click, 60), (v._doble_click, -60)):
        empezar(Evento(400, 200))
        for k in range(1, 8):
            v._arrastre(Evento(400 + hasta * k // 7, 200 + 8 * k))
        v._soltar(Evento(400 + hasta, 256))
    check(v.cuenta_marcas() == 2, "dos trazos seguidos desde la misma punta quedan los dos",
          "quedaron %d" % v.cuenta_marcas())

    # --- cambiar de hoja con el boton apretado
    limpia()
    v.set_modo("dibujar")
    v._click(Evento(300, 200))
    for k in range(1, 9):
        v._arrastre(Evento(300 + 10 * k, 200))
    v.ir_pagina(1)
    v._arrastre(Evento(400, 220))
    v._soltar(Evento(400, 220))
    check({p: len(l) for p, l in v.marcas.items() if l} == {0: 1},
          "un trazo queda en la hoja donde se hizo aunque se cambie antes de soltar", str(v.marcas.keys()))
    limpia()
    v.marcas[0], v.marcas[1] = [nota("la que agrando")], [nota("otra", 500.0)]
    v.seleccion = [0]
    v.render()
    x, y = v._manijas(0)["der"]
    x, y = int(x - c.canvasx(0)), int(y - c.canvasy(0))
    v._click(Evento(x, y))
    v._arrastre(Evento(x + 30, y))
    v.ir_pagina(1)
    v._arrastre(Evento(x + 60, y))
    v._soltar(Evento(x + 60, y))
    check(v.marcas[1] == [nota("otra", 500.0)], "y estirar una nota no toca la de la otra hoja", str(v.marcas[1]))

    # --- marcas ocultas
    limpia()
    v._agregar(nota("uno"))
    v._agregar(trazo())
    v.toggle_ver_marcas()
    v.seleccionar_todo()
    v._borrar_seleccion()
    check(v.cuenta_marcas() == 2, "con las marcas ocultas, Ctrl+A y Supr no borran nada", str(v.cuenta_marcas()))
    v._agregar(nota("dos", 300.0))
    check(v.ver_marcas, "y al agregar una, se vuelven a ver")

    # --- la ventana cambia de tamano mientras se escribe
    limpia()
    v.set_modo("texto")
    v._click(Evento(300, 200))
    v._soltar(Evento(300, 200))
    v._editor.insert("1.0", "hola que")
    antes = (app.winfo_width(), app.winfo_height())
    try:
        app.state("normal")
    except Exception:
        pass
    app.geometry("%dx%d+0+0" % (max(800, antes[0] // 2), antes[1] - 40))
    esperar(app, 0.4)
    check(v._editor is not None and v._editor.get("1.0", "end-1c") == "hola que",
          "acomodar la ventana no cierra la nota que se esta escribiendo")
    if v._editor is not None:
        ex, ey = c.coords(v._editor_win)
        esperado = v._a_canvas(*v._editor_xy)
        check(abs(ex - esperado[0]) < 2 and abs(ey - esperado[1]) < 2 and c.canvasx(0) <= ex < c.canvasx(c.winfo_width()),
              "y el cuadro sigue en su lugar, a la vista", str((ex, ey, esperado)))
        v._editor.insert("end", " tal")
        v._cerrar_editor()
    esperar(app, 0.3)
    check([m["texto"] for m in v.marcas.get(0, [])] == ["hola que tal"], "la nota queda entera")
    app.geometry("%dx%d+0+0" % antes)
    esperar(app, 0.4)

    # --- la flecha apretada es un solo paso de deshacer
    limpia()
    v._agregar(nota("la borro"))
    v._agregar(nota("la muevo", 400.0))
    v.seleccion = [0]
    v._borrar_seleccion()
    v.seleccion = [0]
    for _ in range(120):
        v.empujar_seleccion(1, 0)
    v.deshacer()
    movida = v.marcas[0][0]["x"]
    v.deshacer()
    check(movida == 100.0 and v.cuenta_marcas() == 2, "mover con la flecha apretada es un solo paso de Deshacer",
          str((movida, v.cuenta_marcas())))

    # --- una referencia a medias no se ata a otra marca al deshacer
    v.seleccion = [0]
    v.refiriendo = [0]
    v.deshacer()
    check(not v.refiriendo, "deshacer abandona la referencia que se estaba eligiendo")

    # --- un nombre reservado
    limpia()
    v._agregar(nota("ojo"))
    v.seleccion = [0]
    v._refrescar_panel()
    v.pnl_nombre.delete(0, "end")
    v.pnl_nombre.insert(0, "guia-colores")
    v._renombrar()
    check(not v.marcas[0][0]["nombre"].startswith(G.PREFIJO) and "colores" in v.marcas[0][0]["nombre"],
          "una marca no puede tomar un nombre de los numeros de la guia", v.marcas[0][0]["nombre"])

    # --- ir a un resultado con el ayudante ocupado
    limpia()
    v._palabras.clear()
    pedir, pedidos = app.lectura.pedir, []
    app.lectura.pedir = lambda que, *a, **kw: (pedidos.append(que), pedir(que, *a, **kw))[1]
    try:
        v._busqueda.update(aciertos=[(1, (0, 0))], i=-1, faltan=[], buscando=0)
        v._ir_a_acierto(1)
    finally:
        del app.lectura.pedir
    check(v.pno == 1 and v._texto_sel and "palabras" not in pedidos,
          "ir al resultado siguiente no espera al que lee los escaneos", str(pedidos))
    v._olvidar_busqueda()
    v._busqueda.update(q=None, aciertos=[], i=-1)

    # --- una hoja que no se puede leer
    limpia()
    doc = v.doc

    class Roto:
        page_count = 0

        def __getattr__(self, nombre):
            return getattr(doc, nombre)
    v.doc = Roto()
    v.ir_pagina(2)
    v.doc = doc
    check(v.pno == 0 and v.pie.cget("text") == lector.t("pie_hoja_danada") and v.entrada_pag.get() == "1",
          "si el archivo se rompe, avisa y sigue en la hoja que se ve", str((v.pno, v.pie.cget("text"))))
    v.firma_guardada = v._firma()

    # --- el cartel de guardado, en el monitor de la izquierda
    real = app.winfo_rootx
    app.winfo_rootx = lambda: -1300
    try:
        cartel = CARTEL_GUARDADO(app, ruta)
        lugar = cartel.geometry()
        cartel.destroy()
    finally:
        app.winfo_rootx = real
    check("+-" in lugar, "el cartel de guardado sale en el monitor de la ventana", lugar)

    # --- abrir un PDF que ya no esta
    n = len(dialogos)
    app.abrir_pdf(os.path.join(carpeta, "se fue.pdf"))
    check(any(lector.t("app_no_esta")[:30] in d for d in dialogos[n:]) or
          any("se fue" in d for d in dialogos[n:]) and lector.t("app_pdf_danado")[:30] not in str(dialogos[n:]),
          "un PDF que ya no esta no dice que esta danado", str(dialogos[n:])[:200])
    app.visor.firma_guardada = app.visor._firma()
    app.mostrar_biblioteca()

    # --- el borrador: otra ventana, y el disco que se desconecta
    carpeta_real, memoria._carpeta = memoria._carpeta, lambda: os.path.join(tmp, "datos34")
    memoria.ACTIVA = True
    try:
        marcas = {0: [nota("una hora de trabajo")]}
        memoria.guardar_borrador(ruta, marcas)
        otra = ("import sys; sys.path.insert(0, %r); import memoria; memoria._carpeta = lambda: %r; "
                "memoria.ACTIVA = True; r = %r; print(memoria.leer_borrador(r) is None); "
                "memoria.guardar_borrador(r, {0: [dict(texto='b', color=(0, 0, 0))]}); "
                "memoria.borrar_borrador(r); memoria.soltar()" % (AQUI, memoria._carpeta(), ruta))
        r = subprocess.run([sys.executable, "-c", otra], capture_output=True, text=True, timeout=60)
        check(r.stdout.strip() == "True" and memoria.leer_borrador(ruta) == marcas,
              "otra ventana con el mismo PDF no ofrece ni borra el borrador de esta", r.stdout + r.stderr[-200:])
        os.rename(carpeta, carpeta + "_caida")
        marcas[0].append(nota("despues", 300.0))
        memoria.guardar_borrador(ruta, marcas)
        os.rename(carpeta + "_caida", carpeta)
        memoria.soltar()
        check(memoria.leer_borrador(ruta) == marcas, "si se desconecta el disco, el borrador se sigue escribiendo")
        memoria.borrar_borrador(ruta)
        memoria.soltar()
        check(not os.listdir(os.path.join(memoria._carpeta(), "borradores")), "y al terminar no queda nada tirado",
              str(os.listdir(os.path.join(memoria._carpeta(), "borradores"))))
    finally:
        memoria.ACTIVA = False
        memoria._carpeta = carpeta_real


def _reventar(*_a):
    raise OSError("disco lleno")


def main():
    tmp = tempfile.mkdtemp(prefix="autotest_lector_")
    origen = os.path.join(tmp, "manual.pdf")
    pdf_de_prueba(origen)

    print("\n== 1. Abrir el programa y el PDF ==")
    app = lector.App()
    app.update()
    partes = sys.argv[1:] or ["principal", "trabas", "marcas", "resto"]
    if "principal" in partes:
        probar_principal(app, tmp, origen)
    if "trabas" in partes:
        probar_trabas(app, tmp)
    if "marcas" in partes:
        probar_marcas()
        probar_lo_que_llega()
    if "resto" in partes:
        probar_guia()
        probar_raros(app, tmp)
        probar_memoria(tmp)
        probar_teclado(app, tmp)
        probar_aviso_copia(app, tmp)
        probar_fieles(app, tmp)
        probar_gestos(app, tmp)

    print("\n== 16. Sin dialogos inesperados ==")
    # Los que la propia prueba provoca a proposito no cuentan.
    esperados = ("showerror: No se pudo abrir", "askyesnocancel: Hay marcas sin guardar",
                 "askyesno: Marcas sin guardar", "showwarning: Ese es el original")
    inesperados = [d for d in dialogos if not d.startswith(esperados)]
    check(not inesperados, "el programa no tuvo que mostrar ningun error por su cuenta",
          " || ".join(inesperados)[:300])

    app.destroy()
    return resumen(tmp)


def probar_principal(app, tmp, origen):
    """El recorrido entero: abrir, marcar, guardar, reabrir y leer lo guardado."""
    app.abrir_pdf(origen)
    esperar(app, 0.15)      # que ya haya corrido el "hoja entera" del arranque
    v = app.visor
    check(v is not None, "el visor abrio el PDF")
    v.zoom_ancho()
    app.update()
    check(v.doc.page_count == 3, "lee las 3 paginas")
    check(v.zoom > 0.5, "ajusta el zoom al ancho de la ventana", "zoom=%.2f" % v.zoom)
    check(v.modo == "seleccionar", "arranca en modo Seleccionar (el estado en reposo, como en los editores)")
    check(v.pno == 0, "y abre en la primera pagina", "abrio en la %d" % (v.pno + 1))
    check(v.entrada_pag.get() == "1", "el numero de pagina coincide con lo que se ve",
          repr(v.entrada_pag.get()))

    print("\n== 2. Dibujar un trazo con el mouse ==")
    v.set_modo("dibujar")   # ahora el reposo es Seleccionar: para marcar se elige Dibujar
    # Trazo horizontal a media pagina, en coordenadas de pantalla.
    y_pantalla = 200
    v._click(Evento(120, y_pantalla))
    for x in range(130, 320, 12):
        v._arrastre(Evento(x, y_pantalla))
    v._soltar(Evento(320, y_pantalla))
    app.update()
    marcas0 = v.marcas.get(0, [])
    check(len(marcas0) == 1, "quedo 1 marca en la pagina 1", "hay %d" % len(marcas0))
    if marcas0:
        trazo = marcas0[0]["trazos"][0]
        check(len(trazo) >= 5, "el trazo guardo varios puntos", "%d puntos" % len(trazo))
        # Verificar la conversion pantalla -> PDF con el zoom y el centrado reales.
        esperado_x = (v.canvas.canvasx(120) - v.ox) / v.zoom
        esperado_y = (v.canvas.canvasy(y_pantalla) - v.oy) / v.zoom
        check(abs(trazo[0][0] - esperado_x) < 0.6 and abs(trazo[0][1] - esperado_y) < 0.6,
              "el primer punto cayo en el lugar correcto del PDF",
              "guardado (%.1f, %.1f) esperado (%.1f, %.1f)" % (trazo[0][0], trazo[0][1], esperado_x, esperado_y))
        check(0 <= trazo[0][0] <= v.doc[0].rect.width and 0 <= trazo[0][1] <= v.doc[0].rect.height,
              "el punto cae dentro de la hoja")

    print("\n== 2b. El arrastre llega por los eventos reales de la ventana ==")
    # Los pasos anteriores llaman a los manejadores directamente. Esto en cambio
    # inyecta eventos en la ventana como los manda Windows, asi que comprueba lo
    # que falta: que los bind() esten bien conectados. Si alguien renombra un
    # manejador o se olvida un bind, aca se cae.
    v.marcas.clear()
    v.historial.clear()
    v.render()
    app.update()
    c = v.canvas
    c.event_generate("<ButtonPress-1>", x=140, y=180)
    for x in range(150, 300, 14):
        c.event_generate("<B1-Motion>", x=x, y=180)
    c.event_generate("<ButtonRelease-1>", x=300, y=180)
    app.update()
    check(len(v.marcas.get(0, [])) == 1,
          "arrastrar el mouse sobre la ventana dibuja de verdad",
          "quedaron %d marcas" % len(v.marcas.get(0, [])))

    print("\n== 2c. La rueda lee sin salir del modo dibujar ==")
    v.set_zoom(3.0)          # zoom alto para que la pagina no entre entera
    app.update()
    arriba = c.yview()[0]
    c.event_generate("<MouseWheel>", delta=-120, x=400, y=300)
    app.update()
    check(c.yview()[0] > arriba, "la rueda baja por la pagina",
          "%.3f -> %.3f" % (arriba, c.yview()[0]))
    check(v.modo == "dibujar", "y no cambia la herramienta: se lee y se marca sin alternar")
    marcas_antes_rueda = v.cuenta_marcas()
    check(marcas_antes_rueda == 1, "la rueda no deja marcas")
    v.zoom_pagina()
    app.update()

    print("\n== 2d. Con la hoja entera a la vista, la rueda pasa de pagina ==")
    pagina_antes = v.pno
    c.event_generate("<MouseWheel>", delta=-120, x=400, y=300)
    app.update()
    check(v.pno == pagina_antes + 1, "baja a la pagina siguiente",
          "quedo en %d" % (v.pno + 1))
    c.event_generate("<MouseWheel>", delta=120, x=400, y=300)
    app.update()
    check(v.pno == pagina_antes, "y vuelve a la anterior girando al reves")
    v.marcas.clear()
    v.historial.clear()
    v.render()
    app.update()
    # Rehacer el trazo del paso 2 para que sigan los pasos siguientes.
    v._click(Evento(120, y_pantalla))
    for x in range(130, 320, 12):
        v._arrastre(Evento(x, y_pantalla))
    v._soltar(Evento(320, y_pantalla))
    app.update()

    print("\n== 3. Un clic suelto no deja marcas fantasma ==")
    antes = v.cuenta_marcas()
    v._click(Evento(400, 300))
    v._soltar(Evento(400, 300))
    check(v.cuenta_marcas() == antes, "un clic sin arrastrar no deja nada")

    print("\n== 4. El zoom no mueve las marcas ==")
    punto_antes = v.marcas[0][0]["trazos"][0][0]
    v.set_zoom(v.zoom * 1.6)
    app.update()
    punto_despues = v.marcas[0][0]["trazos"][0][0]
    check(punto_antes == punto_despues, "las coordenadas siguen intactas tras hacer zoom")
    v.zoom_ancho()
    app.update()

    print("\n== 5. Escribir una nota ==")
    v.set_modo("texto")
    v._click(Evento(300, 400))
    app.update()
    check(v._editor is not None, "se abrio el cuadro para escribir")
    v._editor.insert("1.0", "Esto no va.\nRevisar el calculo entero.")
    v._cerrar_editor(confirmar=True)
    app.update()
    notas = [m for m in v.marcas.get(0, []) if m["tipo"] == "texto"]
    check(len(notas) == 1, "quedo la nota escrita")
    if notas:
        check(notas[0]["texto"] == "Esto no va.\nRevisar el calculo entero.",
              "la nota conserva el texto completo, con sus saltos de linea")
    check(v.modo == "seleccionar", "vuelve solo a Seleccionar despues de escribir")

    print("\n== 6. Una nota vacia no ensucia el PDF ==")
    antes = v.cuenta_marcas()
    v.set_modo("texto")
    v._click(Evento(350, 600))
    v._cerrar_editor(confirmar=True)
    check(v.cuenta_marcas() == antes, "una nota sin texto se descarta")

    print("\n== 7. Deshacer ==")
    antes = v.cuenta_marcas()
    v.deshacer()
    app.update()
    check(v.cuenta_marcas() == antes - 1, "Ctrl+Z saca la ultima marca")
    v.deshacer()   # deshace el trazo
    app.update()
    check(v.cuenta_marcas() == antes - 2, "y la anterior tambien")

    print("\n== 8. Marcar en varias paginas ==")
    v.set_modo("dibujar")
    v._click(Evento(150, 250))
    for x in range(160, 300, 14):
        v._arrastre(Evento(x, 250))
    v._soltar(Evento(300, 250))
    v.ir_pagina(2)
    app.update()
    check(v.pno == 2, "cambio a la pagina 3")
    v._click(Evento(150, 300))
    for x in range(160, 300, 14):
        v._arrastre(Evento(x, 320))
    v._soltar(Evento(300, 320))
    v.set_modo("texto")
    v._click(Evento(320, 380))
    app.update()
    v._editor.insert("1.0", "Aca falta el diagrama.")
    v._cerrar_editor(confirmar=True)
    app.update()
    check(len(v.marcas.get(0, [])) == 1 and len(v.marcas.get(2, [])) == 2,
          "las marcas quedan en la pagina donde se hicieron",
          "p1=%d p3=%d" % (len(v.marcas.get(0, [])), len(v.marcas.get(2, []))))

    print("\n== 8b. Una nota a medio escribir no se muda de pagina ==")
    # Si se cambia de pagina con las flechas mientras se escribe, la nota tiene
    # que quedar en la pagina donde se estaba escribiendo, no en la nueva.
    v.ir_pagina(1)
    app.update()
    v.set_modo("texto")
    v._click(Evento(300, 350))
    app.update()
    v._editor.insert("1.0", "nota de la pagina 2")
    v.ir_pagina(2)          # como hacer clic en la flecha ">"
    app.update()
    textos_p2 = [m["texto"] for m in v.marcas.get(1, []) if m["tipo"] == "texto"]
    textos_p3 = [m["texto"] for m in v.marcas.get(2, []) if m["tipo"] == "texto"]
    check("nota de la pagina 2" in textos_p2,
          "la nota quedo en la pagina donde se escribio")
    check("nota de la pagina 2" not in textos_p3,
          "y no se mudo a la pagina siguiente")
    v.ir_pagina(1)
    app.update()
    v.set_modo("borrar")
    for i, m in enumerate(list(v.marcas.get(1, []))):
        if m.get("texto") == "nota de la pagina 2":
            v.marcas[1].pop(i)
            break
    v.render()
    app.update()

    print("\n== 8c. Cancelar una nota mientras se escribe ==")
    v.ir_pagina(0)
    app.update()
    antes = v.cuenta_marcas()
    v.set_modo("texto")
    v._click(Evento(300, 300))
    app.update()
    v._editor.insert("1.0", "esto lo escribi sin querer")
    v.deshacer()            # Ctrl+Z mientras se escribe
    app.update()
    check(v.cuenta_marcas() == antes,
          "Ctrl+Z mientras se escribe cancela la nota y no borra nada mas",
          "habia %d, quedaron %d" % (antes, v.cuenta_marcas()))
    check(v._editor is None, "y cierra el cuadro de texto")

    print("\n== 8d. Saltar a una pagina escribiendo el numero ==")
    v.entrada_pag.delete(0, "end")
    v.entrada_pag.insert(0, "3")
    v._saltar_a_pagina()
    app.update()
    check(v.pno == 2, "escribir 3 y apretar Enter lleva a la pagina 3",
          "quedo en %d" % (v.pno + 1))
    v.entrada_pag.delete(0, "end")
    v.entrada_pag.insert(0, "999")
    v._saltar_a_pagina()
    app.update()
    check(v.pno == v.doc.page_count - 1, "un numero de mas no rompe: va a la ultima")
    v.entrada_pag.delete(0, "end")
    v.entrada_pag.insert(0, "hola")
    v._saltar_a_pagina()
    app.update()
    check(v.pno == v.doc.page_count - 1 and v.entrada_pag.get() == str(v.pno + 1),
          "y si se escribe cualquier cosa, se repone el numero real")
    v.ir_pagina(0)
    app.update()

    print("\n== 8e. Arreglos que salieron de la revision con agentes ==")
    # Este bloque marca y desmarca para probar; se guarda el estado y se repone
    # al final, porque los pasos que siguen cuentan con las marcas de antes.
    copia_marcas = dict((p, list(l)) for p, l in v.marcas.items())
    copia_historial = list(v.historial)
    copia_firma = v.firma_guardada

    # (a) El zoom no puede tirar la lectura al principio de la hoja.
    v.zoom_ancho()
    app.update()
    c.yview_moveto(0.5)
    app.update()
    antes_y = c.yview()[0]
    v.set_zoom(v.zoom * 1.3)
    app.update()
    check(abs(c.yview()[0] - antes_y) < 0.12,
          "al hacer zoom se queda donde se estaba leyendo",
          "%.2f -> %.2f" % (antes_y, c.yview()[0]))
    v.zoom_pagina()
    app.update()

    # (b) Una nota junto al borde derecho tiene que entrar entera en la hoja.
    ancho_hoja = v.doc[v.pno].rect.width
    v.set_modo("texto")
    borde = v._a_canvas(ancho_hoja - 12, 200)
    v._click(Evento(int(borde[0]), int(borde[1] - c.canvasy(0))))
    app.update()
    v._editor.insert("1.0", "nota pegada al borde derecho")
    v._cerrar_editor(confirmar=True)
    app.update()
    nota = [m for m in v.marcas.get(v.pno, []) if m["tipo"] == "texto"][-1]
    check(nota["x"] + A.ANCHO_NOTA <= ancho_hoja + 0.5,
          "una nota junto al borde derecho se corre para entrar entera en la hoja",
          "x=%.0f + %.0f vs hoja %.0f" % (nota["x"], A.ANCHO_NOTA, ancho_hoja))

    # (c) Un temblor de 3 px no puede quedar como marca.
    antes = v.cuenta_marcas()
    v.set_modo("dibujar")
    v._click(Evento(500, 400))
    v._arrastre(Evento(502, 401))
    v._arrastre(Evento(503, 402))
    v._soltar(Evento(503, 402))
    check(v.cuenta_marcas() == antes, "un tiron de pocos pixeles no deja marca")

    # (d) Deshacer hasta volver al estado guardado apaga el "sin guardar".
    v.marcas.clear()
    v.historial.clear()
    v.firma_guardada = v._firma()
    v.render()
    app.update()
    check(not v.sucio, "recien abierto no figura como 'sin guardar'")
    v._click(Evento(150, 250))
    for x in range(160, 300, 14):
        v._arrastre(Evento(x, 250))
    v._soltar(Evento(300, 250))
    app.update()
    check(v.sucio, "al marcar algo si figura como 'sin guardar'")
    v.deshacer()
    app.update()
    check(not v.sucio,
          "y al deshacerlo vuelve a estar limpio, sin pedir guardar lo que ya no cambio")
    # Reponer lo que habia antes de este bloque.
    v.marcas.clear()
    v.marcas.update(copia_marcas)
    v.historial[:] = copia_historial
    v.firma_guardada = copia_firma
    v.ir_pagina(0)
    v.render()
    app.update()

    def trazo(desde_x, y, hasta_x=None, paso=14):
        """Dibuja de verdad, por los manejadores, como lo haria el mouse."""
        hasta_x = hasta_x or (desde_x + 150)
        v._click(Evento(desde_x, y))
        for x in range(desde_x + paso, hasta_x, paso):
            v._arrastre(Evento(x, y))
        v._soltar(Evento(hasta_x, y))
        app.update()

    def a_evento(px, py):
        """Punto del PDF -> evento de mouse, con el scroll y el centrado reales."""
        cx, cy = v._a_canvas(px, py)
        return Evento(int(cx - c.canvasx(0)), int(cy - c.canvasy(0)))

    def empezar_limpio():
        v.ir_pagina(0)
        v.zoom_pagina()
        v.marcas.clear()
        del v.historial[:]
        del v.rehacer_pila[:]
        v._limpiar_seleccion()
        v.render()
        app.update()

    print("\n== 8f. Rehacer (Ctrl+Y) ==")
    empezar_limpio()
    v.set_modo("dibujar")
    trazo(150, 250)
    antes = v.cuenta_marcas()
    check(antes == 1, "hay una marca para probar", "hay %d" % antes)
    v.deshacer()
    app.update()
    check(v.cuenta_marcas() == 0, "deshacer saca la marca",
          "quedaron %d" % v.cuenta_marcas())
    v.rehacer()
    app.update()
    check(v.cuenta_marcas() == 1, "y rehacer la devuelve",
          "quedaron %d" % v.cuenta_marcas())
    v.set_modo("dibujar")
    v.deshacer()
    trazo(400, 300)
    check(not v.rehacer_pila, "marcar algo nuevo corta la rama de rehacer")

    print("\n== 8g. Modo Seleccionar: elegir y mover ==")
    empezar_limpio()
    v.set_modo("dibujar")
    trazo(150, 250)
    v.set_modo("seleccionar")
    check(v.modo == "seleccionar", "la herramienta existe y se puede elegir")
    objetivo = v.marcas[0][0]
    r = v._bbox(objetivo)
    ev = a_evento((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2)
    v._click_seleccionar(ev)
    app.update()
    check(v.seleccion == [0], "clic encima de una marca la selecciona",
          "seleccion=%s" % v.seleccion)
    check(v.panel.winfo_ismapped(), "y aparece el panel de la derecha")

    x_antes = objetivo["trazos"][0][0][0]
    v._arrastre_seleccionar(Evento(ev.x + 40, ev.y + 25))
    v._soltar_seleccionar(None)
    app.update()
    objetivo = v.marcas[0][0]
    corrimiento = objetivo["trazos"][0][0][0] - x_antes
    check(corrimiento > 5, "arrastrarla la mueve de lugar",
          "se corrio %.1f pt" % corrimiento)
    check(v.sucio, "y eso cuenta como cambio sin guardar")
    v.deshacer()
    app.update()
    check(abs(v.marcas[0][0]["trazos"][0][0][0] - x_antes) < 0.5,
          "y el movimiento se puede deshacer")

    print("\n== 8h. Cambiar color y grosor de lo seleccionado ==")
    v.seleccion = [0]
    v._cambiar_color(COLOR_VERDE)
    app.update()
    check(v.marcas[0][0]["color"] == COLOR_VERDE, "cambia el color del dibujo elegido",
          str(v.marcas[0][0]["color"]))
    v._cambiar_grosor(6.0)
    app.update()
    check(v.marcas[0][0]["grosor"] == 6.0, "y el grosor")
    v.deshacer()
    app.update()
    check(v.marcas[0][0]["grosor"] != 6.0, "el cambio de grosor se deshace")
    v.deshacer()
    app.update()
    check(v.marcas[0][0]["color"] != COLOR_VERDE, "y el de color tambien")

    print("\n== 8i. Unificar varios dibujos en uno ==")
    empezar_limpio()
    v.set_modo("dibujar")
    for y in (200, 240, 280):
        trazo(150, y)
    check(len(v.marcas.get(0, [])) == 3, "hay 3 dibujos sueltos",
          "hay %d" % len(v.marcas.get(0, [])))
    v.set_modo("seleccionar")
    v.seleccion = [0, 1, 2]
    v._unificar()
    app.update()
    check(len(v.marcas[0]) == 1, "unificar los deja como una sola marca",
          "quedaron %d" % len(v.marcas[0]))
    check(len(v.marcas[0][0]["trazos"]) == 3,
          "y esa marca conserva los 3 trazos adentro",
          "%d trazos" % len(v.marcas[0][0]["trazos"]))
    v.deshacer()
    app.update()
    check(len(v.marcas[0]) == 3, "unificar tambien se puede deshacer",
          "quedaron %d" % len(v.marcas[0]))

    print("\n== 8j. Nombre interno de la marca ==")
    v.seleccion = [0]
    v._refrescar_panel()
    app.update()
    check(v.pnl_nombre.get().startswith("dibujo-p01"),
          "propone un nombre legible solo", repr(v.pnl_nombre.get()))
    v.pnl_nombre.delete(0, "end")
    v.pnl_nombre.insert(0, "el titulo esta mal")
    v._renombrar()
    app.update()
    check(v.marcas[0][0].get("nombre") == "el titulo esta mal",
          "se le puede poner el nombre que uno quiera",
          repr(v.marcas[0][0].get("nombre")))

    print("\n== 8k. Seleccionar y copiar texto del documento ==")
    v.set_modo("seleccionar")
    palabras = v._palabras_pagina()
    check(len(palabras) > 0, "el visor ve las palabras del manual",
          "%d palabras" % len(palabras))
    if palabras:
        primera, ultima = palabras[0], palabras[min(3, len(palabras) - 1)]
        v._seleccionar_texto((primera[0] + 1, primera[1] + 1),
                             (ultima[2] - 1, ultima[3] - 1))
        check(len(v._texto_sel) > 0, "arrastrar sobre el texto lo selecciona",
              repr(v._texto_sel)[:60])
        check("PAGINA 1" in v._texto_sel or "MANUAL" in v._texto_sel,
              "y es el texto de verdad del manual", repr(v._texto_sel)[:60])
        v.copiar_texto()
        app.update()
        try:
            pegado = app.clipboard_get()
        except Exception:
            pegado = ""
        check(pegado == v._texto_sel, "Ctrl+C lo deja en el portapapeles",
              repr(pegado)[:60])

    # Los bloques 8f..8k barrieron las marcas para probar en limpio. Se repone
    # lo que esperan los pasos que siguen: una marca en la pagina 1, y en la 3
    # un trazo mas la nota del diagrama.
    empezar_limpio()
    v.set_modo("dibujar")
    trazo(150, 250)
    v.ir_pagina(2)
    app.update()
    trazo(150, 320)
    v.set_modo("texto")
    v._click(Evento(320, 380))
    app.update()
    v._editor.insert("1.0", "Aca falta el diagrama.")
    v._cerrar_editor(confirmar=True)
    v.ir_pagina(0)
    v.set_modo("dibujar")
    app.update()

    print("")
    print("== 8l. Nota atada a una frase: se elige DONDE ponerla ==")
    empezar_limpio()
    v.set_modo("seleccionar")
    palabras = v._palabras_pagina()
    primera, ultima = palabras[0], palabras[min(3, len(palabras) - 1)]
    v._seleccionar_texto((primera[0] + 1, primera[1] + 1), (ultima[2] - 1, ultima[3] - 1))
    frase = v._texto_sel
    check(bool(frase), "hay una frase del documento elegida", repr(frase)[:50])

    check(v.comentar_seleccion(), "\"Comentar esta frase\" arranca el pedido")
    app.update()
    check(v.modo == "texto", "deja el programa en modo Texto, esperando el clic",
          "quedo en %s" % v.modo)
    check(v._editor is None, "y todavia no abre ningun cuadro: primero se elige el lugar")
    check(v.ancla_pendiente is not None, "se acuerda de la frase mientras tanto")

    # Ahora si: el clic donde se quiera la nota.
    v._click(Evento(260, 430))
    app.update()
    check(v._editor is not None, "al hacer clic se abre el cuadro para escribir")
    v._editor.insert("1.0", "Esto hay que revisarlo.")
    v._cerrar_editor(confirmar=True)
    app.update()
    notas = [m for m in v.marcas.get(0, []) if m["tipo"] == "texto"]
    check(len(notas) == 1, "quedo la nota donde se hizo clic")
    check(bool(notas[0].get("ancla")), "y quedo atada a la frase elegida antes")
    if notas[0].get("ancla"):
        check(notas[0]["ancla"]["cita"] == frase,
              "la frase guardada es exactamente la que se eligio",
              repr(notas[0]["ancla"]["cita"])[:50])
    check(v.ancla_pendiente is None, "y la frase pendiente se consume, no queda pegada")
    check(v.modo == "seleccionar", "despues vuelve solo a Seleccionar")

    print("")
    print("== 8m. Sin elegir texto, la nota sigue siendo suelta (nada cambia) ==")
    v.set_modo("texto")
    v._click(Evento(200, 560))
    app.update()
    v._editor.insert("1.0", "Nota suelta de toda la vida.")
    v._cerrar_editor(confirmar=True)
    app.update()
    sueltas = [m for m in v.marcas.get(0, []) if m["tipo"] == "texto" and not m.get("ancla")]
    check(len(sueltas) == 1, "la nota sin frase elegida queda suelta, como siempre")

    print("")
    print("== 8m2. Un dibujo tambien se puede atar a una frase ==")
    v.set_modo("seleccionar")
    v._seleccionar_texto((primera[0] + 1, primera[1] + 1), (ultima[2] - 1, ultima[3] - 1))
    check(v.dibujar_sobre_seleccion(), "\"Dibujar sobre esta frase\" arranca el pedido")
    app.update()
    check(v.modo == "dibujar", "deja el programa en modo Dibujar")
    trazo(150, 600)
    dibujos = [m for m in v.marcas.get(0, []) if m["tipo"] == "lapiz"]
    check(len(dibujos) == 1 and bool(dibujos[0].get("ancla")),
          "el dibujo que se hace despues queda atado a esa frase")

    print("")
    print("== 8m3. Escape cancela lo que estaba por atarse ==")
    v.set_modo("seleccionar")
    v._seleccionar_texto((primera[0] + 1, primera[1] + 1), (ultima[2] - 1, ultima[3] - 1))
    v.comentar_seleccion()
    app.update()
    check(v.ancla_pendiente is not None, "hay una frase esperando")
    check(v.cancelar_pendientes(), "Esc la cancela")
    check(v.ancla_pendiente is None, "y ya no queda nada pendiente")

    print("")
    print("== 8m4. Referencia: atar una marca a otra marca ==")
    empezar_limpio()
    v.set_modo("dibujar")
    trazo(150, 250)
    trazo(150, 330)
    v.marcas[0][0]["nombre"] = "el-titulo"
    v.set_modo("seleccionar")
    v.seleccion = [1]
    v.elegir_referencia()
    app.update()
    check(v.refiriendo == [1], "queda esperando que se elija la referencia")
    # Clic sobre la otra marca.
    r = v._bbox(v.marcas[0][0])
    ev = a_evento((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2)
    v._click_seleccionar(ev)
    app.update()
    check(v.marcas[0][1].get("ref") == "el-titulo",
          "la marca queda referida a la otra por su nombre",
          repr(v.marcas[0][1].get("ref")))
    check(not v.refiriendo, "y el modo referencia se cierra solo")
    check(v.seleccion == [1], "dejando elegida la marca que se estaba editando")
    v.soltar_ancla()
    app.update()
    check(not v.marcas[0][1].get("ref"), "\"Quitar\" le saca la referencia")

    print("")
    print("== 8n. El ancla sobrevive al guardar ==")
    empezar_limpio()
    v.set_modo("seleccionar")
    v._seleccionar_texto((primera[0] + 1, primera[1] + 1), (ultima[2] - 1, ultima[3] - 1))
    frase = v._texto_sel
    v.comentar_seleccion()
    app.update()
    v._click(Evento(260, 430))
    app.update()
    v._editor.insert("1.0", "Nota atada de prueba.")
    v._cerrar_editor(confirmar=True)
    app.update()
    destino_ancla = os.path.join(tmp, "con-ancla.pdf")
    lector.filedialog.asksaveasfilename = lambda **kw: destino_ancla
    v.guardar()
    app.update()
    # La primera vez sale el cartel con el mensaje para el chat. Es modal (se
    # queda con el mouse): se cierra como lo cerraria una persona, con "Listo".
    check(v.dialogo_guardado is not None, "la primera vez aparece el cartel de guardado")
    if v.dialogo_guardado is not None:
        v.dialogo_guardado.destroy()
        app.update()
    d = pymupdf.open(destino_ancla)
    recargadas = A.cargar(d)
    d.close()
    con_ancla = [m for l in recargadas.values() for m in l if m.get("ancla")]
    check(len(con_ancla) == 1, "al reabrir, la nota sigue atada a su frase",
          "%d con ancla" % len(con_ancla))
    if con_ancla:
        check(con_ancla[0]["ancla"]["cita"] == frase,
              "y la frase es la misma, palabra por palabra")
    check(sum(len(l) for l in recargadas.values()) == 1,
          "el resaltado no aparece como una marca aparte: va dentro de su nota",
          "hay %d marcas" % sum(len(l) for l in recargadas.values()))

    print("")
    print("== 8o. El agente recibe la frase, sin tener que deducirla ==")
    r = subprocess.run([sys.executable, os.path.join(AQUI, "leer_devolucion.py"),
                        destino_ancla, "--solo-marcas", "--png-dir", os.path.join(tmp, "png3")],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    salida = r.stdout or ""
    check("NOTA SOBRE UNA FRASE" in salida, "el informe la marca como atada a una frase")
    check(frase[:30] in salida, "y cita la frase del documento", repr(frase[:30]))

    print("")
    print("== 8p. El panel no mueve la hoja al abrirse ==")
    empezar_limpio()
    v.set_modo("dibujar")
    trazo(150, 250)
    v.set_modo("seleccionar")
    app.update()
    ancho_antes = v.canvas.winfo_width()
    zoom_antes = v.zoom
    r = v._bbox(v.marcas[0][0])
    v._click_seleccionar(a_evento((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2))
    app.update()
    check(v.panel.winfo_ismapped(), "el panel aparece al elegir")
    check(v.canvas.winfo_width() == ancho_antes,
          "y la hoja NO cambia de ancho: el panel va superpuesto",
          "%d -> %d" % (ancho_antes, v.canvas.winfo_width()))
    check(abs(v.zoom - zoom_antes) < 0.001, "ni cambia el zoom, asi que no salta de lugar")

    print("\n== 8q. Fit to size: el recuadro de la nota se ajusta al texto ==")
    corta = A.rect_nota(100, 100, "ok")
    larga = A.rect_nota(100, 100, "una nota bastante mas larga que la otra para comparar")
    check(corta.width < larga.width, "una nota corta ocupa menos ancho que una larga",
          "corta=%.0f larga=%.0f" % (corta.width, larga.width))
    check(corta.width >= A.ANCHO_MIN_NOTA - 0.5, "pero nunca baja del minimo legible",
          "%.0f" % corta.width)
    check(larga.width <= A.ANCHO_NOTA + 0.5, "ni pasa del ancho maximo", "%.0f" % larga.width)
    parrafo = A.rect_nota(100, 100, "palabra " * 40)
    check(parrafo.width <= A.ANCHO_NOTA + 0.5 and parrafo.height > larga.height,
          "un texto largo se parte en varias lineas en vez de seguir ensanchando")

    print("\n== 8r. El ojito muestra y oculta las marcas sin borrarlas ==")
    empezar_limpio()
    v.set_modo("dibujar")
    trazo(150, 250)
    n = v.cuenta_marcas()
    v.toggle_ver_marcas()
    app.update()
    check(not v.ver_marcas and v.cuenta_marcas() == n,
          "apagar el ojito oculta las marcas pero no las borra", "quedan %d" % v.cuenta_marcas())
    v.toggle_ver_marcas()
    app.update()
    check(v.ver_marcas and v.cuenta_marcas() == n, "y volver a encenderlo las trae de vuelta")

    print("\n== 8s. Boton derecho: recuadro por area (estilo RTS) ==")
    empezar_limpio()
    v.set_modo("dibujar")
    trazo(150, 250, 300)
    r = v._bbox(v.marcas[0][0])
    v._rts_inicio(a_evento(r.x0 - 8, r.y0 - 8))
    v._rts_mover(a_evento(r.x1 + 8, r.y1 + 8))
    v._rts_soltar(a_evento(r.x1 + 8, r.y1 + 8))
    app.update()
    check(v.modo == "seleccionar", "soltar el recuadro pasa a modo Seleccionar")
    check(v.seleccion == [0], "y agarra la marca que quedo dentro del recuadro",
          "seleccion=%s" % v.seleccion)
    empezar_limpio()
    palabras = v._palabras_pagina()
    pa, pb = palabras[0], palabras[min(3, len(palabras) - 1)]
    v._rts_inicio(a_evento(pa[0] - 2, pa[1] - 2))
    v._rts_soltar(a_evento(pb[2] + 2, pb[3] + 2))
    app.update()
    check(len(v._texto_sel) > 0, "un recuadro sobre un vacio elige el texto del documento",
          repr(v._texto_sel)[:50])

    print("\n== 8t. La manito (ruedita) agarra y suelta la hoja ==")
    empezar_limpio()
    v._pan_inicio(Evento(400, 400))
    check(v._pan is True, "apretar la ruedita agarra la hoja")
    v._pan_mover(Evento(400, 340))
    v._pan_fin(Evento(400, 340))
    check(v._pan is None, "y al soltar la suelta")

    def elegir_frase():
        palabras = v._palabras_pagina()
        pa, pb = palabras[0], palabras[min(3, len(palabras) - 1)]
        v._seleccionar_texto((pa[0] + 1, pa[1] + 1), (pb[2] - 1, pb[3] - 1))
        return v._texto_sel

    class Tecla:
        """Una tecla falsa, con lo unico que mira App._tecla."""

        def __init__(self, keysym, state=0):
            self.keysym, self.state = keysym, state

    print("\n== 8u. Una frase abandonada no se pega a la marca siguiente ==")
    empezar_limpio()
    v.set_modo("seleccionar")
    elegir_frase()
    v.comentar_seleccion()
    v._click(Evento(260, 430))
    app.update()
    v._cerrar_editor(confirmar=True)        # la nota quedo vacia: se abandona
    app.update()
    check(v.ancla_pendiente is None, "cerrar una nota vacia abandona la frase pendiente")
    v.set_modo("texto")
    v._click(Evento(200, 560))
    app.update()
    v._editor.insert("1.0", "nota nueva")
    v._cerrar_editor(confirmar=True)
    app.update()
    nuevas = [m for m in v.marcas.get(0, []) if m.get("texto") == "nota nueva"]
    check(len(nuevas) == 1 and not nuevas[0].get("ancla"), "y la nota siguiente queda suelta")
    v.set_modo("seleccionar")
    elegir_frase()
    v.dibujar_sobre_seleccion()
    v.set_modo("texto")                     # se arrepiente y cambia de herramienta
    check(v.ancla_pendiente is None, "cambiar de herramienta tambien abandona la frase pendiente")
    v.set_modo("seleccionar")

    print("\n== 8v. Una referencia a medio elegir no cruza de pagina ==")
    empezar_limpio()
    v.set_modo("dibujar")
    trazo(150, 250)
    v.set_modo("seleccionar")
    v.seleccion = [0]
    v.elegir_referencia()
    v.ir_pagina(1)
    app.update()
    check(not v.refiriendo, "al pasar de pagina se cancela la referencia a medio elegir")
    v.ir_pagina(0)
    app.update()

    print("\n== 8w. Todo cambio cuenta como 'sin guardar' ==")
    empezar_limpio()
    v.set_modo("texto")
    v._click(Evento(260, 430))
    app.update()
    v._editor.insert("1.0", "nota de color")
    v._cerrar_editor(confirmar=True)
    app.update()
    v.firma_guardada = v._firma()
    check(not v.sucio, "recien guardada no figura como 'sin guardar'")
    v.seleccion = [len(v.marcas[0]) - 1]
    v._cambiar_color(COLOR_VERDE)
    check(v.sucio, "cambiar el color de una nota cuenta como cambio")
    v.firma_guardada = v._firma()
    v._refrescar_panel()
    v.pnl_nombre.delete(0, "end")
    v.pnl_nombre.insert(0, "otro-nombre")
    v._renombrar()
    check(v.sucio, "y renombrarla tambien")

    print("\n== 8x. Un circulo no tapa el texto de adentro ==")
    import math
    empezar_limpio()
    cx, cy, radio = 200.0, 300.0, 60.0
    circulo = [(cx + radio * math.cos(a / 30.0 * 2 * math.pi),
                cy + radio * math.sin(a / 30.0 * 2 * math.pi)) for a in range(31)]
    v.marcas.setdefault(0, []).append({"tipo": "lapiz", "trazos": [circulo],
                                       "color": (0.88, 0.19, 0.19), "grosor": 2.0})
    v.render()
    app.update()
    check(v._marca_en((cx, cy)) is None, "un clic en el centro de un circulo no lo agarra")
    check(v._marca_en((cx + radio, cy)) == 0, "un clic sobre el trazo si")

    print("\n== 8y. Con el ojito apagado, las marcas no se tocan ==")
    v.toggle_ver_marcas()
    app.update()
    check(v._marca_en((cx + radio, cy)) is None, "una marca oculta no se puede agarrar")
    v.set_modo("borrar")
    check(v.ver_marcas, "elegir Borrar vuelve a mostrar las marcas")
    v.set_modo("seleccionar")

    print("\n== 8z. Editar una nota atada no le borra la frase; cancelar no la borra ==")
    empezar_limpio()
    v.set_modo("seleccionar")
    frase = elegir_frase()
    v.comentar_seleccion()
    v._click(Evento(260, 430))
    app.update()
    v._editor.insert("1.0", "nota atada")
    v._cerrar_editor(confirmar=True)
    app.update()
    i = next(k for k, m in enumerate(v.marcas[0]) if m.get("texto") == "nota atada")
    v.seleccion = [i]
    v._editar_nota_seleccionada()
    app.update()
    v._editor.delete("1.0", "end")
    v._editor.insert("1.0", "nota atada y editada")
    v._cerrar_editor(confirmar=True)
    app.update()
    editada = [m for m in v.marcas[0] if m.get("texto") == "nota atada y editada"]
    check(len(editada) == 1 and (editada[0].get("ancla") or {}).get("cita") == frase,
          "editar una nota atada conserva su frase")
    n = v.cuenta_marcas()
    v.seleccion = [v.marcas[0].index(editada[0])]
    v._editar_nota_seleccionada()
    app.update()
    v._editor.insert("end", " y algo mas")
    v.deshacer()                            # Ctrl+Z mientras se edita = cancelar
    app.update()
    check(v.cuenta_marcas() == n and any(m.get("texto") == "nota atada y editada"
                                         for m in v.marcas[0]),
          "cancelar la edicion deja la nota como estaba (antes la borraba)")

    print("\n== 8aa. Ancho de la nota con la manija ==")
    empezar_limpio()
    v.set_modo("texto")
    v._click(Evento(120, 430))
    app.update()
    v._editor.insert("1.0", "una nota bastante larga que se parte en varios renglones "
                            "cuando la caja es angosta")
    v._cerrar_editor(confirmar=True)
    app.update()
    i = len(v.marcas[0]) - 1
    mk = v.marcas[0][i]
    antes = len(A.lineas_nota(mk["texto"], mk.get("ancho")))
    v.set_modo("seleccionar")
    v.seleccion = [i]
    v.render()
    app.update()
    v.firma_guardada = v._firma()
    v._empezar_manija(i, "der")
    v._redimensionar((v._pagina().rect.width, mk["y"]))
    v._soltar_seleccionar(None)
    app.update()
    mk = v.marcas[0][i]
    despues = len(A.lineas_nota(mk["texto"], mk.get("ancho")))
    check(despues < antes, "ensanchar la nota con la manija la deja en menos renglones",
          "%d -> %d" % (antes, despues))
    check(v._bbox(mk).x1 <= v._pagina().rect.width + 0.5, "sin salirse de la hoja")
    check(v.sucio, "y cuenta como cambio sin guardar")
    r = A.rect_nota(mk["x"], mk["y"], mk["texto"], mk.get("ancho"))
    mas_ancha = max(A._ancho_texto(l) for l in A.lineas_nota(mk["texto"], mk.get("ancho")))
    check(abs((r.width - 2 * A.PAD_NOTA) - max(mas_ancha, A.ANCHO_MIN_NOTA - 2 * A.PAD_NOTA)) < 0.5,
          "la caja mide justo su renglon mas ancho: sin aire a la derecha")
    check(abs(mk["ancho"] - (v._pagina().rect.width - mk["x"])) < 0.6,
          "el ancho queda exacto donde se solto la manija (el borde de la hoja)")

    print("\n== 8ab. En modo Texto, clic sobre una nota la edita ==")
    empezar_limpio()
    v.set_modo("texto")
    v._click(Evento(260, 430))
    app.update()
    v._editor.insert("1.0", "editame")
    v._cerrar_editor(confirmar=True)
    app.update()
    r = v._bbox(v.marcas[0][0])
    v.set_modo("texto")
    v._click(a_evento((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2))
    app.update()
    check(v._editor is not None and v._editor.get("1.0", "end-1c") == "editame",
          "abre esa misma nota para editarla, en vez de otra encima")
    v._cerrar_editor(confirmar=True)
    app.update()
    check(v.cuenta_marcas() == 1, "y no suma una nota de mas")

    print("\n== 8ac. Buscar en el documento ==")
    empezar_limpio()
    v.abrir_busqueda()
    v.entrada_buscar.delete(0, "end")
    v.entrada_buscar.insert(0, "anticheat")
    v.buscar(1)
    app.update()
    check("anticheat" in v._texto_sel, "encuentra el texto y lo deja elegido", repr(v._texto_sel))
    check(v.lbl_buscar.cget("text").startswith("1 de 3"), "y dice cuantos hay",
          v.lbl_buscar.cget("text"))
    v.buscar(1)
    app.update()
    check(v.pno == 1, "Enter pasa al siguiente, en la otra pagina", "pagina %d" % (v.pno + 1))
    v.cerrar_busqueda()
    v.ir_pagina(0)
    app.update()

    print("\n== 8ad. Teclas: Esc, Ctrl y flechas ==")
    empezar_limpio()
    app._tecla(Tecla("Escape"))
    check(app.visor is v, "Esc sin nada elegido NO cierra el documento")
    v.set_modo("dibujar")
    trazo(150, 250)
    v.set_modo("seleccionar")
    v.seleccion = [0]
    x0 = v.marcas[0][0]["trazos"][0][0][0]
    app._tecla(Tecla("Right"))
    check(abs(v.marcas[0][0]["trazos"][0][0][0] - x0 - 1.0) < 0.01,
          "con algo elegido, la flecha lo mueve 1 pt")
    app._tecla(Tecla("Escape"))
    check(v.seleccion == [], "Esc suelta lo elegido")
    app._tecla(Tecla("d", state=0x0004))
    check(v.modo == "seleccionar", "Ctrl+D no cambia de herramienta")

    print("\n== 8ae. Ya no hay mensaje para pegar en el chat ==")
    # La devolucion se explica sola (hoja-guia): el prompt quedo obsoleto.
    check(not hasattr(lector, "mensaje_para_el_chat") and not hasattr(v, "copiar_prompt"),
          "no queda el mensaje ni el \"Copiar prompt\"")

    print("\n== 8af. Barra estandar: Seleccionar primero y la letra subrayada ==")
    empezar_limpio()
    check(list(v.btn_modo) == ["seleccionar", "dibujar", "texto", "resaltar", "borrar"],
          "Seleccionar es la primera herramienta", str(list(v.btn_modo)))
    xs = [v.btn_modo[m].winfo_x() for m in ("seleccionar", "dibujar", "texto", "resaltar", "borrar")]
    check(xs == sorted(xs), "y asi se ven de izquierda a derecha", str(xs))
    check(all(int(b.cget("underline")) == 0 for b in v.btn_modo.values()),
          "cada herramienta tiene subrayada la primera letra")
    for letra, modo in (("d", "dibujar"), ("t", "texto"), ("r", "resaltar"), ("b", "borrar"),
                        ("s", "seleccionar")):
        app._tecla(Tecla(letra))
        check(v.modo == modo, "la letra %s elige %s" % (letra.upper(), modo))
    app._tecla(Tecla("d", state=0x20000))
    check(v.modo == "dibujar", "Alt + la letra subrayada tambien elige la herramienta")
    v.set_modo("seleccionar")
    lector.idiomas.set_idioma("en", persistir=False)
    check(lector.atajo_de("borrar") == "e", "en ingles, Erase se elige con la E")
    check(lector.atajo_de("resaltar") == "h", "en ingles, Highlight se elige con la H")
    check(len({lector.atajo_de(m) for m in lector.HERRAMIENTAS}) == len(lector.HERRAMIENTAS),
          "en ingles ninguna letra de herramienta se repite")
    lector.idiomas.set_idioma("es", persistir=False)
    pagina = v.pno
    app._tecla(Tecla("space"))
    check(v.pno == pagina, "la barra espaciadora no hace nada (ni pasa de pagina)")

    print("\n== 8af2. Resaltar (el resaltador clasico) ==")
    empezar_limpio()
    palabras = v._palabras_pagina()
    w0, w1 = palabras[0], palabras[min(3, len(palabras) - 1)]
    x0, y0 = v._a_canvas((w0[0] + w0[2]) / 2, (w0[1] + w0[3]) / 2)
    x1, y1 = v._a_canvas((w1[0] + w1[2]) / 2, (w1[1] + w1[3]) / 2)
    ox, oy = v.canvas.canvasx(0), v.canvas.canvasy(0)
    v.set_modo("resaltar")
    v._click(Evento(x0 - ox, y0 - oy))
    v._arrastre(Evento(x1 - ox, y1 - oy))
    v._soltar(Evento(x1 - ox, y1 - oy))
    res = [m for m in v.marcas.get(v.pno, []) if m["tipo"] == "resaltado"]
    check(len(res) == 1 and res[0]["cita"], "arrastrar con Resaltar deja el texto resaltado",
          str(res)[:120])
    check(v.modo == "resaltar", "y la herramienta queda puesta para seguir resaltando")
    check(v._clave_imagen[1] != (), "la hoja se vuelve a pintar con el resaltado adentro")
    v.deshacer()
    check(not [m for m in v.marcas.get(v.pno, []) if m["tipo"] == "resaltado"],
          "Ctrl+Z saca el resaltado")
    v.set_modo("seleccionar")
    v._seleccionar_texto((w0[0] + 1, w0[1] + 1), (w1[0] + 1, w1[1] + 1))
    app._tecla(Tecla("r"))
    check(sum(1 for m in v.marcas.get(v.pno, []) if m["tipo"] == "resaltado") == 1
          and v.modo == "seleccionar",
          "con texto elegido, la R lo resalta de una (como Acrobat)")
    hl = os.path.join(tmp, "resaltado-devolucion.pdf")
    A.guardar(v.ruta, hl, v.marcas)
    d = pymupdf.open(hl)
    G.quitar_hojas(d)
    tipos = [an.type[1] for an in d[v.pno].annots()]
    d.close()
    check("Highlight" in tipos, "se guarda como resaltado estandar del PDF (Highlight)", str(tipos))
    d = pymupdf.open(hl)
    vuelta = [m for m in A.cargar(d).get(v.pno, []) if m["tipo"] == "resaltado"]
    d.close()
    check(len(vuelta) == 1 and vuelta[0]["cita"], "y al reabrir vuelve como resaltado")
    v.deshacer()

    print("\n== 8ag. Ocultar marcas: arriba, con estado y accion a la vista ==")
    empezar_limpio()
    check(str(v.btn_ojo).startswith(str(v.barra)), "el boton esta en la barra de arriba")
    check(v.btn_ojo.cget("text") == "Ocultar marcas" and not v.btn_ojo.activo,
          "suelto dice \"Ocultar marcas\"", v.btn_ojo.cget("text"))
    v.toggle_ver_marcas()
    check(v.btn_ojo.cget("text") == "Mostrar marcas" and v.btn_ojo.activo,
          "apretado queda marcado y dice \"Mostrar marcas\"", v.btn_ojo.cget("text"))
    v.toggle_ver_marcas()
    check(v.ver_marcas and v.btn_ojo.cget("text") == "Ocultar marcas", "y vuelve a soltarse")

    print("\n== 8ah. La barra de abajo no dice nada en reposo ==")
    v.set_modo("dibujar")
    trazo(150, 250)
    v.set_modo("seleccionar")
    v.render()
    app.update()
    check(v.pie.cget("text") == "", "sin \"N marca(s)\" ni \"sin guardar\" (lo dice el titulo)",
          repr(v.pie.cget("text")))
    check(app.title().startswith("* "), "el asterisco del titulo avisa que falta guardar",
          app.title())

    print("\n== 8ai. Manijas de la nota: 8, cambian la caja (nunca la letra) ==")
    empezar_limpio()
    v.set_modo("texto")
    v._click(a_evento(20, 300))
    app.update()
    v._editor.insert("1.0", "una nota de prueba")
    v._cerrar_editor(confirmar=True)
    app.update()
    mk = v.marcas[0][0]
    v.set_modo("seleccionar")
    v.seleccion = [0]
    v.render()
    app.update()
    check(sorted(v._manijas(0)) == sorted(["ai", "ad", "bi", "bd", "izq", "der", "arr", "abj"]),
          "una nota elegida tiene 4 esquinas y 4 costados")
    antes_r = v._bbox(mk)
    v._empezar_manija(0, "bd")
    v._redimensionar((antes_r.x0 + 300, antes_r.y0 + 120))
    app.update()
    x0c, y0c, x1c, y1c = v._cajas_notas[0]
    check(abs((x1c - x0c) - 300 * v.zoom) < 2 and abs((y1c - y0c) - 120 * v.zoom) < 2,
          "mientras se arrastra, la caja mide EXACTO lo pedido aunque el texto no la llene",
          "%.0fx%.0f px" % (x1c - x0c, y1c - y0c))
    v._soltar_seleccionar(None)
    mk = v.marcas[0][0]
    check(not mk.get("cuerpo"), "la esquina no cambia la letra")
    check(abs(v._bbox(mk).height - antes_r.height) < 0.5,
          "al soltar, la caja se ajusta al texto (fit to size)")
    check(abs(mk.get("ancho", 0) - 300) < 0.6, "y el ancho elegido queda como ancho de la nota")
    v.deshacer()
    # Con eventos de mouse de verdad sobre la ventana: prueba que la manija se
    # encuentra donde se dibuja y que los bind() la atienden.
    mk = v.marcas[0][0]
    v.seleccion = [0]
    v.render()
    app.update()
    mx, my = v._manijas(0)["bd"]
    ex_, ey_ = int(mx - c.canvasx(0)), int(my - c.canvasy(0))
    c.event_generate("<Motion>", x=ex_, y=ey_)
    check_windows(str(c.cget("cursor")) == "size_nw_se",
          "sobre la esquina, el cursor es la flecha diagonal de estirar", str(c.cget("cursor")))
    c.event_generate("<ButtonPress-1>", x=ex_, y=ey_)
    for k in range(1, 9):
        c.event_generate("<B1-Motion>", x=ex_ + 12 * k, y=ey_ + 3 * k)
    c.event_generate("<ButtonRelease-1>", x=ex_ + 96, y=ey_ + 24)
    app.update()
    mk = v.marcas[0][0]
    check(bool(mk.get("ancho")) and not mk.get("cuerpo"),
          "arrastrar la esquina con el mouse cambia el tamano de la caja")
    v.deshacer()
    mk = v.marcas[0][0]
    mk["x"] = 300.0
    v.seleccion = [0]
    v.render()
    derecha = v._bbox(mk).x1
    v._empezar_manija(0, "izq")
    v._redimensionar((v._bbox(mk).x0 - 120, mk["y"]))
    app.update()
    check(abs(v._cajas_notas[0][2] - v._a_canvas(derecha, 0)[0]) < 1.5,
          "tirar del costado izquierdo deja quieto el derecho mientras se arrastra")
    v._soltar_seleccionar(None)
    mk = v.marcas[0][0]
    check(bool(mk.get("ancho")), "y cambia el ancho de la nota")
    v.seleccion = [0]
    v.render()
    app.update()
    v.pnl_letra.set("20")
    v._cambiar_letra()
    mk = v.marcas[0][0]
    check(abs((mk.get("cuerpo") or 0) - 20) < 0.01, "el tamano de letra del panel cambia la nota")
    check(abs(v.cuerpo_nuevas - 20) < 0.01, "y queda como la letra de las notas nuevas")
    v.set_modo("texto")
    v._click(a_evento(60, 600))
    app.update()
    v._editor.insert("1.0", "nueva")
    v._cerrar_editor(confirmar=True)
    check(abs((v.marcas[0][-1].get("cuerpo") or 0) - 20) < 0.01,
          "una nota nueva sale con esa letra")
    v.cuerpo_nuevas = A.CUERPO_NOTA
    check(not v.pnl_datos.winfo_ismapped(), "el panel no muestra el subtexto de la marca")
    check(A.lineas_nota("m" * 80, 120) and
          all(A._ancho_texto(l) <= 120 - 2 * A.PAD_NOTA + 0.01 for l in A.lineas_nota("m" * 80, 120)),
          "una palabra mas larga que la nota se parte por letras (la nota no se ensancha)")
    v.set_modo("dibujar")
    trazo(150, 250)
    v.set_modo("seleccionar")
    v.seleccion = [len(v.marcas[0]) - 1]
    v.render()
    app.update()
    x0c, y0c, _x1c, _y1c = v._caja_en_pantalla(v.marcas[0][-1], len(v.marcas[0]) - 1)
    ex = Evento(int(x0c - 4 - c.canvasx(0)), int(y0c - 4 - c.canvasy(0)))
    check(v._manija_en(ex) is None,
          "un dibujo elegido no tiene manijas (antes tenia cuadraditos que no hacian nada)")

    print("\n== 8aj. Nota con ancho elegido arrastrando ==")
    empezar_limpio()
    v.set_modo("texto")
    v._click(a_evento(60, 400))
    v._arrastre(a_evento(200, 402))
    v._arrastre(a_evento(360, 404))
    v._soltar(a_evento(360, 404))
    app.update()
    v._editor.insert("1.0", "palabra " * 30)
    v._cerrar_editor(confirmar=True)
    app.update()
    mk = v.marcas[0][0]
    esperado = 300.0
    check(abs((mk.get("ancho") or 0) - esperado) < 2,
          "arrastrar con Texto elige el ancho de la nota",
          "ancho=%s esperado=%.0f" % (mk.get("ancho"), esperado))
    check(v._bbox(mk).width <= esperado + 0.5, "y el texto se parte dentro de ese ancho")

    print("\n== 8ak. El borrador borra todo lo que toca al arrastrar ==")
    empezar_limpio()
    v.set_modo("dibujar")
    for x in (100, 200, 300):
        v._click(a_evento(x, 250))
        for y in range(262, 330, 12):
            v._arrastre(a_evento(x, y))
        v._soltar(a_evento(x, 330))
    app.update()
    check(v.cuenta_marcas() == 3, "hay tres trazos verticales")
    v.set_modo("borrar")
    v._click(a_evento(80, 290))
    for x in range(88, 340, 8):
        v._arrastre(a_evento(x, 290))
    v._soltar(a_evento(340, 290))
    app.update()
    check(v.cuenta_marcas() == 0, "una pasada del borrador los borro a los tres",
          "quedan %d" % v.cuenta_marcas())
    v.deshacer()
    check(v.cuenta_marcas() == 3, "y un solo Ctrl+Z los devuelve a los tres")

    print("\n== 8al. Copiar, cortar y pegar marcas ==")
    empezar_limpio()
    v.set_modo("texto")
    v._click(a_evento(100, 400))
    app.update()
    v._editor.insert("1.0", "nota para copiar")
    v._cerrar_editor(confirmar=True)
    v.set_modo("seleccionar")
    v.seleccion = [0]
    v.copiar()
    v.pegar()
    app.update()
    check(v.cuenta_marcas() == 2, "Ctrl+C y Ctrl+V duplican la nota")
    if v.cuenta_marcas() == 2:
        a_, b_ = v.marcas[0]
        check(abs(b_["x"] - a_["x"] - 12) < 0.01 and abs(b_["y"] - a_["y"] - 12) < 0.01,
              "la copia cae corrida un poco, no escondida encima")
        check(v.seleccion == [1], "y queda elegida la copia")
    v.ir_pagina(1)
    v.pegar()
    app.update()
    check(len(v.marcas.get(1, [])) == 1 and abs(v.marcas[1][0]["x"] - v.marcas[0][0]["x"]) < 0.01,
          "en otra pagina se pega en el mismo lugar")
    v.ir_pagina(0)
    v.seleccion = [1]
    v.cortar()
    check(v.cuenta_marcas() == 2, "Ctrl+X saca la marca de la hoja",
          "hay %d en total" % v.cuenta_marcas())
    v.seleccion = [0]
    app._tecla(Tecla("Return"))
    check(v._editor is not None, "Enter con una nota elegida la abre para editarla")
    v._cerrar_editor(confirmar=False)

    print("\n== 8am0. Escribir hasta el borde derecho no hace parpadear el texto ==")
    # Bug reportado: al llegar al borde derecho con lo que se escribe, cada letra
    # de mas hacia saltar el texto. Tk mete la letra al apretar la tecla; si el
    # cuadro se acomodaba recien al soltarla, un instante el texto quedaba
    # partido en un renglon que no entraba en el alto viejo y se corria fuera de
    # la vista. Ahora el cuadro se acomoda apenas cambia el texto (<<Modified>>).
    empezar_limpio()
    v.set_modo("texto")
    v._click(a_evento(40, 300))
    app.update()
    ed_ = v._editor
    frase_larga = ("Esto es una nota que llega hasta el borde derecho del cuadro de texto "
                   "y sigue escribiendo mucho mas texto " + "m" * 45)
    corridos, altos_mal = [], []
    for k_, ch_ in enumerate(frase_larga, 1):
        ed_.insert("end", ch_)      # = apretar la tecla; sin _crecer_editor a mano
        app.update()                # y dibujar: lo que veria la persona
        yv_ = ed_.yview()
        if yv_[0] > 0.0001 or yv_[1] < 0.9999:
            corridos.append(k_)
        esperado_ = v._renglones_tk(ed_.get("1.0", "end-1c"),
                                    int(float(c.itemcget(v._editor_win, "width"))))
        if int(ed_.cget("height")) != esperado_:
            altos_mal.append(k_)
    check(not corridos, "ninguna letra deja el texto corrido fuera de la vista",
          "letras con salto: %s" % corridos[:8])
    check(not altos_mal, "y el alto del cuadro siempre coincide con los renglones reales",
          "letras con alto mal: %s" % altos_mal[:8])
    check(v._medidor is not None, "el cuadro auxiliar de medida existe mientras se escribe")
    v._cerrar_editor(confirmar=False)
    check(v._medidor is None, "y se va al cerrar el cuadro")

    print("\n== 8am. Carpeta recordada ==")
    archivo_real = lector._archivo_carpeta
    lector._archivo_carpeta = lambda: os.path.join(tmp, "carpeta.txt")
    otra = os.path.join(tmp, "otra carpeta")
    os.makedirs(otra, exist_ok=True)
    try:
        lector.RECORDAR_CARPETA = True
        app.biblioteca.cambiar_carpeta(otra)
        check(lector.carpeta_recordada() == os.path.normpath(otra),
              "la carpeta elegida queda recordada para la proxima vez")
        with open(os.path.join(tmp, "carpeta.txt"), "w", encoding="utf-8") as f:
            f.write(os.path.join(tmp, "no existe"))
        check(lector.carpeta_recordada() is None,
              "si esa carpeta ya no existe, vuelve a Descargas sin avisar nada")
    finally:
        lector.RECORDAR_CARPETA = False
        lector._archivo_carpeta = archivo_real

    print("\n== 8an. Cursor de mano y ayuda nueva ==")
    check(lector.CURSOR_MANO != "fleur", "el programa trae su cursor de mano (mano.cur)")
    v._pan_inicio(Evento(400, 400))
    check_windows(str(v.canvas.cget("cursor")) == lector.CURSOR_MANO,
          "apretar la ruedita muestra la mano", str(v.canvas.cget("cursor")))
    v._pan_fin(Evento(400, 400))
    import ayuda
    ventana = ayuda.Ventana(app)
    app.update()
    check(len(ventana.pestanas.tabs()) == 2, "la ayuda tiene dos pestanas: pasos y atajos")
    ventana.pestanas.select(1)
    esperar(app, 0.3)
    pendientes, cortados = [ventana], []
    while pendientes:
        w = pendientes.pop()
        pendientes += w.winfo_children()
        if w.winfo_class() == "Label" and w.winfo_ismapped() \
                and w.winfo_width() < w.winfo_reqwidth():
            cortados.append(w.cget("text")[:40])
    check(not cortados, "ningun texto de la ayuda se corta, con cualquier escala de Windows",
          " | ".join(cortados))
    # En una notebook al 150% los pasos no entran: hay que poder bajar.
    ventana.pestanas.select(0)
    ventana.geometry("%dx%d" % ventana.minsize())
    esperar(app, 0.4)
    lienzo = ventana.nametowidget(ventana.pestanas.select()).lienzo
    ultimo = lienzo.winfo_children()[0].winfo_children()[-1]
    check(lienzo.yview()[1] < 1.0, "con la ventana chica los pasos no entran enteros", str(lienzo.yview()))
    for _ in range(40):
        ventana.event_generate("<MouseWheel>", delta=-120)
    app.update()
    abajo = ultimo.winfo_rooty() + ultimo.winfo_height()
    check(lienzo.yview()[1] == 1.0 and abajo <= lienzo.winfo_rooty() + lienzo.winfo_height() + 1,
          "y la rueda llega hasta el ultimo", str(lienzo.yview()))
    ventana.destroy()
    texto_ayuda = ayuda.como_texto("es")
    check("escritorio" not in texto_ayuda.lower() and "descargas" not in texto_ayuda.lower(),
          "la ayuda no supone donde esta el icono ni en que carpeta estan los PDFs")
    check(len(ayuda.PASOS["es"]) == 5 and len(ayuda.PASOS["en"]) == 5,
          "cinco pasos, en los dos idiomas")

    # Reponer lo que esperan los pasos siguientes.
    empezar_limpio()
    v.set_modo("dibujar")
    trazo(150, 250)
    v.ir_pagina(2)
    app.update()
    trazo(150, 320)
    v.set_modo("texto")
    v._click(Evento(320, 380))
    app.update()
    v._editor.insert("1.0", "Aca falta el diagrama.")
    v._cerrar_editor(confirmar=True)
    v.ir_pagina(0)
    v.set_modo("dibujar")
    app.update()

    print("\n== 9. Borrar una marca con el borrador ==")
    v.ir_pagina(0)
    app.update()
    v.set_modo("borrar")
    marca = v.marcas[0][0]
    r = v._bbox(marca)
    cx, cy = v._a_canvas((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2)
    v._click(Evento(int(cx), int(cy - v.canvas.canvasy(0))))
    app.update()
    check(len(v.marcas.get(0, [])) == 0, "el borrador saco la marca de abajo del cursor",
          "quedan %d" % len(v.marcas.get(0, [])))
    v.deshacer()
    app.update()
    check(len(v.marcas.get(0, [])) == 1, "y Ctrl+Z la devuelve")

    print("\n== 10. Guardar ==")
    destino = os.path.join(tmp, "manual-devolucion.pdf")
    lector.filedialog.asksaveasfilename = lambda **kw: destino
    lector.DialogoGuardado = lambda app_, ruta: None      # no abrir ventanas en el test
    v.set_modo("dibujar")
    esperadas = {p: len(l) for p, l in v.marcas.items() if l}
    # Este visor ya guardo una copia en el paso 8n: Ctrl+S iria a esa. Para
    # elegir otro nombre esta "Guardar como...".
    v.guardar(como=True)
    app.update()
    check(os.path.exists(destino), "el archivo se escribio")
    check(not v.sucio, "el programa deja de marcar 'sin guardar'")
    app.clipboard_clear()
    app.clipboard_append("otra cosa")
    v.guardar()
    app.update()
    check(app.clipboard_get() == "otra cosa", "guardar ya no pisa el portapapeles solo")
    check_windows(lector.copiar_archivo(destino),
          "\"Copiar archivo\" deja el PDF en el portapapeles (para Ctrl+V en el chat)")
    lector.idiomas.set_idioma("en", persistir=False)
    check(lector.ruta_libre(tmp, "doc").endswith("doc-feedback.pdf"),
          "en ingles la copia termina en -feedback")
    lector.idiomas.set_idioma("es", persistir=False)
    preguntas = []
    lector.filedialog.asksaveasfilename = lambda **kw: (preguntas.append(kw), destino)[1]
    v.guardar()
    app.update()
    check(not preguntas, "la segunda vez Ctrl+S guarda encima sin preguntar el nombre")
    check(v.ruta_guardado == destino, "y sobre la misma copia de la primera vez")
    check(os.path.basename(destino) in v.pie.cget("text"),
          "avisando abajo donde guardo", v.pie.cget("text"))

    print("\n== 11. Lo guardado es lo que se marco ==")
    d = pymupdf.open(destino)
    recargadas = A.cargar(d)
    reales = {p: len(l) for p, l in recargadas.items() if l}
    check(reales == esperadas, "todas las marcas sobrevivieron al guardado",
          "esperado %s, hay %s" % (esperadas, reales))
    textos_orig = sorted(m["texto"] for l in v.marcas.values() for m in l if m["tipo"] == "texto")
    textos_disco = sorted(m["texto"] for l in recargadas.values() for m in l if m["tipo"] == "texto")
    check(textos_orig == textos_disco, "las notas se leen igual que como se escribieron")
    limpio = A.doc_sin_marcas(destino)
    t = limpio[0].get_text()
    check("PAGINA 1 DEL MANUAL" in t, "el texto del documento sigue intacto (canal 1)")
    check("Esto no va" not in t, "el canal 1 no viene contaminado con las notas")
    limpio.close()
    d.close()

    print("\n== 11b. El color de las notas sobrevive al reabrir ==")
    # El color de la letra vive en /DA, no en los colores del recuadro. Si se
    # leyera del recuadro, la nota volveria en amarillo sobre fondo amarillo:
    # invisible.
    col = os.path.join(tmp, "color.pdf")
    d = pymupdf.open()
    d.new_page().insert_text((72, 100), "hola")
    d.save(col)
    d.close()
    col_dev = os.path.join(tmp, "color-devolucion.pdf")
    A.guardar(col, col_dev,
              {0: [{"tipo": "texto", "x": 100, "y": 200, "texto": "nota roja",
                    "color": (0.88, 0.19, 0.19)}]})
    d = pymupdf.open(col_dev)
    c = A.cargar(d)[0][0]["color"]
    d.close()
    check(abs(c[0] - 0.88) < 0.02 and abs(c[1] - 0.19) < 0.02,
          "la nota vuelve con el color con el que se escribio",
          "volvio %s" % ([round(x, 2) for x in c],))
    check(not (c[0] > 0.9 and c[1] > 0.9),
          "y no con el color del fondo, que la dejaria invisible")

    print("\n== 11d. Guardar: dibujos atados, nombres sin repetir, ancho elegido ==")
    base_g = os.path.join(tmp, "g.pdf")
    d = pymupdf.open()
    for i in range(2):
        d.new_page().insert_text((72, 100), "frase de prueba numero %d" % i, fontsize=12)
    d.save(base_g)
    d.close()
    anc = {"rects": [(72, 88, 200, 104)], "cita": "frase de prueba"}
    marcas_g = {0: [
        {"tipo": "lapiz", "trazos": [[(80, 200), (300, 200)]], "color": (1, 0, 0),
         "grosor": 2, "ancla": anc},
        {"tipo": "texto", "x": 100, "y": 300, "texto": "uno", "color": (0, 0, 0),
         "nombre": "revisar", "ancla": anc},
        {"tipo": "texto", "x": 100, "y": 400, "texto": "dos", "color": (0, 0, 0),
         "nombre": "revisar"},
        {"tipo": "texto", "x": 100, "y": 500, "texto": "palabra " * 30, "color": (0, 0, 0),
         "ancho": 480},
        {"tipo": "texto", "x": 100, "y": 650, "texto": "letra grande", "color": (0, 0, 0),
         "cuerpo": 17.5},
    ]}
    g_dev = os.path.join(tmp, "g-dev.pdf")
    A.guardar(base_g, g_dev, marcas_g)
    d = pymupdf.open(g_dev)
    m = A.cargar(d)[0]
    d.close()
    check(bool(m[0].get("ancla")), "un dibujo atado a una frase vuelve atado al reabrir")
    check(m[1]["nombre"] != m[2]["nombre"], "dos marcas con el mismo nombre quedan distintas",
          "%s / %s" % (m[1]["nombre"], m[2]["nombre"]))
    check(bool(m[1].get("ancla")) and not m[2].get("ancla"),
          "y la frase queda en la que era, no se cruza")
    check(abs(m[3].get("ancho", 0) - 480) < 0.1, "el ancho elegido de una nota se guarda")
    check(abs((m[4].get("cuerpo") or 0) - 17.5) < 0.05,
          "el tamano de letra de una nota se guarda (en el lugar estandar del PDF)")
    check(not m[1].get("cuerpo"), "y una nota comun vuelve sin tamano de mas")
    A.guardar(g_dev, os.path.join(tmp, "g-dev2.pdf"),
              {1: [{"tipo": "texto", "x": 90, "y": 150, "texto": "x", "color": (0, 0, 0)}]})
    d = pymupdf.open(os.path.join(tmp, "g-dev2.pdf"))
    G.quitar_hojas(d)       # la hoja-guia va primero: se mira el documento
    check(len(list(d[0].annots())) == 0,
          "una pagina que quedo sin marcas no arrastra anotaciones viejas")
    d.close()
    deriva = g_dev
    for k in range(4):
        d = pymupdf.open(deriva)
        mm = A.cargar(d)
        d.close()
        nuevo = os.path.join(tmp, "deriva-%d.pdf" % k)
        A.guardar(deriva, nuevo, mm)
        deriva = nuevo
    d = pymupdf.open(deriva)
    x_final = A.cargar(d)[0][1]["x"]
    d.close()
    check(abs(x_final - 100) < 0.05, "guardar y reabrir varias veces no corre las notas",
          "x=%.3f" % x_final)
    check_windows(A.misma_ruta(g_dev, g_dev.upper()),
          "reconoce el mismo archivo aunque cambien las mayusculas")

    print("\n== 11e. La devolucion se explica sola (hoja-guia) ==")
    # El caso de la prueba con Gemini (sept-2026): una palabra tachada y una
    # nota atada a otra palabra. La IA veia el PDF pero no sabia a que se
    # referia cada marca. La hoja-guia tiene que decirlo en texto.
    gz = os.path.join(tmp, "gemini.pdf")
    d = pymupdf.open()
    pg = d.new_page(width=595, height=842)
    pg.insert_text((72, 150), "Esparrago     Filmina     Casa     Acuarela", fontsize=12)
    pg.insert_text((72, 300), "Negro", fontsize=12)
    d.save(gz)
    d.close()
    casa = [w for w in pymupdf.open(gz)[0].get_text("words") if w[4] == "Casa"][0]
    negro = [w for w in pymupdf.open(gz)[0].get_text("words") if w[4] == "Negro"][0]
    y_medio = (casa[1] + casa[3]) / 2
    gz_dev = os.path.join(tmp, "gemini-devolucion.pdf")
    A.guardar(gz, gz_dev, {0: [
        {"tipo": "lapiz", "trazos": [[(casa[0] - 4, y_medio), (casa[2] + 4, y_medio + 1)]],
         "color": (0.88, 0.19, 0.19), "grosor": 2},
        {"tipo": "texto", "x": 72, "y": 420, "texto": "Este color no me gusta",
         "color": (0.88, 0.19, 0.19),
         "ancla": {"rects": [tuple(negro[:4])], "cita": "Negro"}},
    ]})
    d = pymupdf.open(gz_dev)
    check(d.page_count == 2, "la devolucion trae una hoja-guia al principio",
          "hay %d hojas" % d.page_count)
    t_guia = d[0].get_text()
    check("Guía de lectura" in t_guia, "la hoja-guia es texto real (una IA la puede leer)")
    check('"Casa"' in t_guia and "tachado" in t_guia,
          "dice que palabra esta tachada", t_guia[:300])
    check('"Negro"' in t_guia and "Este color no me gusta" in t_guia and "atada" in t_guia,
          "dice a que palabra esta atada la nota")
    nms = [((an.info or {}).get("id") or "") for an in d[1].annots()]
    check(sum(1 for n in nms if n.startswith(G.PREFIJO + "num-")) == 2,
          "cada marca lleva su numero en la hoja", str(nms))
    check(any(n.startswith(G.PREFIJO + "lazo-") for n in nms),
          "la nota atada tiene la linea hasta su palabra")
    mm = A.cargar(d)
    d.close()
    check(sum(len(v) for v in mm.values()) == 2 and list(mm.keys()) == [0],
          "al reabrir, los numeros no aparecen como notas y las paginas no se corren",
          str({k: len(v) for k, v in mm.items()}))
    A.guardar(gz_dev, gz_dev, mm)
    d = pymupdf.open(gz_dev)
    check(d.page_count == 2, "guardar encima no suma otra hoja-guia", "hay %d" % d.page_count)
    d.close()
    A.guardar(gz, os.path.join(tmp, "gemini-vacio.pdf"), {})
    d = pymupdf.open(os.path.join(tmp, "gemini-vacio.pdf"))
    check(d.page_count == 1, "sin marcas no hay hoja-guia")
    d.close()

    print("\n== 11c. Salir con una nota a medio escribir avisa ==")
    v_tmp = app.visor
    v_tmp.set_modo("texto")
    v_tmp._click(Evento(300, 300))
    app.update()
    v_tmp._editor.insert("1.0", "nota que todavia no confirme")
    antes_dialogos = len(dialogos)
    # "Cancelar" en el cartel: ya hay una copia guardada, asi que "Si" la
    # guardaria encima sin preguntar (y cambiaria lo que miden los pasos 12-14).
    lector.messagebox.askyesnocancel = _falso("askyesnocancel", None)
    app._confirmar_descartar()
    lector.messagebox.askyesnocancel = _falso("askyesnocancel", True)
    check(len(dialogos) > antes_dialogos,
          "pregunta antes de tirar una nota a medio escribir")
    v_tmp.deshacer()
    app.update()

    print("\n== 12. Reabrir lo guardado para seguir marcando ==")
    app.abrir_pdf(destino)
    app.update()
    v2 = app.visor
    check(sum(len(l) for l in v2.marcas.values()) == sum(esperadas.values()),
          "al reabrir, las marcas de antes estan y se pueden seguir editando")
    pix = v2.doc[0].get_pixmap(matrix=pymupdf.Matrix(0.4, 0.4), annots=True)
    # El doc del visor no debe traer las marcas dibujadas: las pinta el visor.
    check(len(list(v2.doc[0].annots())) == 0,
          "la pagina se dibuja sin las marcas propias (si no, se verian dobles)")

    print("\n== 13. Guardar dos veces no acumula capas ==")
    check(v2.ruta_guardado == destino,
          "una devolucion reabierta se guarda encima de si misma (Ctrl+S)")
    destino2 = os.path.join(tmp, "otra.pdf")
    lector.filedialog.asksaveasfilename = lambda **kw: destino2
    v2.guardar(como=True)          # "Guardar como..." pregunta siempre
    app.update()
    check(v2.ruta_guardado == destino2, "\"Guardar como...\" pasa a guardar en el nombre nuevo")
    d2 = pymupdf.open(destino2)
    # Los numeros y lineas de la guia no son marcas: se cuentan aparte.
    n2 = sum(1 for i in range(d2.page_count) for an in d2[i].annots()
             if not ((an.info or {}).get("id") or "").startswith(G.PREFIJO))
    d2.close()
    check(n2 == sum(esperadas.values()), "no se duplicaron anotaciones", "hay %d" % n2)
    check(abs(os.path.getsize(destino2) - os.path.getsize(destino)) < 20000,
          "el archivo no crece de guardado en guardado",
          "%d vs %d bytes" % (os.path.getsize(destino), os.path.getsize(destino2)))

    print("\n== 14. Guardar encima del mismo archivo que se esta mirando ==")
    preguntas = []
    lector.filedialog.asksaveasfilename = lambda **kw: (preguntas.append(kw), destino2)[1]
    app.abrir_pdf(destino2)
    app.update()
    v3 = app.visor
    antes_dialogos = len(dialogos)
    marcas_antes = v3.cuenta_marcas()
    v3.guardar()
    app.update()
    check(not preguntas, "Ctrl+S sobre una devolucion abierta no pregunta el nombre")
    check(len(dialogos) == antes_dialogos, "guardar encima no tira ningun error",
          "; ".join(dialogos[antes_dialogos:])[:200])
    check(os.path.exists(destino2) and os.path.getsize(destino2) > 1000,
          "sobrescribir el propio archivo no lo rompe")
    check(not os.path.exists(destino2 + ".tmp-lector"), "no queda basura temporal al lado")
    check(v3.doc is not None and v3.doc.page_count > 0,
          "el visor sigue mostrando el PDF despues de sobrescribirlo")
    d3 = pymupdf.open(destino2)
    check(sum(len(l) for l in A.cargar(d3).values()) == marcas_antes,
          "las marcas siguen todas ahi despues de sobrescribir")
    d3.close()
    v3.set_modo("dibujar")
    v3._click(Evento(140, 260))
    for x in range(150, 260, 12):
        v3._arrastre(Evento(x, 260))
    v3._soltar(Evento(260, 260))
    check(v3.cuenta_marcas() == marcas_antes + 1,
          "y se puede seguir marcando sin reabrir nada")

    print("\n== 14b. Un PDF roto no rompe el programa ==")
    roto = os.path.join(tmp, "roto.pdf")
    with open(roto, "wb") as f:
        f.write(b"%PDF-1.4 esto no es un pdf de verdad")
    antes_dialogos = len(dialogos)
    app.abrir_pdf(roto)
    app.update()
    check(len(dialogos) > antes_dialogos, "avisa que no pudo abrirlo, en vez de cerrarse")
    check(app.visor is not None, "sigue en pie con el PDF anterior")

    print("\n== 15. El extractor entiende la devolucion ==")
    r = subprocess.run([sys.executable, os.path.join(AQUI, "leer_devolucion.py"), destino,
                        "--png-dir", os.path.join(tmp, "png")],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    salida = (r.stdout or "") + (r.stderr or "")
    check(r.returncode == 0, "el extractor corre sin errores", (r.stderr or "")[:200])
    check("CANAL 1" in salida and "CANAL 2" in salida, "devuelve los dos canales separados")
    # "Esto no va" se deshizo en el paso 7; la nota viva es la de la pagina 3.
    check("Aca falta el diagrama" in salida, "incluye lo que se escribio")
    check("PAGINA 1 DEL MANUAL" in salida, "incluye el texto original del manual")
    check("Parrafo tres punto dos" in salida,
          "ancla cada marca al texto del documento que tiene debajo")
    check(os.path.exists(os.path.join(tmp, "png")) and
          len(os.listdir(os.path.join(tmp, "png"))) >= 2,
          "deja las imagenes de las paginas marcadas")

    print("\n== 15a. Una nota en un hueco no se le atribuye a la seccion de abajo ==")
    # Caso tipico: se escribe en el blanco que queda debajo de un parrafo. Si
    # el informe dijera solo "a la altura de..." podria nombrar el titulo de la
    # seccion siguiente, y el agente terminaria corrigiendo la parte equivocada
    # del manual. Por eso se muestran los tres vecinos.
    hueco = os.path.join(tmp, "hueco.pdf")
    d = pymupdf.open()
    pg = d.new_page(width=595, height=842)
    pg.insert_text((72, 120), "1.1 Marco general", fontsize=14)
    pg.insert_text((72, 150), "El fondo se desplaza con dos capas que se alternan.", fontsize=10)
    pg.insert_text((72, 330), "1.2 Control", fontsize=14)
    pg.insert_text((72, 360), "El mando es una zona rectangular abajo.", fontsize=10)
    d.save(hueco)
    d.close()
    hueco_dev = os.path.join(tmp, "hueco-devolucion.pdf")
    A.guardar(hueco, hueco_dev,
              {0: [{"tipo": "texto", "x": 80, "y": 200,
                    "texto": "Lo de las dos capas no me cierra", "color": (0, 0, 0)}]})
    r = subprocess.run([sys.executable, os.path.join(AQUI, "leer_devolucion.py"),
                        hueco_dev, "--solo-marcas", "--png-dir", os.path.join(tmp, "png2")],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    s = r.stdout or ""
    check("justo encima" in s and "dos capas que se alternan" in s,
          "el informe nombra el parrafo que la nota tiene arriba")
    check("hueco en blanco" in s,
          "y dice que la nota cayo en un blanco, en vez de inventar a que se refiere")

    print("\n== 15b. Casos raros que igual pueden aparecer ==")
    # Un PDF bajado de cualquier lado puede traer marcas de Edge o Acrobat, tener
    # el nombre con enes y acentos, o venir con contrasena.
    ajeno = os.path.join(tmp, "conajenas.pdf")
    d = pymupdf.open()
    pg = d.new_page()
    pg.insert_text((72, 100), "texto del documento")
    a = pg.add_highlight_annot(pymupdf.Rect(70, 88, 200, 104))
    a.set_info(title="Edge")
    a.update()
    d.save(ajeno)
    d.close()
    salida_ajeno = os.path.join(tmp, "conajenas-dev.pdf")
    A.guardar(ajeno, salida_ajeno,
              {0: [{"tipo": "lapiz", "trazos": [[(80, 300), (400, 300)]],
                    "color": (0.88, 0.19, 0.19), "grosor": 2}]})
    d = pymupdf.open(salida_ajeno)
    G.quitar_hojas(d)
    autores = sorted((an.info or {}).get("title", "") for an in d[0].annots())
    check("Edge" in autores, "no pisa las marcas hechas con otro programa", str(autores))
    check(sum(len(v) for v in A.cargar(d).values()) == 1,
          "y al reabrir solo toma las propias, no las ajenas")
    d.close()

    raro = os.path.join(tmp, u"Reseña ñandú v2.pdf")
    d = pymupdf.open()
    d.new_page().insert_text((72, 100), "hola")
    d.save(raro)
    d.close()
    destino_raro = os.path.join(tmp, u"Reseña ñandú v2-devolucion.pdf")
    A.guardar(raro, destino_raro,
              {0: [{"tipo": "texto", "x": 100, "y": 200,
                    "texto": u"acá está la ñ", "color": (0, 0, 0)}]})
    d = pymupdf.open(destino_raro)
    check(A.cargar(d)[0][0]["texto"] == u"acá está la ñ",
          "nombres y notas con enes y acentos se guardan y se leen igual")
    d.close()

    protegido = os.path.join(tmp, "protegido.pdf")
    d = pymupdf.open()
    d.new_page().insert_text((72, 100), "secreto")
    d.save(protegido, encryption=pymupdf.PDF_ENCRYPT_AES_256,
           user_pw="clave123", owner_pw="clave123")
    d.close()
    try:
        A.abrir_para_editar(protegido)
        check(False, "avisa en castellano que el PDF tiene contrasena", "no aviso nada")
    except Exception as e:
        check("contraseña" in str(e), "avisa en castellano que el PDF tiene contrasena",
              str(e)[:80])

    print("\n== 17. Hojas giradas: todo cae donde se ve ==")
    import io
    import shutil
    from PIL import Image, ImageChops, ImageDraw, ImageFont
    import ocr
    import estilo
    import memoria

    def tinta_de(pagina):
        """Recuadro de lo que hay dibujado de verdad en la hoja."""
        pix = pagina.get_pixmap(alpha=False)
        im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples).convert("L")
        return pymupdf.Rect(im.point(lambda x: 255 if x < 200 else 0).getbbox())

    derecho = None
    for giro in (0, 90, 180, 270):
        ruta_g = os.path.join(tmp, "giro%d.pdf" % giro)
        d = pymupdf.open()
        pg = d.new_page(width=700, height=700)
        pg.insert_text((72, 100), "Palabra", fontsize=20)
        pg.set_rotation(giro)
        d.save(ruta_g)
        w = ocr.palabras(d[0])[0]
        # 2 pt de margen: el borde suavizado de la letra se pasa un pixel.
        check((pymupdf.Rect(w[:4]) + (-2, -2, 2, 2)).contains(tinta_de(d[0])),
              "hoja girada %d: el texto se encuentra donde se ve" % giro,
              "%s / tinta %s" % ([round(x) for x in w[:4]], [round(x) for x in tinta_de(d[0])]))
        d.close()
        dev = os.path.join(tmp, "giro%d-devolucion.pdf" % giro)
        # Las marcas van lejos del texto, para comparar solo como quedan ellas.
        frase_g = [(300.0, 300.0, 420.0, 316.0)]
        A.guardar(ruta_g, dev, {0: [
            {"tipo": "texto", "x": 300.0, "y": 380.0, "texto": "Nota que se lee derecha",
             "color": (0.1, 0.44, 0.76), "ancla": {"rects": frase_g, "cita": "x"}},
            {"tipo": "resaltado", "rects": [(300.0, 440.0, 420.0, 456.0)], "cita": "x",
             "color": A.COLOR_RESALTADOR}]})
        d = pymupdf.open(dev)
        G.quitar_hojas(d)
        pix = d[0].get_pixmap(alpha=False, clip=pymupdf.Rect(270, 290, 560, 470))
        d.close()
        im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        if derecho is None:
            derecho = im
        else:
            dif = ImageChops.difference(im, derecho).convert("L").point(
                lambda x: 255 if x > 90 else 0).histogram()[255]
            check(dif < 60, "hoja girada %d: nota, resaltado y numero salen derechos" % giro,
                  "%d pixeles distintos" % dif)

    print("\n== 18. Hojas escaneadas (OCR) ==")
    try:
        letra_foto = ImageFont.load_default(size=40)
    except Exception:
        letra_foto = None

    def escaneo(doc, texto, pie=None, giro=0):
        im = Image.new("L", (1240, 1754), 255)
        ImageDraw.Draw(im).text((150, 300), texto, fill=0, font=letra_foto)
        im = im.rotate(giro, expand=True)
        b = io.BytesIO()
        im.save(b, "PNG")
        p = doc.new_page(width=im.width * 0.48, height=im.height * 0.48)
        p.insert_image(p.rect, stream=b.getvalue())
        if pie:
            p.insert_text((200, 820), pie, fontsize=8)
        p.set_rotation(giro)

    foto = os.path.join(tmp, "fotos.pdf")
    d = pymupdf.open()
    escaneo(d, "Perro amarillo corre rapido")
    escaneo(d, "Gato celeste duerme mucho", pie="Escaneado con Aplicacion hoja 2")
    escaneo(d, "Caballo verde salta alto", giro=270)
    d.new_page().insert_text((72, 100), "Texto comun con la palabra pagina y tambien página")
    d.save(foto)
    d.close()
    d = pymupdf.open(foto)
    check(ocr.pendiente(d[0]) and not ocr.pendiente(d[3]),
          "sabe cuales hojas hay que leer de la foto y cuales no")
    leido = [" ".join(w[4] for w in ocr.palabras(d[k])) for k in range(3)]
    check("amarillo" in leido[0], "lee el texto de una foto", leido[0])
    check("celeste" in leido[1],
          "tambien si el escaner le agrego un pie de texto (antes no la leia)", leido[1])
    check("verde" in leido[2], "y si la foto viene girada", leido[2])
    check(not ocr.pendiente(d[0]), "y no la vuelve a leer")
    d.close()
    check(ocr._ilegible([(0, 0, 1, 1, "\ue001\ue002\ue003\ufffd" * 5)])
          and not ocr._ilegible([(0, 0, 1, 1, "acentos áéíóú ñandú — normales")]),
          "distingue letras ilegibles de texto en castellano")
    pal = [(0, 0, 1, 1, w) for w in "La PÁGINA siguiente habla de la página anterior".split()]
    check(ocr.buscar(pal, "pagina") == [(1, 1), (6, 6)],
          "buscar no distingue mayusculas ni tildes", str(ocr.buscar(pal, "pagina")))
    check(ocr.buscar(pal, "página siguiente") == [(1, 2)], "y encuentra frases de varias palabras")

    pal = [(0, 0, 1, 1, w, 0, r, 0) for r, w in enumerate(("La docu-", "mento queda"))]
    pal = [w[:4] + (p,) + w[5:] for w in pal for p in w[4].split()]
    check(ocr.buscar(pal, "documento") == [(1, 2)] and ocr.buscar(pal, "la docu") == [(0, 1)],
          "y palabras cortadas con guion entre dos renglones", str(ocr.buscar(pal, "documento")))

    app.abrir_pdf(foto)
    esperar(app, 0.15)
    v = app.visor
    v._al_mover_mouse(Evento(300, 300))
    esperar(app, 0.3)
    check(0 not in v._palabras and 0 in v._sin_leer, "pasar el mouse por una foto no la lee (antes congelaba la ventana)")
    v.abrir_busqueda()
    v.entrada_buscar.insert(0, "verde salta")
    v.buscar(1)
    check("eyendo" in v.lbl_buscar.cget("text"), "Buscar avisa que esta leyendo las fotos",
          v.lbl_buscar.cget("text"))
    fin = time.monotonic() + 40
    while v._busqueda["faltan"] and time.monotonic() < fin:
        app.update()
    app.update()
    check(v.pno == 2 and "verde" in v._texto_sel, "y encuentra texto adentro de una foto",
          "pagina %d, %r" % (v.pno + 1, v._texto_sel))
    check(v.lbl_buscar.cget("text") == "1 de 1", "con la cuenta bien", v.lbl_buscar.cget("text"))
    # Ponerse a dibujar mientras busca: no tiene que cambiar de hoja a mitad del trazo.
    v.ir_pagina(0)
    v._busqueda.update(aciertos=[], i=-1, faltan=[2], esperando=1)
    v.set_modo("dibujar")
    v._click(Evento(400, 300))
    v._arrastre(Evento(440, 330))
    v._leer_escaneo("verde salta")
    v._arrastre(Evento(480, 360))
    v._soltar(Evento(480, 360))
    check(v.pno == 0 and len(v.marcas.get(0, [])) == 1 and not v.marcas.get(2),
          "si uno se pone a dibujar mientras busca, el trazo queda en su hoja")
    check(v.lbl_buscar.cget("text") == "0 de 1", "y lo encontrado se cuenta igual",
          v.lbl_buscar.cget("text"))
    v.set_modo("seleccionar")
    v.cerrar_busqueda()

    print("\n== 19. Mis marcas ==")
    v._limpiar_seleccion()
    v.marcas.clear()
    v.marcas[0] = [{"tipo": "texto", "x": 90.0, "y": 300.0, "texto": "primera", "color": (0, 0, 0)}]
    v.marcas[3] = [{"tipo": "texto", "x": 90.0, "y": 500.0, "texto": "abajo", "color": (0, 0, 0)},
                   {"tipo": "texto", "x": 90.0, "y": 200.0, "texto": "arriba", "color": (0, 0, 0)}]
    v.toggle_lista()
    app.update()
    hojas = v.arbol.get_children()
    check(len(hojas) == 2 and "(3)" in v.lbl_lista.cget("text"), "lista las marcas de todas las hojas")
    check([v.arbol.item(k, "text").strip() for k in v.arbol.get_children(hojas[1])]
          == ["arriba", "abajo"], "en el orden en que se leen")
    x_, y_, w_, h_ = v.arbol.bbox("m3-1")
    v._clic_lista(Evento(x_ + 5, y_ + h_ // 2))
    app.update()
    check(v.pno == 3 and v._marcas_seleccionadas()[0]["texto"] == "arriba",
          "un clic lleva a esa marca y la deja elegida")
    v._borrar_seleccion()
    check("(2)" in v.lbl_lista.cget("text"), "la lista se actualiza sola", v.lbl_lista.cget("text"))
    muchas = [{"tipo": "texto", "x": 50.0, "y": 10.0 + k, "color": (0, 0, 0),
               "texto": "nota %d " % k + "palabra " * 30} for k in range(300)]
    pocas, v.marcas[1] = v.marcas.get(1), muchas
    v._refrescar_lista()        # la primera vez mide cada nota; despues ya lo sabe
    t0 = time.perf_counter()
    v._refrescar_lista()
    seg = time.perf_counter() - t0
    check(seg < 1.0, "con 300 marcas la lista no frena el programa", "%.2f s" % seg)
    v.marcas[1] = pocas or []
    v._refrescar_lista()
    v.toggle_lista()
    check(not v.lista.winfo_manager(), "y se cierra con el mismo boton")

    print("\n== 20. La barra entra en ventanas angostas ==")
    for ancho in (1500, 800):
        app.state("normal")
        app.geometry("%dx700" % ancho)
        esperar(app, 0.2)
        v._acomodar_barra()
        app.update()
        ancho_real = app.winfo_width()
        botones = [w for g in v._grupos + [v._derecha] for w in g.winfo_children()]
        afuera = [w for w in botones if not w.winfo_ismapped()
                  or w.winfo_rootx() + w.winfo_width() > app.winfo_rootx() + ancho_real]
        check(not afuera, "con %d de ancho se ven todos los botones" % ancho_real,
              "%d afuera, reparto %s" % (len(afuera), v._reparto))
    escala_antes = estilo._escala
    estilo._escala = 1.5
    check(estilo.px(lector.ANCHO_PANEL) == 387, "el panel crece con la escala de Windows")
    estilo._escala = escala_antes

    print("\n== 20b. Cambiar de idioma no pierde nada ==")
    v.toggle_lista()
    n = v.cuenta_marcas()
    # Sin app.cambiar_idioma(): ese recuerda la eleccion y pisaria la del usuario.
    lector.idiomas.set_idioma("en", persistir=False)
    app._reconstruir_idioma()
    app.update()
    check(v.btn_modo["borrar"].cget("text") == "Erase" and v.cuenta_marcas() == n
          and bool(v.lista.winfo_manager()) and "My marks" in v.lbl_lista.cget("text"),
          "pasa a ingles con las marcas y la lista abierta")
    lector.idiomas.set_idioma("es", persistir=False)
    app._reconstruir_idioma()
    app.update()
    v.toggle_lista()

    print("\n== 21. Seguir donde se dejo y recuperar marcas sin guardar ==")
    carpeta_real = memoria._carpeta
    memoria._carpeta = lambda: os.path.join(tmp, "datos")
    memoria.ACTIVA = True
    try:
        v.marcas.clear()
        v.firma_guardada = v._firma()
        app.abrir_pdf(origen)
        esperar(app, 0.15)
        app.visor.ir_pagina(2)
        app.volver_biblioteca()
        app.abrir_pdf(origen)
        esperar(app, 0.15)
        v = app.visor
        check(v.pno == 2, "reabre en la pagina donde se dejo", "pagina %d" % (v.pno + 1))
        check("3" in v.pie.cget("text"), "y lo avisa abajo", v.pie.cget("text"))
        v._al_redimensionar()
        check("3" in v.pie.cget("text"), "y el aviso no se borra al acomodarse la ventana",
              v.pie.cget("text"))
        v._agregar({"tipo": "texto", "x": 90.0, "y": 300.0, "texto": "no me pierdas",
                    "color": (0.88, 0.19, 0.19)})
        esperar(app, 1.8)
        guardado = memoria._archivo_borrador(origen)
        check(os.path.exists(guardado), "las marcas sin guardar quedan en un borrador")
        copia = guardado + ".copia"
        shutil.copy(guardado, copia)
        # Salir y decir que no se guarde: el borrador se olvida.
        lector.messagebox.askyesnocancel = _falso("askyesnocancel", False)
        app.volver_biblioteca()
        check(not os.path.exists(guardado), "si se elige no guardar, el borrador se borra")
        # Un corte de luz: el borrador quedo escrito.
        shutil.copy(copia, guardado)
        app.abrir_pdf(origen)
        esperar(app, 0.15)
        v = app.visor
        check([m["texto"] for l in v.marcas.values() for m in l] == ["no me pierdas"] and v.sucio,
              "despues de un corte ofrece recuperarlas, y quedan como sin guardar")
        recuperado = os.path.join(tmp, "recuperado-devolucion.pdf")
        lector.filedialog.asksaveasfilename = lambda **kw: recuperado
        v.guardar()
        check(os.path.exists(recuperado) and not os.path.exists(guardado),
              "al guardar, el borrador ya no hace falta")
        # Un corte con el cuadro de escribir abierto, ya con una copia guardada.
        def textos(ruta):
            return [m["texto"] for l in (memoria.leer_borrador(ruta) or {}).values() for m in l]
        v._limpiar_seleccion()
        v.seleccion = [0]
        v._editar_nota_seleccionada()
        v._editor.insert("end", " nunca")
        esperar(app, 1.8)
        check(textos(origen) == ["no me pierdas nunca"],
              "el borrador incluye la nota que se esta escribiendo", str(textos(origen)))
        check(textos(recuperado) == ["no me pierdas nunca"],
              "y tambien se ofrece al reabrir la copia ya guardada", str(textos(recuperado)))
        v._cerrar_editor(confirmar=False)
        esperar(app, 1.8)
        check(not textos(origen) and not textos(recuperado), "si se cancela la nota, se olvida")
        with open(guardado, "w") as f:
            f.write("{esto no es un borrador")
        check(memoria.leer_borrador(origen) is None, "un borrador roto no molesta")
    finally:
        memoria.ACTIVA = False
        memoria._carpeta = carpeta_real

    print("\n== 22. PDF con contrasena ==")
    claves = ["mala", "clave123"]
    lector.simpledialog.askstring = lambda *a, **kw: claves.pop(0) if claves else None
    app.abrir_pdf(protegido)
    esperar(app, 0.15)
    v = app.visor
    check(v.ruta == protegido and v.doc.page_count == 1, "pide la clave hasta que abre")
    v._agregar({"tipo": "texto", "x": 90.0, "y": 300.0, "texto": "ok", "color": (0, 0, 0)})
    sin_clave = os.path.join(tmp, "protegido-devolucion.pdf")
    lector.filedialog.asksaveasfilename = lambda **kw: sin_clave
    v.guardar()
    d = pymupdf.open(sin_clave)
    check(not d.needs_pass and d.page_count == 2, "la devolucion sale sin clave, para la IA")
    d.close()
    d = pymupdf.open(protegido)
    check(bool(d.needs_pass), "y el original sigue protegido")
    d.close()
    app.abrir_pdf(protegido)    # sin mas claves = "Cancelar"
    check(app.visor is v, "cancelar no cierra lo que estaba abierto")

    print("\n== 23. Un guardado que falla no rompe la copia anterior ==")
    with open(sin_clave, "rb") as f:
        antes_bytes = f.read()
    reemplazar = A.os.replace

    def replace_roto(*a):
        raise OSError("disco lleno")
    A.os.replace = replace_roto
    try:
        A.guardar(origen, sin_clave, {})
        fallo = False
    except OSError:
        fallo = True
    finally:
        A.os.replace = reemplazar
    with open(sin_clave, "rb") as f:
        check(fallo and f.read() == antes_bytes, "avisa el error y la copia queda como estaba")
    check(not os.path.exists(sin_clave + ".tmp-lector"), "sin dejar basura al lado")
    if WINDOWS:
        # Lo mismo sin simular: Windows no deja reemplazar un archivo que otro
        # programa tiene abierto (lo que pasa con la copia abierta en Acrobat).
        with open(sin_clave, "rb") as abierto:
            try:
                A.guardar(origen, sin_clave, {})
                fallo = False
            except OSError:
                fallo = True
            igual = abierto.read() == antes_bytes
        check(fallo and igual and not os.path.exists(sin_clave + ".tmp-lector"),
              "con la copia abierta en otro programa, avisa y no la toca")

    print("\n== 23b. Una copia que sale rota no se da por guardada ==")
    una = {0: [{"tipo": "texto", "x": 60.0, "y": 60.0, "texto": "no me pierdas",
                "color": (0.9, 0.2, 0.2)}]}
    guardar_pdf = A.pymupdf.Document.save

    def sin_marcas(doc, ruta, *a, **k):         # lo que pasaba con un PDF dañado
        shutil.copyfile(origen, ruta)

    def ilegible(doc, ruta, *a, **k):
        with open(ruta, "wb") as f:
            f.write(b"%PDF-1.7 nada")
    for rota, que in ((sin_marcas, "sin las marcas"), (ilegible, "que no se puede leer")):
        A.pymupdf.Document.save = rota
        try:
            A.guardar(origen, sin_clave, una)
            fallo = False
        except A.CopiaRota:
            fallo = True
        finally:
            A.pymupdf.Document.save = guardar_pdf
        with open(sin_clave, "rb") as f:
            check(fallo and f.read() == antes_bytes and not os.path.exists(sin_clave + ".tmp-lector"),
                  "una copia %s avisa y no pisa la anterior" % que)
    for clave in ("copia_rota", "dlg_no_guardar_roto", "dlg_no_guardar_sin_original"):
        check(all(A.idiomas.TEXTOS[clave].get(i) for i in ("es", "en")),
              "%s esta en los dos idiomas" % clave)

    print("\n== 24. Con muchas notas el mouse sigue liviano ==")
    muchas = [{"tipo": "texto", "x": 50.0, "y": 10.0 + k * 15, "color": (0, 0, 0),
               "texto": "nota %d " % k + "palabra " * 30} for k in range(40)]
    for mk in muchas:
        A.rect_marca(mk)
    t0 = time.perf_counter()
    for mk in muchas:
        A.rect_marca(mk)
    ms = (time.perf_counter() - t0) * 1000
    check(ms < 20, "medir 40 notas en cada movimiento no se siente", "%.1f ms" % ms)


def resumen(tmp):
    print("\n" + "=" * 70)
    if fallos:
        print("FALLAN %d de %d comprobaciones:" % (len(fallos), len(fallos) + len(hechos)))
        for f in fallos:
            print("   - " + f)
        return 1
    print("TODO BIEN: %d comprobaciones pasadas." % len(hechos))
    print("Carpeta de la prueba: %s" % tmp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
