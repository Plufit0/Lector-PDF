# -*- coding: utf-8 -*-
"""
idiomas.py — todo el texto que ve el usuario, en un solo lugar y en dos idiomas.

POR QUE ASI (estandar tomado del proyecto Chispita del mismo autor):
El programa se maneja en espanol y en ingles. En vez de tener las cadenas
sueltas por todo el codigo, viven aca en un diccionario {clave: {'es':.., 'en':..}}.
El resto del programa nunca escribe un cartel a mano: pide t("clave") y este
modulo devuelve la version en el idioma activo.

DECISIONES DE DISENO (leer antes de tocar):

1. EL IDIOMA POR DEFECTO ES 'es', Y NO SE LEE EL ARCHIVO AL IMPORTAR.
   La red de seguridad (autotest.py) crea la ventana directamente (no pasa por
   main()), asi que nunca se llama a cargar_idioma_guardado(): la prueba corre
   SIEMPRE en espanol, sin importar que idioma haya quedado elegido. Si se
   cambia un texto en espanol que el autotest compara (por ejemplo el de "PDF
   con contrasena"), hay que actualizar tambien la comprobacion.

2. FALLBACK SIEMPRE AL ESPANOL. Si falta una clave, o falta el idioma pedido,
   se devuelve la version 'es'. Un cartel nunca queda vacio ni en blanco.

3. PERSISTENCIA EN LA CARPETA DE DATOS DEL USUARIO, no al lado del programa.
   El programa vive en Program Files (solo lectura): el idioma elegido se guarda
   en %LOCALAPPDATA%\\LectorPDF\\idioma.txt, igual que el registro de errores.

4. MODULO SIN DEPENDENCIAS (solo 'os'). Lo importan el programa, el extractor y
   anotaciones.py; no puede arrastrar a pymupdf ni a nada que pueda faltar.

5. ESPANOL ESCRITO BIEN: con tildes, enes y signos de apertura. La interfaz es
   lo que se ve: "Tamano" en vez de "Tamaño" cambia la palabra. (El codigo y
   sus comentarios siguen sin tildes, que es otra cosa.)
"""

import os

_NOMBRE_APP = "LectorPDF"

# Idioma activo. Arranca SIEMPRE en espanol (ver decision 1). main() lo cambia
# a lo que haya quedado guardado; el autotest lo deja como esta.
_idioma = "es"

IDIOMAS_VALIDOS = ("es", "en")


def _archivo_idioma():
    """Ruta del archivito donde se recuerda el idioma elegido."""
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    carpeta = os.path.join(base, _NOMBRE_APP)
    try:
        os.makedirs(carpeta, exist_ok=True)
    except OSError:
        carpeta = os.path.expanduser("~")
    return os.path.join(carpeta, "idioma.txt")


def idioma_actual():
    return _idioma


def set_idioma(codigo, persistir=True):
    """Cambia el idioma activo. Si persistir, lo recuerda para la proxima vez.

    Con persistir=False se fuerza un idioma sin tocar la eleccion guardada
    (sirve para pruebas).
    """
    global _idioma
    if codigo not in IDIOMAS_VALIDOS:
        codigo = "es"
    _idioma = codigo
    if persistir:
        try:
            with open(_archivo_idioma(), "w", encoding="utf-8") as f:
                f.write(codigo)
        except OSError:
            pass
    return _idioma


def cargar_idioma_guardado():
    """Lee el idioma recordado de la sesion anterior.

    La primera vez que se usa el programa, el de Windows: espanol si Windows esta
    en espanol y, si no, ingles. A quien ya lo venia usando sin haber tocado el
    boton no se le cambia nada: sigue en espanol.

    Se llama al arrancar el programa de verdad (main()), NO al importar el
    modulo: por eso el autotest, que no pasa por main(), corre siempre en 'es'.
    """
    global _idioma
    try:
        with open(_archivo_idioma(), encoding="utf-8") as f:
            guardado = f.read().strip().lower()
        if guardado in IDIOMAS_VALIDOS:
            _idioma = guardado
            return _idioma
    except OSError:
        pass
    # Queda anotado: la proxima vez ya no es la primera.
    return set_idioma(_idioma if _ya_se_uso() else _idioma_del_sistema())


def _ya_se_uso():
    """True si el programa ya dejo algo suyo en esta PC."""
    try:
        return bool(os.listdir(os.path.dirname(_archivo_idioma())))
    except OSError:
        return False


