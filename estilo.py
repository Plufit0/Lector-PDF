# -*- coding: utf-8 -*-
"""
estilo.py — el aspecto del programa en un solo lugar: colores, botones e iconos.

DECISIONES DE DISENO (dic-2026):

1. Los botones son planos, con un tono suave al pasar el mouse. La herramienta
   activa queda pintada de celeste y Guardar es el único botón lleno: se ve de
   un vistazo qué está puesto y cuál es el paso final.

2. LOS ICONOS SE DIBUJAN ACÁ, con PIL, y no salen de una letra de Windows ni de
   archivos. Así son iguales en cualquier Windows y nítidos a cualquier escala.

3. TODO LO QUE SE MIDE EN PÍXELES PASA POR px(). Windows agranda la letra en las
   notebooks (125%, 150%) pero no los píxeles: el panel de la derecha quedaba
   chico y cortaba el color negro, y las filas de la lista cortaban el texto.

4. El tema es "clam" y no "vista": el nativo no deja elegir colores, y con los
   botones planos quedaba mitad de una época y mitad de otra.
"""

import tkinter as tk
from tkinter import ttk
from tkinter import font as tkfont

from PIL import Image, ImageDraw, ImageTk

BARRA = "#FFFFFF"
FONDO = "#F6F7F9"
BORDE = "#DDE1E6"
LIENZO = "#D3D8DE"
SOMBRA = "#B4BBC4"
TINTA = "#1F2328"
GRIS = "#5B6472"
APAGADO = "#A3ABB5"
AZUL = "#1B5E9E"
AZUL_OSCURO = "#154B7F"
CELESTE = "#DCE9F7"
PASO = "#EDF0F4"            # al pasar el mouse
LETRA = "Segoe UI"

_escala = 1.0


def px(n):
    """Píxeles a la escala de la pantalla (ver decisión 3)."""
    return int(round(n * _escala))


def preparar(raiz):
    """Se llama una vez, al crear la ventana."""
    global _escala
    try:
        _escala = max(1.0, float(raiz.winfo_fpixels("1i")) / 96.0)
    except tk.TclError:
        _escala = 1.0
    raiz._iconos = {}
    st = ttk.Style(raiz)
    try:
        st.theme_use("clam")
    except tk.TclError:
        pass
    raiz.configure(bg=FONDO)
    st.configure(".", background=FONDO, foreground=TINTA, font=(LETRA, 9),
                 bordercolor=BORDE, lightcolor=BORDE, darkcolor=BORDE,
                 troughcolor=FONDO, focuscolor=AZUL)
    st.configure("Barra.TFrame", background=BARRA)
    st.configure("Barra.TLabel", background=BARRA)
    for clase in ("TEntry", "TSpinbox"):
        st.configure(clase, fieldbackground="white", padding=px(4), arrowsize=px(9),
                     bordercolor="#C4CAD1", lightcolor="white", darkcolor="white",
                     background="white", arrowcolor=GRIS)
        st.map(clase, bordercolor=[("focus", AZUL)], lightcolor=[("focus", AZUL)])
    # Las filas se miden con la letra: con un alto fijo se cortaban al 150%.
    fila = tkfont.Font(raiz, font=(LETRA, 10)).metrics("linespace")
    st.configure("Treeview", background="white", fieldbackground="white", foreground=TINTA,
                 font=(LETRA, 10), rowheight=fila + px(13), borderwidth=0, relief="flat",
                 indent=px(14))
    st.map("Treeview", background=[("selected", CELESTE)], foreground=[("selected", TINTA)])
    st.configure("Treeview.Heading", background=FONDO, foreground=GRIS, relief="flat",
                 font=(LETRA, 9), padding=(px(6), px(6)))
    st.map("Treeview.Heading", background=[("active", PASO)])
    st.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
    # Barra de desplazamiento lisa, sin flechitas.
    for lado, dir_ in (("Vertical", "ns"), ("Horizontal", "we")):
        st.layout("%s.TScrollbar" % lado, [("%s.Scrollbar.trough" % lado, {
            "sticky": "nswe",
            "children": [("%s.Scrollbar.thumb" % lado, {"expand": "1", "sticky": "nswe"})]})])
        st.configure("%s.TScrollbar" % lado, background="#BFC6CE", troughcolor="#ECEFF2",
                     bordercolor="#ECEFF2", lightcolor="#BFC6CE", darkcolor="#BFC6CE",
                     gripcount=0, arrowsize=px(13), width=px(13))
        st.map("%s.TScrollbar" % lado,
               background=[("disabled", "#ECEFF2"), ("active", "#98A2AD")],
               lightcolor=[("disabled", "#ECEFF2"), ("active", "#98A2AD")],
               darkcolor=[("disabled", "#ECEFF2"), ("active", "#98A2AD")])
    st.configure("TNotebook", background="white", borderwidth=0, tabmargins=0)
    st.configure("TNotebook.Tab", background="white", foreground=GRIS, borderwidth=0,
                 font=(LETRA, 10), padding=(px(14), px(7)))
    st.map("TNotebook.Tab", background=[("selected", CELESTE), ("active", PASO)],
           foreground=[("selected", AZUL)], padding=[("selected", (px(14), px(7)))],
           expand=[("selected", (0, 0, 0, 0))])


