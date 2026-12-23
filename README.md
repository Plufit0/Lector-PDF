<p align="center">
  <a href="#-español">🇦🇷 Español</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="#-english">🇺🇸 English</a>
</p>

---

## 🇦🇷 Español

<p align="center">
  <img src="docs/banner.png" alt="Lector PDF" width="820">
</p>

> 💻 Para **Windows de 64 bits** (10 u 11). **No usa internet: nada sale de tu PC.**

**Lector PDF** abre cualquier PDF, te deja marcarlo encima con dibujos y notas, y
lo guarda de forma que un agente conversacional (un asistente de IA) entienda
exactamente qué marcaste y sobre qué parte del texto.

La devolución se explica sola: el PDF guardado trae al principio una **hoja-guía**
que le dice a la IA qué es el archivo y describe cada marca (qué es y sobre qué
texto cae), y cada marca lleva al lado su número. Lo subís a cualquier chat de IA
y listo: no hace falta copiar ningún mensaje aparte.

> 🔒 **Tu PDF original nunca se modifica.** Las marcas se guardan siempre en una
> copia nueva (`documento-devolucion.pdf`), así que podés marcar sin miedo.

<p align="center"><img src="docs/captura-es.png" alt="Lector PDF en español" width="900"></p>

### Qué se puede hacer

- **Dibujar** a mano alzada, **escribir notas** y **resaltar** texto encima del PDF.
- **Atar** una nota o un dibujo a una frase concreta, para que no haya dudas de
  a qué se refiere.
- **Mover, copiar, recolorear, renombrar, unir y borrar** lo marcado. Las notas
  se ajustan solas a su texto; sus manijas cambian el tamaño del recuadro y el
  panel, el tamaño de letra.
- **Ocultar las marcas** un momento para leer el documento limpio.
- **Buscar** texto en el documento, también en hojas escaneadas y sin importar
  las tildes, y comentar lo encontrado.
- **Mis marcas**: la lista de todo lo que marcaste; un clic te lleva a cada una.
- **Guardar** como en cualquier editor: la primera vez elegís el nombre de la
  copia y después `Ctrl+S` guarda encima. **Copiar archivo** deja el PDF listo
  para pegarlo en el chat con `Ctrl+V` (y antes guarda lo que falte).
- La lista de PDFs abre en **la última carpeta que usaste**, y cada PDF, en **la
  página donde lo dejaste**.
- Si se corta la luz, al reabrir el PDF te ofrece **recuperar las marcas** sin guardar.
- Abre PDFs **con contraseña** (te la pide; la copia con tus marcas sale sin ella).
- Interfaz en **español e inglés** (botón *English / Español*); la primera vez,
  en el idioma de tu Windows.

### Atajos principales

| Acción | Atajo |
|---|---|
| Seleccionar / Dibujar / Texto / Resaltar / Borrar (la letra subrayada del botón) | `S` / `D` / `T` / `R` / `B` |
| Leer (desplazarse) | rueda del mouse |
| Arrastrar la hoja | apretar la ruedita y mover |
| Elegir por área | clic derecho y arrastrar |
| Menú de lo que hay debajo | clic derecho |
| Zoom hacia el mouse | `Ctrl` + rueda |
| Hoja entera / tamaño real / ancho | `Ctrl+0` / `Ctrl+1` / `Ctrl+2` |
| Buscar | `Ctrl+F`, `Enter` o `F3` para el siguiente |
| Mis marcas (la lista; flechas y `Enter` para ir) | `Ctrl+L` |
| Nota sin mouse, en el medio de la hoja | `T` y `Enter` |
| Deshacer / Rehacer | `Ctrl+Z` / `Ctrl+Y` |
| Copiar / cortar / pegar marcas | `Ctrl+C` / `Ctrl+X` / `Ctrl+V` |
| Elegir todas las marcas | `Ctrl+A` |
| Editar la nota elegida | doble clic o `Enter` |
| Mover lo elegido | flechas (`Shift` para más) |
| Borrar lo elegido | `Supr` |
| Guardar / Guardar como… | `Ctrl+S` / `Ctrl+Shift+S` |
| Abrir otro PDF / volver a la lista | `Ctrl+O` / `Ctrl+W` |
| Ayuda (pasos y atajos) | `F1` |