def _idioma_del_sistema():
    """'es' o 'en', segun el idioma en que esta Windows."""
    try:
        import ctypes
        # Los diez bits de abajo dicen la lengua, sin el pais: 0x0A es espanol.
        return "es" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x0A else "en"
    except Exception:
        return _idioma          # no es Windows: queda el de siempre


def t(clave, **fmt):
    """Devuelve la cadena de 'clave' en el idioma activo.

    Con datos que van adentro del texto, hay dos formas de usarlo:
      - t("clave") % (a, b)        cuando la plantilla trae %s / %d (el estilo
                                   que ya usaba el programa).
      - t("clave", nombre=x)       cuando la plantilla trae {nombre} (se aplica
                                   .format(**fmt)).
    Si falta la clave o el idioma, cae al espanol; si igual falta, devuelve la
    clave cruda para que se note que falto traducir, en vez de un texto vacio.
    """
    entrada = TEXTOS.get(clave)
    if entrada is None:
        return clave
    cadena = entrada.get(_idioma)
    if cadena is None:
        cadena = entrada.get("es", clave)
    if fmt:
        try:
            cadena = cadena.format(**fmt)
        except Exception:
            pass
    return cadena


# ===========================================================================
# El diccionario.
# ===========================================================================

TEXTOS = {
    # --- boton para cambiar de idioma (dice el idioma AL QUE se pasa) --------
    "boton_idioma": {"es": "English", "en": "Español"},

    # ---------------------------------------------------------- biblioteca ---
    "bib_pdfs_en": {"es": "PDFs en %s", "en": "PDFs in %s"},
    "bib_otra_carpeta": {"es": "Cambiar carpeta…", "en": "Change folder…"},
    "bib_abrir_archivo": {"es": "Abrir archivo…", "en": "Open file…"},
    "bib_actualizar": {"es": "Actualizar", "en": "Refresh"},
    "bib_filtrar": {"es": "Filtrar:", "en": "Filter:"},
    "col_archivo": {"es": "Archivo", "en": "File"},
    "col_modificado": {"es": "Modificado", "en": "Modified"},
    "col_tamano": {"es": "Tamaño", "en": "Size"},
    "bib_elegir_carpeta_titulo": {"es": "Elegir carpeta con PDFs",
                                  "en": "Choose a folder with PDFs"},
    "bib_leyendo": {"es": "Leyendo la carpeta…", "en": "Reading the folder…"},
    "bib_no_leer_carpeta": {"es": "No se pudo leer la carpeta: %s",
                            "en": "Could not read the folder: %s"},
    "bib_cuenta": {"es": "%d PDF(s). Doble clic o Enter para abrir.",
                   "en": "%d PDF(s). Double-click or Enter to open."},
    "bib_cuenta_filtrados": {"es": "%d de %d PDF(s). Doble clic o Enter para abrir.",
                             "en": "%d of %d PDF(s). Double-click or Enter to open."},
    "bib_sin_pdfs": {
        "es": "No hay PDFs en esta carpeta.\n\nTocá “Cambiar carpeta…” para ir a donde los tenés,\n"
              "o “Abrir archivo…” para abrir uno de cualquier lado.",
        "en": "There are no PDFs in this folder.\n\nUse “Change folder…” to go to where yours are,\n"
              "or “Open file…” to open one from anywhere."},
    "bib_sin_coincidencias": {"es": "Ningún PDF coincide con el filtro.\n\nTocá “Quitar el filtro” para verlos todos.",
                              "en": "No PDF matches the filter.\n\nPress “Clear the filter” to see them all."},
    "bib_abrir": {"es": "Abrir", "en": "Open"},
    "bib_quitar_filtro": {"es": "Quitar el filtro", "en": "Clear the filter"},

    # ------------------------------------------------------- visor: barra ----
    "v_carpeta": {"es": "Carpeta", "en": "Folder"},
    "modo_dibujar": {"es": "Dibujar", "en": "Draw"},
    "modo_texto": {"es": "Texto", "en": "Text"},
    "modo_seleccionar": {"es": "Seleccionar", "en": "Select"},
    "modo_borrar": {"es": "Borrar", "en": "Erase"},
    "modo_resaltar": {"es": "Resaltar", "en": "Highlight"},
    "v_grueso": {"es": "Grueso", "en": "Thick"},
    "v_deshacer": {"es": "Deshacer", "en": "Undo"},
    "v_rehacer": {"es": "Rehacer", "en": "Redo"},
    "v_pagina": {"es": "Página", "en": "Page"},
    "v_ancho": {"es": "Ancho", "en": "Width"},
    "v_lista": {"es": "Mis marcas", "en": "My marks"},
    "tip_lista": {"es": "Ver todas tus marcas en una lista y saltar a cada una (Ctrl+L)",
                  "en": "See all your marks in a list and jump to each one (Ctrl+L)"},
    "tip_lista_cerrar": {"es": "Cerrar la lista (Ctrl+L)", "en": "Close the list (Ctrl+L)"},
    "lista_titulo": {"es": "Mis marcas (%d)", "en": "My marks (%d)"},
    "lista_hoja": {"es": "Página %d", "en": "Page %d"},
    "lista_vacia": {"es": "Todavía no marcaste nada. Lo que dibujes, escribas o resaltes "
                          "va a aparecer acá.",
                    "en": "Nothing marked yet. Whatever you draw, write or highlight will "
                          "show up here."},
    "v_buscar": {"es": "Buscar", "en": "Find"},
    "v_guardar": {"es": "Guardar", "en": "Save"},

    # ------------------------------------- carteles de ayuda de los botones --
    "tip_carpeta": {"es": "Volver a la lista de PDFs (Ctrl+W)",
                    "en": "Back to the list of PDFs (Ctrl+W)"},
    "tip_dibujar": {"es": "Dibujar a mano alzada (D)", "en": "Draw freehand (D)"},
    "tip_texto": {"es": "Escribir una nota: clic donde la querés, o arrastrá para elegir su ancho (T)",
                  "en": "Write a note: click where you want it, or drag to choose its width (T)"},
    "tip_seleccionar": {
        "es": "Elegir, mover y editar marcas. Arrastrar en un lugar vacío elige texto (S)",
        "en": "Pick, move and edit marks. Dragging on an empty area selects text (S)"},
    "tip_borrar": {"es": "Borrar la marca en la que hagas clic, o arrastrá por encima de varias (B)",
                   "en": "Erase the mark you click on, or drag over several of them (E)"},
    "tip_resaltar": {"es": "Resaltar texto: arrastrá sobre el texto del documento (R)",
                     "en": "Highlight text: drag over the document's text (H)"},
    "tip_grueso": {"es": "Trazo grueso o fino", "en": "Thick or thin stroke"},
    "tip_deshacer": {"es": "Deshacer (Ctrl+Z)", "en": "Undo (Ctrl+Z)"},
    "tip_rehacer": {"es": "Rehacer (Ctrl+Y)", "en": "Redo (Ctrl+Y)"},
    "tip_alejar": {"es": "Alejar (Ctrl+−)", "en": "Zoom out (Ctrl+−)"},
    "tip_acercar": {"es": "Acercar (Ctrl++)", "en": "Zoom in (Ctrl++)"},
    "tip_pagina": {"es": "Ver la hoja entera (Ctrl+0)", "en": "Fit the whole page (Ctrl+0)"},
    "tip_ancho": {"es": "Ajustar al ancho de la ventana (Ctrl+2)",
                  "en": "Fit to window width (Ctrl+2)"},
    "tip_zoom": {"es": "Zoom actual. 100% = tamaño real (Ctrl+1)",
                 "en": "Current zoom. 100% = actual size (Ctrl+1)"},
    "tip_anterior": {"es": "Página anterior (Re Pág)", "en": "Previous page (Page Up)"},
    "tip_siguiente": {"es": "Página siguiente (Av Pág)", "en": "Next page (Page Down)"},
    "tip_num_pagina": {"es": "Escribí un número y apretá Enter para ir a esa página",
                       "en": "Type a number and press Enter to go to that page"},
    "tip_buscar": {"es": "Buscar en el documento (Ctrl+F)", "en": "Find in the document (Ctrl+F)"},
    "tip_buscar_anterior": {"es": "Anterior (Shift+Enter)", "en": "Previous (Shift+Enter)"},
    "tip_buscar_siguiente": {"es": "Siguiente (Enter o F3)", "en": "Next (Enter or F3)"},
    "tip_buscar_cerrar": {"es": "Cerrar la búsqueda (Esc)", "en": "Close search (Esc)"},
    "tip_idioma": {"es": "Cambiar el idioma del programa", "en": "Change the program's language"},
    "tip_ayuda": {"es": "Cómo se usa (F1)", "en": "How to use it (F1)"},
    "tip_guardar": {"es": "Guardar la devolución (Ctrl+S)", "en": "Save the feedback (Ctrl+S)"},
    "tip_guardar_mas": {"es": "Guardar como… y copiar archivo", "en": "Save as… and copy file"},
    "tip_ojo": {"es": "Ocultar tus marcas para leer el documento limpio, y volver a mostrarlas",
                "en": "Hide your marks to read the clean document, and show them again"},
    "color_rojo": {"es": "Rojo", "en": "Red"},
    "color_naranja": {"es": "Naranja", "en": "Orange"},
    "color_verde": {"es": "Verde", "en": "Green"},
    "color_azul": {"es": "Azul", "en": "Blue"},
    "color_negro": {"es": "Negro", "en": "Black"},

    # ------------------------------------------------------ visor: buscar ----
    "buscar_etiqueta": {"es": "Buscar:", "en": "Find:"},
    "buscar_sin_resultados": {"es": "Sin resultados", "en": "No results"},
    "buscar_buscando": {"es": "Buscando…", "en": "Searching…"},
    "buscar_leyendo": {"es": "Leyendo hojas escaneadas… (faltan %d)",
                       "en": "Reading scanned pages… (%d left)"},
    "buscar_n_de_m": {"es": "%d de %d", "en": "%d of %d"},

    # ------------------------------------------- visor: ocultar marcas ----
    # Dice la ACCION que hace el boton. Apretado (hundido y de color), las
    # marcas estan ocultas y el texto pasa a "Mostrar marcas" (decision del
    # Disenador, sept-2026).
    "ojo_ocultar": {"es": "Ocultar marcas", "en": "Hide marks"},
    "ojo_mostrar": {"es": "Mostrar marcas", "en": "Show marks"},

    # ------------------------------------------------------- visor: panel ----
    "pnl_comentar": {"es": "Comentar esta frase", "en": "Comment on this sentence"},
    "pnl_dibujar_sobre": {"es": "Dibujar sobre esta frase",
                          "en": "Draw over this sentence"},
    "pnl_resaltar": {"es": "Resaltar esta frase", "en": "Highlight this sentence"},
    "pnl_resaltado": {"es": "Resaltado", "en": "Highlight"},
    "pnl_nombre_interno": {"es": "NOMBRE INTERNO", "en": "INTERNAL NAME"},
    "pnl_ok": {"es": "OK", "en": "OK"},
    "pnl_referencia_a": {"es": "REFERENCIA A", "en": "REFERENCE TO"},
    "pnl_elegir": {"es": "Elegir", "en": "Choose"},
    "pnl_quitar": {"es": "Quitar", "en": "Remove"},
    "pnl_color": {"es": "COLOR", "en": "COLOR"},
    "pnl_grosor_titulo": {"es": "GROSOR", "en": "THICKNESS"},
    "grosor_fino": {"es": "Fino", "en": "Thin"},
    "grosor_medio": {"es": "Medio", "en": "Medium"},
    "grosor_grueso": {"es": "Grueso", "en": "Thick"},
    "pnl_editar_texto": {"es": "Editar el texto", "en": "Edit the text"},
    "pnl_letra_titulo": {"es": "TAMAÑO DE LETRA", "en": "TEXT SIZE"},
    "pnl_unificar": {"es": "Unificar en un solo dibujo",
                     "en": "Merge into a single drawing"},
    "pnl_borrar": {"es": "Borrar", "en": "Delete"},
    "pnl_soltar": {"es": "Soltar la selección", "en": "Clear the selection"},

    # ------------------------------------------- visor: panel (dinamico) ----
    "pnl_texto_manual": {"es": "Texto del documento", "en": "Document text"},
    "pnl_caracteres_cita": {"es": "%d caracteres\n“%s”",
                            "en": "%d characters\n“%s”"},
    "pnl_dibujo_mano": {"es": "Dibujo a mano", "en": "Freehand drawing"},
    "pnl_datos_dibujo": {
        "es": "Página %d  ·  %d trazo(s), %d puntos  ·  %.0f × %.0f pt",
        "en": "Page %d  ·  %d stroke(s), %d points  ·  %.0f × %.0f pt"},
    "pnl_nota_escrita": {"es": "Nota escrita", "en": "Written note"},
    "pnl_datos_nota": {"es": "Página %d  ·  %d caracteres\n“%s”",
                       "en": "Page %d  ·  %d characters\n“%s”"},
    "pnl_n_marcas": {"es": "%d marcas elegidas", "en": "%d marks selected"},
    "pnl_datos_varias": {"es": "Página %d  ·  %d dibujo(s), %d nota(s)",
                         "en": "Page %d  ·  %d drawing(s), %d note(s)"},
    "pnl_ninguna": {"es": "(ninguna)", "en": "(none)"},
    "ref_la_frase": {"es": "la frase: %s", "en": "the sentence: %s"},
    "ref_la_marca": {"es": "la marca: %s", "en": "the mark: %s"},

    # ------------------------------------------------- menu del clic derecho --
    "menu_copiar": {"es": "Copiar", "en": "Copy"},
    "menu_cortar": {"es": "Cortar", "en": "Cut"},
    "menu_pegar": {"es": "Pegar acá", "en": "Paste here"},
    "menu_guardar_como": {"es": "Guardar como…", "en": "Save as…"},
    # Sufijo del nombre de la copia guardada, en el idioma de la interfaz.
    "sufijo_devolucion": {"es": "devolucion", "en": "feedback"},
    "tecla_supr": {"es": "Supr", "en": "Del"},
    "menu_nota_aca": {"es": "Escribir una nota acá", "en": "Write a note here"},
    "menu_seleccionar_todo": {"es": "Seleccionar todas las marcas",
                              "en": "Select all marks"},

    # ----------------------------------------------- visor: pie (mensajes) ---
    "pie_comentar": {
        "es": "Hacé clic donde quieras la nota. Va a quedar atada a: "
              "“%s”   (Esc para cancelar)",
        "en": "Click where you want the note. It will be tied to: "
              "“%s”   (Esc to cancel)"},
    "pie_dibujar": {
        "es": "Dibujá donde quieras. El dibujo va a quedar atado a: "
              "“%s”   (Esc para cancelar)",
        "en": "Draw wherever you want. The drawing will be tied to: "
              "“%s”   (Esc to cancel)"},
    "pie_elegir_ref": {
        "es": "Elegí la referencia: arrastrá sobre una frase del documento "
              "o hacé clic en otra marca.   (Esc para cancelar)",
        "en": "Choose the reference: drag over a sentence of the document "
              "or click another mark.   (Esc to cancel)"},
    "pie_ref_guardada": {"es": "Referencia guardada.", "en": "Reference saved."},
    "pie_copiado": {"es": "Copiado: %d caracteres del documento.",
                    "en": "Copied: %d characters of the document."},
    "pie_renombrado": {"es": "Ahora se llama “%s”.",
                       "en": "Now it is called “%s”."},
    "pie_unificados": {"es": "%d dibujos unidos en uno solo (%d trazos).",
                       "en": "%d drawings merged into one (%d strokes)."},
    "pie_hay_copia_pagina": {"es": "Seguís en la página %d.", "en": "Back on page %d."},
    "pie_hay_copia": {
        "es": "Tus marcas de antes están en “%s”. Clic acá para abrirla.",
        "en": "Your earlier marks are in “%s”. Click here to open it."},
    "pie_escribiendo": {
        "es": "Escribiendo una nota  —  Esc o clic afuera para confirmar",
        "en": "Writing a note  —  Esc or click outside to confirm"},
    "pie_leyendo": {"es": "Leyendo el texto de la foto…", "en": "Reading the text in the image…"},
    "pie_retomado": {"es": "Seguís en la página %d, donde lo dejaste. Ctrl+Inicio: volver al principio.",
                     "en": "Back on page %d, where you left off. Ctrl+Home: go to the start."},
    "ayudante_caido": {"es": "Se interrumpió el trabajo. Probá de nuevo.",
                       "en": "The work was interrupted. Please try again."},
    "pie_hoja_danada": {"es": "Esa hoja no se puede leer: el archivo cambió o está dañado. Seguís en la de antes.",
                        "en": "That page cannot be read: the file changed or is damaged. You are still on the previous one."},
    "pie_cargando": {"es": "Cargando la hoja…", "en": "Loading the page…"},
    "pie_guardando": {"es": "Guardando…", "en": "Saving…"},
    "pie_guardado": {"es": "Guardado en %s.", "en": "Saved to %s."},
    "pie_archivo_copiado": {"es": "Archivo copiado: pegalo en el chat con Ctrl+V.",
                            "en": "File copied: paste it in the chat with Ctrl+V."},
    "pie_archivo_no_copiado": {
        "es": "No se pudo copiar el archivo. Está guardado en %s: arrastralo al chat desde ahí.",
        "en": "The file could not be copied. It is saved in %s: drag it into the chat from there."},
    "pie_copiadas": {"es": "%d marca(s) copiada(s). Ctrl+V para pegar.",
                     "en": "%d mark(s) copied. Ctrl+V to paste."},
    "pie_pegadas": {"es": "%d marca(s) pegada(s).", "en": "%d mark(s) pasted."},

    # ------------------------------------------------------- visor: errores --
    "v_pdf_sin_paginas": {
        "es": "El PDF no tiene ninguna página: puede estar dañado.",
        "en": "The PDF has no pages: it may be damaged."},

    # ----------------------------------------------------------- guardar -----
    "dlg_sin_marcas_titulo": {"es": "Sin marcas", "en": "No marks"},
    "dlg_sin_marcas_cuerpo": {
        "es": "Todavía no hay ninguna marca. ¿Guardar igual?",
        "en": "There are no marks yet. Save anyway?"},
    "dlg_guardar_titulo": {"es": "Guardar devolución", "en": "Save feedback"},
    "dlg_abrir_titulo": {"es": "Abrir un PDF", "en": "Open a PDF"},
    "dlg_incompleto_titulo": {"es": "Guardado incompleto", "en": "Incomplete save"},
    "dlg_incompleto_cuerpo": {
        "es": "El archivo se guardó en:\n%s\n\nPERO estas marcas quedaron afuera:\n\n%s",
        "en": "The file was saved to:\n%s\n\nBUT these marks were left out:\n\n%s"},
    "dlg_no_guardar_titulo": {"es": "No se pudo guardar", "en": "Could not save"},
    "dlg_no_guardar_cuerpo": {
        "es": "%s\n\nEl PDF anterior quedó intacto y tus marcas siguen en pantalla:\n"
              "probá con Guardar como… (Ctrl+Shift+S) y otro nombre.",
        "en": "%s\n\nThe previous PDF is untouched and your marks are still on screen:\n"
              "try Save as… (Ctrl+Shift+S) with a different name."},
    "copia_rota": {
        "es": "Este PDF está dañado por dentro y la copia salía incompleta.",
        "en": "This PDF is damaged inside and the copy came out incomplete."},
    "dlg_no_guardar_roto": {
        "es": "%s\n\nNo se guardó nada y tus marcas no se pierden: vuelven a aparecer al "
              "abrir este mismo PDF.\nPara marcarlo y guardarlo, conseguí otra copia, o abrilo en "
              "el navegador e imprimilo como PDF.",
        "en": "%s\n\nNothing was saved and your marks are not lost: they come back when you "
              "open this same PDF.\nTo mark it and save it, get another copy, or open it in your "
              "browser and print it to PDF."},
    "dlg_no_guardar_sin_original": {
        "es": "El PDF original ya no está en:\n%s\n\nVolvé a conectar el disco o ponelo en ese "
              "lugar, y guardá de nuevo. Tus marcas siguen en pantalla.",
        "en": "The original PDF is no longer at:\n%s\n\nReconnect the drive or put the file back "
              "there, and save again. Your marks are still on screen."},

    # ----------------------------------------------------- dialogo guardado --
    # Rehecho en sept-2026: ya no hay mensaje para pegar. La devolucion trae una
    # hoja-guia que le explica a la IA como leerla (guia.py).
    "dlg_guardado_titulo": {"es": "Guardado", "en": "Saved"},
    "dlg_devolucion_guardada": {"es": "Devolución guardada", "en": "Feedback saved"},
    "dlg_guardado_info": {
        "es": "Ya está lista para mandar: subila a cualquier chat de IA (ChatGPT, Gemini, "
              "Claude…) y pedile lo que necesites. No hace falta explicarle nada: la primera "
              "hoja del PDF le dice cómo leer tus marcas.",
        "en": "It is ready to send: upload it to any AI chat (ChatGPT, Gemini, Claude…) and "
              "ask for what you need. No need to explain anything: the first page of the PDF "
              "tells it how to read your marks."},
    "dlg_copiar_archivo": {"es": "Copiar archivo", "en": "Copy file"},
    "tip_copiar_archivo": {
        "es": "Copia el PDF para pegarlo en el chat con Ctrl+V",
        "en": "Copies the PDF so you can paste it in the chat with Ctrl+V"},
    "dlg_archivo_copiado": {"es": "✓ Copiado. Ahora, en el chat, apretá Ctrl+V.",
                            "en": "✓ Copied. Now press Ctrl+V in the chat."},
    "dlg_archivo_no_copiado": {
        "es": "No se pudo copiar. Usá Abrir carpeta y arrastrá el archivo al chat.",
        "en": "It could not be copied. Use Open folder and drag the file into the chat."},
    "dlg_abrir_carpeta": {"es": "Abrir carpeta", "en": "Open folder"},
    "dlg_listo": {"es": "Listo", "en": "Done"},

    # ------------------------------------------------------- app: titulo -----
    "app_titulo": {"es": "Lector PDF", "en": "Lector PDF"},
    "app_titulo_carpeta": {"es": "Lector PDF  —  %s", "en": "Lector PDF  —  %s"},
    "app_titulo_doc": {"es": "%s%s  —  Lector PDF", "en": "%s%s  —  Lector PDF"},

    # ------------------------------------------------------- app: errores ----
    "app_fallo_titulo": {"es": "Algo salió mal", "en": "Something went wrong"},
    "app_fallo_cuerpo": {
        "es": "%s\n\nEs el error número %d de esta sesión.\n"
              "Quedaron todos anotados en:\n%s\n\nPodés avisarlo acá (sumá ese archivo):\n%s",
        "en": "%s\n\nThis is error number %d of this session.\n"
              "They were all logged in:\n%s\n\nYou can report it here (attach that file):\n%s"},
    "app_no_abrir_titulo": {"es": "No se pudo abrir", "en": "Could not open"},
    "app_no_abrir_cuerpo": {"es": "%s\n\n%s", "en": "%s\n\n%s"},
    "app_no_esta": {
        "es": "El archivo ya no está en esa carpeta: lo movieron, lo borraron o el disco no está conectado.",
        "en": "The file is no longer in that folder: it was moved or deleted, or the drive is not connected."},
    "app_pdf_danado": {
        "es": "El archivo está dañado o incompleto. Si lo bajaste o lo copiaste, probá de nuevo.",
        "en": "The file is damaged or incomplete. If you downloaded or copied it, try again."},
    "no_es_pdf": {
        "es": "Este archivo no es un PDF, aunque su nombre termine en .pdf: adentro hay otra cosa "
              "(una foto, una página web…). Si lo bajaste, volvé a bajarlo.",
        "en": "This file is not a PDF, even though its name ends in .pdf: there is something else inside "
              "(a photo, a web page…). If you downloaded it, download it again."},
    "dlg_cambio_titulo": {"es": "La copia cambió", "en": "The copy has changed"},
    "dlg_cambio_cuerpo": {
        "es": "Otro programa cambió “%s” desde que la abriste o la guardaste.\n"
              "Si guardás encima, lo que agregó se puede perder.\n\n"
              "¿Guardar con otro nombre?\n\nSí: elegís otro nombre.   No: guarda encima igual.",
        "en": "Another program changed “%s” since you opened or saved it.\n"
              "If you save over it, what it added may be lost.\n\n"
              "Save with a different name?\n\nYes: you choose another name.   No: saves over it anyway."},
    "fallo_marcas": {"es": "No se pudieron escribir %d marca(s): %s",
                     "en": "%d mark(s) could not be written: %s"},
    "fallo_guia": {"es": "hoja-guía: %s", "en": "guide page: %s"},
    "fallo_que": {"es": "página %d, %s", "en": "page %d, %s"},
    "fallo_sin_hoja": {"es": "página %d, %s: el PDF ya no tiene esa hoja",
                       "en": "page %d, %s: the PDF no longer has that page"},
    "fallo_nombre": {"es": "%s (nombre o referencia): %s", "en": "%s (name or reference): %s"},
    "fallo_frase": {"es": "%s (frase atada): %s", "en": "%s (tied sentence): %s"},
    "formato_fecha": {"es": "%d/%m/%Y %H:%M", "en": "%Y-%m-%d %H:%M"},

    # -------------------------------------------- registro de errores -------
    "reg_titulo": {"es": "ERRORES DE LA ÚLTIMA SESIÓN DEL LECTOR PDF",
                   "en": "ERRORS OF THE LAST LECTOR PDF SESSION"},
    "reg_programa": {"es": "Programa: %s", "en": "Program: %s"},
    "reg_total": {"es": "Total: %d error(es)", "en": "Total: %d error(s)"},
    "reg_avisar": {"es": "Se avisan en: %s", "en": "Report them at: %s"},
    "reg_resumen": {"es": "RESUMEN (para leer de un vistazo)", "en": "SUMMARY"},
    "reg_detalle": {"es": "DETALLE COMPLETO", "en": "FULL DETAILS"},
    "reg_no_escrito": {"es": "(no se pudo escribir el registro)", "en": "(the log could not be written)"},
    "reg_sin_detalle": {"es": "(sin detalle técnico)", "en": "(no technical details)"},
    "err_guardado_incompleto": {"es": "Guardado incompleto en %s", "en": "Incomplete save to %s"},
    "err_no_guardar": {"es": "No se pudo guardar en %s", "en": "Could not save to %s"},
    "err_no_copiar": {"es": "No se pudo copiar el archivo al portapapeles",
                      "en": "Could not copy the file to the clipboard"},
    "err_ventana": {"es": "Fallo no previsto en la ventana", "en": "Unexpected failure in the window"},
    "err_no_abrir": {"es": "No se pudo abrir %s", "en": "Could not open %s"},
    "dlg_original_titulo": {"es": "Ese es el original", "en": "That is the original"},
    "dlg_original_cuerpo": {
        "es": "Ese PDF no es una copia con tus marcas, y los originales no se tocan.\n"
              "Elegí otro nombre para la copia.",
        "en": "That PDF is not a copy with your marks, and originals are never changed.\n"
              "Choose another name for the copy."},
    "app_sin_guardar_titulo": {"es": "Hay marcas sin guardar",
                               "en": "There are unsaved marks"},
    "app_sin_guardar_cuerpo": {
        "es": "Tenés cambios sin guardar (%d marca(s) en total).\n\n¿Guardar antes de salir?",
        "en": "You have unsaved changes (%d mark(s) in total).\n\nSave before leaving?"},

    # --------------------------------------- app: arranque fatal (bootstrap) -
    "app_falta_libreria": {
        "es": "Falta una librería que el programa necesita:\n\n    %s\n\n"
              "Se está usando este Python:\n    %s\n\n"
              "Se arregla instalándola con:\n    \"%s\" -m pip install pymupdf pillow",
        "en": "A library the program needs is missing:\n\n    %s\n\n"
              "This Python is being used:\n    %s\n\n"
              "Fix it by installing it with:\n    \"%s\" -m pip install pymupdf pillow"},
    "app_no_arranco_titulo": {"es": "El Lector PDF no pudo arrancar",
                              "en": "Lector PDF could not start"},
    "app_no_arranco_cuerpo": {
        "es": "%s\n\nEl detalle quedó en:\n%s\n\nAvisalo acá, con ese detalle:\n%s",
        "en": "%s\n\nThe details are in:\n%s\n\nReport it here, with those details:\n%s"},

    # ------------------------------------------------ anotaciones.py (visible) -
    "pdf_con_contrasena": {
        "es": "Este PDF está protegido con contraseña.",
        "en": "This PDF is password-protected."},
    "dlg_clave_titulo": {"es": "PDF con contraseña", "en": "Password-protected PDF"},
    "dlg_clave_cuerpo": {
        "es": "“%s” pide una contraseña para abrirse.\n\n"
              "Ojo: la copia con tus marcas se guarda SIN contraseña,\n"
              "para que la IA pueda leerla.",
        "en": "“%s” needs a password to open.\n\n"
              "Note: the copy with your marks is saved WITHOUT a password,\n"
              "so that the AI can read it."},
    "dlg_clave_mal": {"es": "Esa contraseña no abre “%s”.\nProbá de nuevo:",
                      "en": "That password does not open “%s”.\nTry again:"},
    "dlg_borrador_titulo": {"es": "Marcas sin guardar", "en": "Unsaved marks"},
    "dlg_borrador_cuerpo": {
        "es": "La última vez el programa se cerró sin guardar.\n"
              "Quedó una copia con %d marca(s) de este PDF.\n\n¿Recuperarla? Si elegís No, se descarta.",
        "en": "Last time the program closed without saving.\n"
              "There is a copy with %d mark(s) for this PDF.\n\nRecover it? If you choose No, it is discarded."},
}