class Boton(tk.Button):
    """Botón plano. clase: "normal" (transparente), "suave" (con borde, para
    paneles) o "primario" (lleno). marcar(True) lo deja puesto."""

    COLORES = {"normal": (BARRA, TINTA, PASO), "suave": ("#FFFFFF", TINTA, PASO),
               "primario": (AZUL, "white", AZUL_OSCURO)}

    def __init__(self, padre, texto="", comando=None, icono=None, clase="normal", tinta=None,
                 **kw):
        self.activo = False
        self.clase = clase
        fondo, letra, _ = self.COLORES[clase]
        if clase == "normal":
            # Se confunde con lo que tiene atras (la barra es blanca; el pie, gris).
            try:
                fondo = padre.cget("bg")
            except tk.TclError:
                fondo = BARRA
        self._fondo = fondo
        borde = 1 if clase == "suave" else 0
        opciones = dict(text=texto, command=comando, takefocus=0, relief="flat", bd=0,
                        bg=fondo, fg=letra, activeforeground=letra,
                        disabledforeground=APAGADO, font=(LETRA, 9), padx=px(6), pady=px(4),
                        highlightthickness=borde, highlightbackground="#C9CFD6", cursor="hand2")
        if borde and padre.tk.call("tk", "windowingsystem") == "win32":
            # Windows solo dibuja el borde del botón "por defecto", y con este color.
            opciones.update(default="active", highlightcolor="#C9CFD6")
        opciones.update(kw)
        super().__init__(padre, **opciones)
        self._nombre_icono, self._tinta = icono, tinta
        if icono:
            self.icono(icono)
        self.bind("<Enter>", lambda e: self._pintar(True), add="+")
        self.bind("<Leave>", lambda e: self._pintar(False), add="+")
        self._pintar(False)

    def icono(self, nombre):
        self._nombre_icono = nombre
        color = self._tinta or ("white" if self.clase == "primario" else
                                (AZUL if self.activo else "#3C444D"))
        self.config(image=imagen(self, nombre, color),
                    compound="left" if self.cget("text") else "center")

    def marcar(self, activo):
        self.activo = bool(activo)
        self.config(fg=AZUL if self.activo else self.COLORES[self.clase][1])
        if self._nombre_icono:
            self.icono(self._nombre_icono)
        self._pintar(False)

    def _pintar(self, encima):
        paso = self.COLORES[self.clase][2]
        fondo = CELESTE if self.activo else (
            paso if encima and str(self.cget("state")) != "disabled" else self._fondo)
        self.config(bg=fondo, activebackground=CELESTE if self.activo else paso)


# ------------------------------------------------------------------ iconos ----

_FINO = 8       # se dibuja 8 veces más grande y se achica: bordes suaves