Pasando el mouse por cualquier botón aparece qué hace y su atajo.

### Descargar y usar

No hay que instalar nada. Funciona en **Windows de 64 bits** (10 u 11).

1. Bajá **[LectorPDF.exe](https://github.com/Plufit0/Lector-PDF/releases/latest/download/LectorPDF.exe)**
   (o entrá a **Releases**, a la derecha de esta página, y en la última versión
   tocá `LectorPDF.exe`).
2. Hacé doble clic en el archivo bajado. Si querés, movelo antes a donde te
   quede cómodo (el escritorio, una carpeta tuya).

La primera vez Windows puede mostrar un cartel azul que dice «Windows protegió
su PC»: tocá **Más información** y después **Ejecutar de todas formas**. Aparece
porque el programa es nuevo y no está firmado por una empresa, no porque tenga
algo malo.

<details>
<summary>Desde el código (para quien quiera modificarlo)</summary>

Requiere **Python 3.11** con `python -m pip install -r requisitos.txt`. Se abre con
`pythonw lector.pyw`. Para armar el `.exe`: `python -m pip install -r requisitos-exe.txt`
y después `powershell -ExecutionPolicy Bypass -File armar_exe.ps1` (sale en
`dist\`). `instalar.ps1` deja una copia en `C:\Program Files\Mios\LectorPDF`
con acceso directo en el escritorio.

</details>

### Cómo lee la IA una devolución

Sola, con el PDF: la hoja-guía del principio está escrita como texto común, así
que la lee cualquier IA de chat (y cualquier persona). Dice, por ejemplo, "Marca 3:
raya que cruza por el medio la palabra *Casa* (parece un tachado)" o "Marca 4: nota
atada a la palabra *Negro*". Se arma sola al guardar, con cuentas sobre la posición
de cada marca: no usa ninguna IA ni internet. Sirve también con PDFs escaneados
o hechos de fotos: el programa lee solo el texto de la imagen.

Opcional, para un agente que puede ejecutar comandos en tu PC (con el código y
Python):

```
python leer_devolucion.py "archivo-devolucion.pdf"
```

Devuelve el texto original limpio, cada marca con su nombre y la frase sobre la
que cae, y una imagen de cada página marcada (para ver si un trazo es un
círculo, un tachado o una flecha).

Si un gesto no queda claro, la hoja-guía no adivina: dice que está "dibujado
encima de" y nombra el texto. Con una tilde o una X en una casilla, dice qué
opción está a su misma altura.

### Cómo se guardan las marcas

Como **anotaciones PDF estándar**, no como píxeles pegados a la hoja: por eso se
ven en cualquier otro lector de PDF, el texto del documento sigue intacto y las
marcas se pueden seguir editando después. El PDF original nunca se modifica:
la primera vez se guarda una copia nueva (`-devolucion`, numerada; en inglés
`-feedback`) y después se actualiza esa misma copia. Al reabrirla, el programa
saca la hoja-guía y los números, y los vuelve a hacer al guardar.

### Archivos

| Archivo | Qué es |
|---|---|
| `lector.pyw` | el programa: lista de PDFs, visor y herramientas |
| `anotaciones.py` | guardar y leer las marcas dentro del PDF |
| `guia.py` | la hoja-guía y los números que hacen que la devolución se explique sola |
| `ocr.py` + `tessdata/` | lee el texto de las hojas escaneadas (español e inglés) |
| `leer_devolucion.py` | el lector de devoluciones que corre el agente |
| `idiomas.py` | todos los textos de la interfaz, en español e inglés |
| `ayuda.py` | la ayuda del botón `?` (F1): pasos y atajos |
| `estilo.py` | colores, botones e iconos |
| `ayudante.py` | el trabajo pesado (dibujar la hoja, leer fotos, buscar, guardar) en un proceso aparte, para que la ventana no se trabe |
| `memoria.py` | página donde quedó cada PDF y borrador de las marcas sin guardar |
| `errores.py` | registro de errores de la sesión |
| `mano.cur` | el cursor de mano para arrastrar la hoja |
| `autotest.py` | pruebas automáticas: `python autotest.py` (en Linux: `xvfb-run python3 autotest.py`) |
| `prueba_marcas.py` | marcas al azar sobre hojas con opciones: mide si la hoja-guía nombra la correcta |
| `requisitos.txt` + `requisitos-exe.txt` | las versiones con las que anda y con las que se arma el `.exe` |
| `instalar.ps1` | copia el programa a Program Files (desde el código) |
| `armar_exe.ps1` + `LectorPDF.spec` | arman `LectorPDF.exe` |

Nada se escribe junto al programa: el registro de errores, el idioma elegido, la
última carpeta, la página de cada PDF y el borrador de marcas sin guardar van a
`%LOCALAPPDATA%\LectorPDF`, y no salen de tu PC.

---

## 🇺🇸 English

<p align="center">
  <img src="docs/banner-en.png" alt="Lector PDF" width="820">
</p>

> 💻 For **64-bit Windows** (10 or 11). **It does not use the internet: nothing leaves your PC.**

**Lector PDF** opens any PDF, lets you mark it up with drawings and notes, and
saves it so that a conversational agent (an AI assistant) understands exactly
what you marked and on which part of the text.

The feedback explains itself: the saved PDF starts with a **guide page** that
tells the AI what the file is and describes each mark (what it is and which text
it falls on), and every mark carries its number next to it. Upload it to any AI
chat and that's it: no separate message to copy.

> 🔒 **Your original PDF is never modified.** Marks are always saved to a new
> copy (`document-feedback.pdf`), so you can mark it up without worry.

<p align="center"><img src="docs/captura-en.png" alt="Lector PDF in English" width="900"></p>

### What you can do

- **Draw** freehand, **write notes** and **highlight** text on top of the PDF.
- **Tie** a note or a drawing to a specific sentence, so there is no doubt
  about what it refers to.
- **Move, copy, recolor, rename, merge and delete** marks. Notes fit their text
  by themselves; their handles change the box size and the panel, the text size.
- **Hide your marks** for a moment to read the clean document.
- **Find** text in the document, scanned pages included and ignoring accents, and
  comment on what you found.
- **My marks**: the list of everything you marked; one click takes you to each one.
- **Save** like in any editor: the first time you choose the copy's name, and
  then `Ctrl+S` saves over it. **Copy file** gets the PDF ready to paste in the
  chat with `Ctrl+V` (saving first whatever is missing).
- The PDF list opens in **the last folder you used**, and each PDF on **the page
  where you left off**.
- If the power goes out, reopening the PDF offers to **recover unsaved marks**.
- Opens **password-protected** PDFs (it asks; the marked copy is saved without it).
- Interface in **Spanish and English** (*English / Español* button); the first
  time, it follows your Windows language.

### Main shortcuts

| Action | Shortcut |
|---|---|
| Select / Draw / Text / Highlight / Erase (the underlined letter on the button) | `S` / `D` / `T` / `H` / `E` |
| Read (scroll) | mouse wheel |
| Drag the sheet | press the wheel and move |
| Select by area | right-click and drag |
| Menu for what is under the mouse | right-click |
| Zoom toward the mouse | `Ctrl` + wheel |
| Whole page / actual size / width | `Ctrl+0` / `Ctrl+1` / `Ctrl+2` |
| Find | `Ctrl+F`, `Enter` or `F3` for the next one |
| My marks (the list; arrows and `Enter` to go) | `Ctrl+L` |
| Note without a mouse, in the middle of the page | `T` then `Enter` |
| Undo / Redo | `Ctrl+Z` / `Ctrl+Y` |
| Copy / cut / paste marks | `Ctrl+C` / `Ctrl+X` / `Ctrl+V` |
| Select all marks | `Ctrl+A` |
| Edit the selected note | double-click or `Enter` |
| Nudge the selection | arrows (`Shift` for more) |
| Delete the selection | `Del` |
| Save / Save as… | `Ctrl+S` / `Ctrl+Shift+S` |
| Open another PDF / back to the list | `Ctrl+O` / `Ctrl+W` |
| Help (steps and shortcuts) | `F1` |

Hovering over any button shows what it does and its shortcut.

### Download and use

Nothing to install. Runs on **64-bit Windows** (10 or 11).

1. Download **[LectorPDF.exe](https://github.com/Plufit0/Lector-PDF/releases/latest/download/LectorPDF.exe)**
   (or open **Releases**, on the right of this page, and click `LectorPDF.exe`
   in the latest version).
2. Double-click the downloaded file. You can move it first to wherever suits
   you (the desktop, one of your folders).

The first time, Windows may show a blue box saying "Windows protected your PC":
click **More info** and then **Run anyway**. It shows up because the program is
new and not signed by a company, not because there is anything wrong with it.

<details>
<summary>From the source code (for anyone who wants to modify it)</summary>

Requires **Python 3.11** with `python -m pip install -r requisitos.txt`. Run it with
`pythonw lector.pyw`. To build the `.exe`: `python -m pip install -r requisitos-exe.txt`
and then `powershell -ExecutionPolicy Bypass -File armar_exe.ps1` (it lands in
`dist\`). `instalar.ps1` puts a copy in `C:\Program Files\Mios\LectorPDF` with a
desktop shortcut.

</details>

### How an AI reads a returned file

On its own, from the PDF: the guide page at the start is written as plain text,
so any chat AI (and any person) can read it. It says, for example, "Mark 3: a line
through the middle of the word *Casa* (looks like a strikethrough)" or "Mark 4:
note tied to the word *Negro*". It is built when saving, from the position of
each mark: no AI and no internet involved. It also works with scanned PDFs or
PDFs made of photos: the program reads the text in the image by itself.

Optional, for an agent that can run commands on your PC (with the source code
and Python):

```
python leer_devolucion.py "file-feedback.pdf"
```

It returns the clean original text, each mark with its name and the sentence it
falls on, and an image of every marked page (to see whether a stroke is a
circle, a strikethrough or an arrow).

When a gesture is not clear, the guide page does not guess: it says the mark is
"drawn on top of" and names the text. For a tick or an X in a checkbox, it says
which option is at the same height.

### How marks are stored

As **standard PDF annotations**, not pixels burned onto the page: that is why
they show up in any other PDF reader, the document's text stays intact, and the
marks can still be edited later. The original PDF is never modified: the first
time a new copy is saved (`-feedback`, numbered; `-devolucion` in Spanish), and
after that the same copy is updated. When it is reopened, the program removes
the guide page and the numbers, and rebuilds them when saving.

### Files

| File | What it is |
|---|---|
| `lector.pyw` | the program: PDF list, viewer and tools |
| `anotaciones.py` | saving and reading marks inside the PDF |
| `guia.py` | the guide page and numbers that make the returned file self-explanatory |
| `ocr.py` + `tessdata/` | reads the text of scanned pages (Spanish and English) |
| `leer_devolucion.py` | the returned-file reader the agent runs |
| `idiomas.py` | every interface text, in Spanish and English |
| `ayuda.py` | the help behind the `?` button (F1): steps and shortcuts |
| `estilo.py` | colors, buttons and icons |
| `ayudante.py` | the heavy work (drawing pages, reading scans, searching, saving) in a separate process, so the window never freezes |
| `memoria.py` | last page of each PDF and draft of the unsaved marks |
| `errores.py` | session error log |
| `mano.cur` | the hand cursor for dragging the sheet |
| `autotest.py` | automated tests: `python autotest.py` (on Linux: `xvfb-run python3 autotest.py`) |
| `prueba_marcas.py` | random marks on sheets with options: measures whether the guide page names the right one |
| `requisitos.txt` + `requisitos-exe.txt` | the versions it runs on and those used to build the `.exe` |
| `instalar.ps1` | copies the program to Program Files (from source) |
| `armar_exe.ps1` + `LectorPDF.spec` | build `LectorPDF.exe` |

Nothing is written next to the program: the error log, the chosen language, the
last folder, the last page of each PDF and the draft of unsaved marks go to
`%LOCALAPPDATA%\LectorPDF`, and never leave your PC.