def _dibujo(nombre, color, lado):
    """Un icono sobre una grilla de 24 x 24."""
    k = lado * _FINO / 24.0
    img = Image.new("RGBA", (lado * _FINO, lado * _FINO), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    def linea(*pts, g=1.9, c=color):
        p = [(x * k, y * k) for x, y in pts]
        d.line(p, fill=c, width=int(g * k), joint="curve")
        r = g * k / 2
        for x, y in (p[0], p[-1]):
            d.ellipse((x - r, y - r, x + r, y + r), fill=c)

    def forma(*pts, c=color):
        d.polygon([(x * k, y * k) for x, y in pts], fill=c)

    def arco(x0, y0, x1, y1, desde, hasta, g=1.9):
        d.arc((x0 * k, y0 * k, x1 * k, y1 * k), desde, hasta, fill=color, width=int(g * k))

    if nombre == "seleccionar":
        forma((6, 3), (6, 19.5), (10.2, 15.6), (13, 21.5), (15.8, 20.2), (13, 14.5), (18.6, 14.2))
    elif nombre == "dibujar":
        linea((4, 20), (5.2, 15.2), (16, 4.4), (19.6, 8), (8.8, 18.8), (4, 20))
        linea((13.4, 7), (17, 10.6), g=1.6)
    elif nombre == "texto":
        linea((5, 5.5), (19, 5.5), g=2.2)
        linea((12, 5.5), (12, 19.5), g=2.2)
    elif nombre == "resaltar":
        linea((3.5, 20.5), (20.5, 20.5), g=3.2, c="#FFC815")
        linea((8, 15.5), (7, 12.2), (14.6, 3.8), (19, 7.8), (11.4, 16.2), (8, 15.5))
    elif nombre == "borrar":
        linea((8.4, 19.6), (4, 15.2), (14, 5.2), (20, 11.2), (11.6, 19.6), (8.4, 19.6))
        linea((9.2, 10), (15.2, 16), g=1.6)
        linea((11.6, 19.8), (20, 19.8), g=1.6)
    elif nombre in ("deshacer", "rehacer"):
        linea((9, 4.6), (4.6, 9), (9, 13.4))
        linea((4.8, 9), (14.2, 9))
        arco(8.7, 8.1, 19.7, 19.1, 270, 90)
        linea((14.2, 18.15), (10.5, 18.15))
    elif nombre in ("menos", "mas"):
        linea((6, 12), (18, 12))
        if nombre == "mas":
            linea((12, 6), (12, 18))
    elif nombre in ("anterior", "siguiente"):
        linea((14.5, 5.5), (8, 12), (14.5, 18.5), g=2.1)
    elif nombre == "abajo":
        linea((6.5, 9.5), (12, 15), (17.5, 9.5), g=2.1)
    elif nombre in ("ojo", "ojo_no"):
        arco(1.2, 6.4, 22.8, 28, 208, 332)
        arco(1.2, -4, 22.8, 17.6, 28, 152)
        d.ellipse((9 * k, 9 * k, 15 * k, 15 * k), fill=color)
        if nombre == "ojo_no":
            linea((4.5, 20), (19.5, 4))
    elif nombre == "buscar":
        d.ellipse((3.6 * k, 3.6 * k, 16 * k, 16 * k), outline=color, width=int(1.9 * k))
        linea((14.6, 14.6), (20.4, 20.4), g=2.3)
    elif nombre == "lista":
        for y in (6, 12, 18):
            linea((9, y), (20, y))
            linea((4.4, y), (4.6, y), g=2.6)
    elif nombre == "guardar":
        linea((4, 4), (16.6, 4), (20, 7.4), (20, 20), (4, 20), (4, 4))
        linea((7.6, 4.4), (7.6, 9), (14.6, 9), (14.6, 4.4), g=1.6)
        linea((7.4, 19.6), (7.4, 13.4), (16.6, 13.4), (16.6, 19.6), g=1.6)
    elif nombre == "carpeta":
        linea((3, 6), (3, 19), (21, 19), (21, 8), (11.5, 8), (9.2, 5.6), (3, 5.6), (3, 7))
    elif nombre == "cerrar":
        linea((6.5, 6.5), (17.5, 17.5))
        linea((17.5, 6.5), (6.5, 17.5))
    elif nombre in ("pdf", "pdf_marcado"):
        forma((5, 2), (14.5, 2), (19.5, 7), (19.5, 22), (5, 22), c="#D93F3F")
        forma((14.5, 2), (19.5, 7), (14.5, 7), c="#F2A3A3")
        for y in (11, 14.4, 17.8):
            linea((8.2, y), (16.2, y), g=1.3, c="white")
        if nombre == "pdf_marcado":     # una devolución: lleva un lápiz encima
            d.ellipse((11.5 * k, 11.5 * k, 23.8 * k, 23.8 * k), fill="white")
            d.ellipse((12.3 * k, 12.3 * k, 23 * k, 23 * k), fill=AZUL)
            linea((15.3, 20), (19.9, 15.4), g=2, c="white")
    elif nombre == "punto":
        d.ellipse((3.5 * k, 3.5 * k, 20.5 * k, 20.5 * k), fill=color)
    elif nombre == "punto_activo":
        d.ellipse((1 * k, 1 * k, 23 * k, 23 * k), outline=color, width=int(1.9 * k))
        d.ellipse((5 * k, 5 * k, 19 * k, 19 * k), fill=color)
    if nombre in ("rehacer", "siguiente"):
        img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    return img.resize((lado, lado), Image.Resampling.LANCZOS)


def imagen(widget, nombre, color=TINTA, lado=17):
    """El icono listo para Tk. Se guarda en la ventana: Tk no conserva las
    imágenes por su cuenta y, si nadie las tiene, el botón queda vacío."""
    raiz = widget.winfo_toplevel()
    while raiz.master is not None:
        raiz = raiz.master.winfo_toplevel()
    guardadas = raiz.__dict__.setdefault("_iconos", {})
    clave = (nombre, color, px(lado))
    if clave not in guardadas:
        guardadas[clave] = ImageTk.PhotoImage(_dibujo(nombre, color, px(lado)), master=raiz)
    return guardadas[clave]
