#!/usr/bin/env python3
"""
Genera el README del perfil y sus imágenes (assets/) con el diseño de robertcanoe.dev.

    pip install uharfbuzz fonttools brotli pillow
    python3 scripts/generar.py ../mi-portfolio
    python3 scripts/generar.py --actividad onest-latin-wght-normal.woff2   # solo la tarjeta de actividad

El argumento es la carpeta del portfolio con `pnpm install` hecho: de ahí salen la
tipografía (Onest) y las portadas de los proyectos. Las cifras de la tarjeta de actividad salen
de datos/actividad.json, que se actualiza con scripts/actividad.py.

Para cambiar un texto, edita "Contenido" aquí abajo y vuelve a ejecutarlo. No edites
README.md a mano: se sobrescribe.

GitHub no admite CSS en un README, así que cada bloque es una imagen SVG:
  - Las letras son trazos, no texto: se ven igual en cualquier dispositivo. El texto
    de verdad va en el `alt`, para lectores de pantalla y buscadores.
  - Cada SVG ocupa el ancho disponible y tiene un alto fijo. Lleva dentro varias
    composiciones y muestra una según su propio ancho (@media): en el móvil el texto
    se reparte en más líneas en vez de encogerse.
  - Hay versión clara y oscura; el README elige con <picture>.
"""

import base64
import io
import json
import sys
from functools import cache
from html import escape
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont
from PIL import Image

# ──────────────────────────────── Contenido ────────────────────────────────

WEB = "https://robertcanoe.dev"
GITHUB = "https://github.com/robertcanoe"

NOMBRE = "Roberto Cano Estévez"
PUESTO = "Ingeniero de Sistemas SCADA"
ESTADO = "Actualmente en Indra Group"
RESUMEN = (  # lo que va entre ** sale en negrita
    "Integro sistemas industriales con **SCADA, OPC UA y PLC** y, fuera del trabajo, "
    "construyo aplicaciones web con React, Astro y TypeScript."
)

BOTONES = [  # archivo, texto, icono, estilo, enlace
    ("contacto", "Contáctame", "correo", "lleno", "mailto:rcanoestevez@proton.me"),
    ("cv", "Ver CV", "cv", "borde", f"{WEB}/assets/docs/CV-RobertoCanoEstevez.pdf"),
    ("linkedin", "LinkedIn", "linkedin", "plano", "https://www.linkedin.com/in/robertocanoe/"),
    ("portfolio", "Portfolio", "portfolio", "plano", WEB),
]

ACTUAL = {
    "fechas": "Junio 2026 - Actualidad",
    "puesto": "Ingeniero de Sistemas SCADA",
    "lugar": "Indra Group",
    "puntos": [
        "Puesta en marcha y comisionado de líneas de producción.",
        "Interfaces HMI y sistemas SCADA con WinCC Unified.",
        "Pasarelas OT/IT por OPC UA y S7 Plus, e integración con MES.",
        "Pruebas de campo y diagnóstico de comunicaciones industriales.",
    ],
}

ANTES = [  # fechas, puesto, lugar
    ("Enero 2026 - Mayo 2026", "Desarrollador de Software OT", "Prácticas en Deuser Indra Group"),
    ("Enero 2025 - Marzo 2025", "Desarrollador de Software", "Prácticas en Deuser a Minsait Business"),
    ("Septiembre 2024 - Junio 2026", "Técnico Superior en Desarrollo de Aplicaciones Web (DAW)", "IES Gran Capitán"),
]

# Como en el portfolio: el primero sale a todo el ancho y el resto en dos columnas; si el último se
# queda solo en su fila, también va a todo el ancho.
#   archivo    nombre de su portada en el portfolio: img_<archivo>-light.webp y -dark.webp
#   texto      en las columnas (dos líneas) y en el móvil (tres); si no cabe, el script avisa
#   largo      en las tarjetas anchas, en el escritorio (opcional)
#   etiquetas  las que no caben se omiten
#   boton      si la tarjeta abre algo publicado y no el repositorio (opcional)
PROYECTOS = [
    {
        "archivo": "dock",
        "titulo": "Dock",
        "enlace": f"{GITHUB}/Dock",
        "texto": "App para iPhone: la batería de tus dispositivos y el control de luces, aires y timbre.",
        "largo": "App para iPhone que reúne la batería y las actualizaciones de tus dispositivos y el control de "
        "las luces, los aires y el timbre de casa. Hecha en SwiftUI, sin cuentas, sin anuncios y sin dependencias.",
        "etiquetas": ["Swift", "SwiftUI", "iOS", "Bluetooth"],
    },
    {
        "archivo": "factudesk",
        "titulo": "FactuDesk",
        "enlace": f"{GITHUB}/FactuDesk",
        "texto": "Facturación de escritorio para un autónomo, con registro VERI*FACTU y app de Android.",
        "etiquetas": ["C#", ".NET", "Avalonia", "SQLite", "Kotlin"],
    },
    {
        "archivo": "obd-carscan",
        "titulo": "OBD CarScan",
        "enlace": f"{GITHUB}/obd-carscan",
        "texto": "Diagnóstico para mi coche, un BMW 320d E90: averías explicadas y datos del motor en vivo.",
        "etiquetas": ["C#", ".NET", "React", "TypeScript"],
    },
    {
        "archivo": "museo-etnologico",
        "titulo": "Museo Etnológico",
        "enlace": "https://museoetnologico.es",
        "boton": "Ver web",
        "texto": "Web oficial del museo de Almodóvar del Río, en producción con dominio propio.",
        "etiquetas": ["Next.js", "React", "TypeScript", "Tailwind CSS"],
    },
    {
        "archivo": "escape-terminal",
        "titulo": "Escape Terminal",
        "enlace": "https://robertcanoe.github.io/escape-terminal/",
        "boton": "Jugar",
        "texto": "Escape room en el navegador para aprender Linux: ocho misiones con comandos de verdad.",
        "etiquetas": ["JavaScript", "HTML", "CSS"],
    },
    {
        "archivo": "brewscada",
        "titulo": "BrewScada",
        "enlace": f"{GITHUB}/BrewScada",
        "texto": "Simulador de una planta cervecera para Windows, al estilo de una sala de control.",
        "largo": "Simulador de una planta cervecera para Windows, al estilo de una sala de control: sigue cada lote "
        "desde la malta hasta la botella, lleva la cuenta de las materias primas y guarda el registro de "
        "producción en MongoDB.",
        "etiquetas": ["C#", ".NET", "WinForms", "MongoDB"],
    },
]

CIERRE = (  # Markdown
    f"Código del [Museo Etnológico]({GITHUB}/museo-etnologico-web) y de [Escape Terminal]({GITHUB}/escape-terminal)."
)

# ───────────────────────────────── Diseño ──────────────────────────────────
# Los colores del portfolio: escala slate, un azul y el verde de estado (Tailwind).

VERDE = "#22c55e"
TEMAS = {
    "dark": dict(
        titulo="#fff", texto="#cbd5e1", suave="#94a3b8", medio="#cbd5e1", acento="#60a5fa",
        lleno="#2563eb", borde="rgb(255 255 255/.05)", borde_linea="rgb(255 255 255/.15)", plano="#cbd5e1",
        estado="rgb(255 255 255/.05)", estado_linea="rgb(255 255 255/.1)", estado_texto="#e2e8f0",
        actual="rgb(20 83 45/.3)", actual_linea="#166534", actual_texto="#86efac",
        linea="#1e293b", punto="#475569", halo="rgb(96 165 250/.2)",
        tarjeta="#0f172a", tarjeta_linea="#1e293b", panel="#182234", marco="rgb(255 255 255/.1)", sombra="",
        etiqueta="#1e293b", etiqueta_texto="#cbd5e1", rejilla="rgb(255 255 255/.07)",
    ),
    "light": dict(
        titulo="#0f172a", texto="#475569", suave="#475569", medio="#334155", acento="#1d4ed8",
        lleno="#1d4ed8", borde="#fff", borde_linea="#cbd5e1", plano="#334155",
        estado="#fff", estado_linea="#e2e8f0", estado_texto="#334155",
        actual="#f0fdf4", actual_linea="#86efac", actual_texto="#166534",
        linea="#e2e8f0", punto="#cbd5e1", halo="rgb(29 78 216/.15)",
        tarjeta="#fff", tarjeta_linea="#e2e8f0", panel="#f1f5f9", marco="rgb(15 23 42/.1)", sombra="rgb(0 0 0/.05)",
        etiqueta="#f1f5f9", etiqueta_texto="#334155", rejilla="rgb(15 23 42/.07)",
    ),
}

TRAZO = 'fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="2"'
ICONOS = {  # 24×24, los del portfolio
    "correo": f'<path {TRAZO} d="M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2"/><path {TRAZO} d="m22 6-10 7L2 6"/>',
    "cv": f'<path {TRAZO} d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path {TRAZO} d="M14 2v6h6m-4 5H8m8 4H8m2-8H8"/>',
    "linkedin": '<path fill="currentColor" d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433a2.06 2.06 0 0 1-2.063-2.065 2.064 2.064 0 1 1 2.063 2.065m1.782 13.019H3.555V9h3.564zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0z"/>',
    "portfolio": f'<path {TRAZO} d="m8 5-7 7 7 7M16 5l7 7-7 7"/>',
    "externo": f'<path {TRAZO} d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14"/>',
}

LENGUAJES = {  # los colores que usa GitHub
    "C#": "#178600", "Python": "#3572A5", "TypeScript": "#3178c6", "JavaScript": "#f1e05a",
    "Swift": "#F05138", "Kotlin": "#A97BFF", "Java": "#b07219", "C++": "#f34b7d",
    "HTML": "#e34c26", "CSS": "#663399", "Astro": "#ff5a03", "PHP": "#4F5D95", "Shell": "#89e051",
    "Vue": "#41b883", "Go": "#00ADD8", "Rust": "#dea584", "Dart": "#00B4AB", "SCSS": "#c6538c",
}

# Movimiento: los mismos tiempos del portfolio. Sin animaciones, o con movimiento reducido,
# todo se ve desde el principio.
MOVIMIENTO = "@media(prefers-reduced-motion:no-preference){%s}"
LATIDO = ".v{animation:l 2s cubic-bezier(.4,0,.6,1) infinite}@keyframes l{50%{opacity:.5}}"
ESCRITURA_NOMBRE, ESCRITURA_PUESTO = (200, 35), (900, 20)  # inicio y ms por letra

desbordes = []  # textos que no caben: si hay alguno, no se escribe nada


# ──────────────────────────── Texto como trazos ────────────────────────────


class Fuente:
    def __init__(self, woff2):
        ttf = TTFont(woff2)
        ttf.flavor = None
        datos = io.BytesIO()
        ttf.save(datos)
        self.cara = hb.Face(datos.getvalue())
        self.pesos, self.compuestos = {}, {}

    def peso(self, peso):
        if peso not in self.pesos:
            self.pesos[peso] = hb.Font(self.cara)
            self.pesos[peso].set_variations({"wght": peso})
        return self.pesos[peso]

    def componer(self, texto, peso, tracking=0):
        """Glifos, [(glifo, x, número de letra)], y ancho total, en milésimas del tamaño de letra."""
        clave = texto, peso, tracking
        if clave not in self.compuestos:
            fuente, glifos, x, inicio = self.peso(peso), [], 0, 0
            espacio = fuente.get_glyph_h_advance(fuente.get_nominal_glyph(ord(" "))) + tracking
            # Palabra a palabra: el kerning de Onest entre el espacio y la W casi las junta.
            for i, palabra in enumerate(texto.split(" ")):
                x += espacio if i else 0
                if palabra:
                    buf = hb.Buffer()
                    buf.add_str(palabra)
                    buf.guess_segment_properties()
                    hb.shape(fuente, buf)
                    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
                        glifos.append((info.codepoint, x + pos.x_offset, inicio + info.cluster))
                        x += pos.x_advance + tracking
                inicio += len(palabra) + 1
            self.compuestos[clave] = glifos, x
        return self.compuestos[clave]

    def ancho(self, texto, tam, peso, tracking=0):
        return self.componer(texto, peso, tracking)[1] * tam / 1000

    def trazo(self, glifo, peso):
        pluma = SVGPathPen(None, ntos=lambda v: str(round(v)))
        self.peso(peso).draw_glyph_with_pen(glifo, pluma)
        return pluma.getCommands()

    def lineas(self, texto, ancho, tam, peso):
        """Parte un texto (con **negritas**) en líneas de tramos [x, texto, peso].

        Usa las líneas justas y, entre los repartos posibles, elige el que deja los finales más
        parejos, sin una palabra suelta en la última línea ni una "y" o una "e" colgando."""
        palabras = []
        for i, trozo in enumerate(texto.split("**")):
            palabras += [(p, 600 if i % 2 else peso) for p in trozo.split(" ") if p]

        def montar(desde, hasta):
            tramos, x = [], 0
            for palabra, p in palabras[desde:hasta]:
                if tramos:
                    x += self.ancho(" ", tam, p)
                if tramos and tramos[-1][2] == p:
                    tramos[-1][1] += f" {palabra}"
                else:
                    tramos.append([x, palabra, p])
                x += self.ancho(palabra, tam, p)
            return tramos, x

        @cache
        def mejor(desde):
            """(número de líneas, coste, líneas) del texto que empieza en la palabra `desde`."""
            opciones = []
            for hasta in range(desde + 1, len(palabras) + 1):
                tramos, w = montar(desde, hasta)
                if w > ancho and hasta > desde + 1:
                    break
                if hasta == len(palabras):
                    opciones.append((1, (3 * max(0, 0.35 * ancho - w)) ** 2 if desde else 0, [tramos]))
                else:
                    n, coste, resto = mejor(hasta)
                    colgando = (0.3 * ancho) ** 2 if len(palabras[hasta - 1][0]) == 1 else 0
                    opciones.append((n + 1, coste + colgando + (ancho - w) ** 2, [tramos, *resto]))
            return min(opciones, key=lambda o: o[:2])

        return mejor(0)[2]


class Lienzo:
    """Un SVG. Sin `ancho` es fluido: ocupa lo que le den, con el alto fijo."""

    def __init__(self, fuente, tema, alto, ancho=None):
        self.f, self.t, self.alto, self.ancho = fuente, tema, alto, ancho
        self.glifos, self.defs, self.css, self.cuerpo = {}, [], [], []
        self.limite = ancho

    def glifo(self, glifo, peso):
        if (glifo, peso) not in self.glifos:
            self.glifos[glifo, peso] = f"g{len(self.glifos)}", self.f.trazo(glifo, peso)
        return self.glifos[glifo, peso][0]

    def texto(self, x, y, interlineado, texto, tam, peso, color, tracking=0, escritura=None, extra=""):
        """Una línea de texto, colocada como en CSS: `y` es el borde superior de la línea."""
        fin = x + self.f.ancho(texto, tam, peso, tracking)
        if fin > self.limite:
            desbordes.append(f"«{texto}» llega a {fin:.0f} px de ancho y hay {self.limite}")
        letras = []
        for glifo, gx, i in self.f.componer(texto, peso, tracking)[0]:
            retardo = f' style="animation-delay:{escritura[0] + escritura[1] * i}ms"' if escritura else ""
            letras.append(f'<use href="#{self.glifo(glifo, peso)}" x="{round(gx)}"{retardo}/>')
        base, escala = y + interlineado / 2 + 0.3325 * tam, f"{tam / 1000:g}"
        return f'<g fill="{color}" transform="translate({x:g} {base:g})scale({escala} -{escala})">{"".join(letras)}{extra}</g>'

    def parrafo(self, x, y, ancho, interlineado, texto, tam, peso, color, fuerte=None):
        """Devuelve (svg, alto)."""
        lineas = self.f.lineas(texto, ancho, tam, peso)
        svg = "".join(
            self.texto(x + dx, y + n * interlineado, interlineado, tramo, tam, p, color if p == peso else fuerte)
            for n, linea in enumerate(lineas)
            for dx, tramo, p in linea
        )
        return svg, len(lineas) * interlineado

    def caja(self, x, y, w, h, radio, relleno, linea=None):
        """Rectángulo redondeado, con el borde de 1 px por dentro como en CSS. `w` admite "100%"."""
        b = 1 if linea else 0
        medida = f'style="width:calc({w} - {b}px)"' if isinstance(w, str) else f'width="{w - b:g}"'
        borde = f' stroke="{linea}"' if linea else ""
        return f'<rect x="{x + b / 2:g}" y="{y + b / 2:g}" {medida} height="{h - b:g}" rx="{radio - b / 2:g}" fill="{relleno}"{borde}/>'

    def icono(self, nombre, x, y, tam, color):
        return f'<g color="{color}" transform="translate({x:g} {y:g})scale({tam / 24:g})">{ICONOS[nombre]}</g>'

    def composiciones(self, minimos, dibujar):
        """Una composición por cada ancho mínimo (de mayor a menor). Se ve solo la que toca."""
        clases = [f"a{i}" for i in range(len(minimos) + 1)]
        self.css.append(",".join(f".{c}" for c in clases[1:]) + "{display:none}")
        dibujos = []
        for minimo in minimos:
            self.limite = minimo
            dibujos.append(dibujar(minimo))
        self.cuerpo += [f'<g class="{clase}">{dibujo}</g>' for clase, dibujo in zip(clases, dibujos)]
        # En pantallas de 320 px no se llega al ancho menor: esa composición se encoge entera, como una foto.
        self.cuerpo.append(
            f'<svg class="{clases[-1]}" width="100%" height="100%" viewBox="0 0 {minimos[-1]} {self.alto}" '
            f'preserveAspectRatio="xMinYMin meet">{dibujos[-1]}</svg>'
        )
        for i, minimo in enumerate(minimos):
            self.css.append(f"@media(max-width:{minimo - 0.02:g}px){{.{clases[i]}{{display:none}}.{clases[i + 1]}{{display:inline}}}}")

    def svg(self, titulo):
        w, h = self.ancho, self.alto
        medidas = f'width="{w}" height="{h}" viewBox="0 0 {w} {h}"' if w else f'width="100%" height="{h}"'
        css = f'<style>{"".join(self.css)}</style>' if self.css else ""
        glifos = "".join(f'<path id="{i}" d="{d}"/>' for i, d in self.glifos.values())
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" {medidas} role="img"><title>{escape(titulo)}</title>{css}'
            f'<defs>{"".join(self.defs)}{glifos}</defs>{"".join(self.cuerpo)}</svg>\n'
        )


# ───────────────────────────────── Bloques ─────────────────────────────────

ANCHOS = [404, 372, 340, 306, 278]  # una columna del escritorio y cuatro anchos de móvil


def comprobar(bloque, minimo, ocupa, tope):
    if ocupa > tope:
        desbordes.append(f"{bloque}, con {minimo} px de ancho, ocupa {ocupa:g} px de alto y hay {tope}")


def cabecera(f, t):
    alto = 252
    lz = Lienzo(f, t, alto)

    # La rejilla de fondo del portfolio, que aquí se desvanece hacia el texto y hacia abajo.
    lz.defs.append(
        '<pattern id="q" x="-20" y="-20" width="40" height="40" patternUnits="userSpaceOnUse">'
        f'<path d="M0 .5h40M.5 0v40" stroke="{t["rejilla"]}"/></pattern>'
        '<radialGradient id="b" cx=".72" cy="0" r=".9" gradientTransform="translate(.72 0)scale(.72 1)translate(-.72 0)">'
        '<stop stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>'
        '<mask id="k"><rect width="100%" height="100%" fill="url(#b)"/></mask>'
    )
    lz.cuerpo.append('<rect width="100%" height="100%" fill="url(#q)" mask="url(#k)"/>')

    # Se escribe el nombre con su cursor, luego el puesto, y el resto aparece.
    inicio, paso = ESCRITURA_NOMBRE
    letras = len(NOMBRE)
    topes = [round(f.componer(NOMBRE[: i + 1], 700, -25)[1]) for i in range(letras)]
    avance = "".join(f"{100 * i / letras:g}%{{transform:translateX({x}px)}}" for i, x in enumerate([*topes, topes[-1]]))
    lz.css.append(".c{opacity:0}" + MOVIMIENTO % (
        ".n use{animation:v 1ms both}@keyframes v{0%{opacity:0}}"
        ".e{animation:f .6s cubic-bezier(.33,1,.68,1) both}@keyframes f{0%{opacity:0;transform:translateY(20px)}}"
        f".c{{animation:m {paso * letras}ms step-end {inicio}ms forwards,o 2.8s}}@keyframes m{{{avance}}}"
        "@keyframes o{0%,49.9%,68%,85%{opacity:1}50%,67.9%,to{opacity:0}}" + LATIDO
    ))
    cursor = f'<g class="c"><use href="#{lz.glifo(f.componer("|", 300)[0][0][0], 300)}"/></g>'

    # ancho mínimo: (y inicial, nombre, puesto, párrafo, ancho del párrafo, huecos); textos en (tamaño, interlineado)
    medidas = {
        700: (28, (48, 48), (24, 32), (18, 28), 640, (12, 16, 20)),
        480: (18, (40, 44), (22, 30), (16, 26), 460, (8, 14, 18)),
        340: (6, (32, 38), (20, 28), (16, 26), 338, (6, 14, 16)),
        306: (6, (30, 36), (20, 28), (16, 26), 306, (6, 14, 16)),
        278: (6, (27, 32), (18, 26), (15, 25), 278, (6, 14, 16)),
    }

    def dibujar(minimo):
        y, nombre, puesto, parrafo, ancho, huecos = medidas[minimo]
        o = [f'<g class="n">{lz.texto(0, y, nombre[1], NOMBRE, nombre[0], 700, t["titulo"], -25, ESCRITURA_NOMBRE, cursor)}']
        y += nombre[1] + huecos[0]
        o.append(f'{lz.texto(0, y, puesto[1], PUESTO, puesto[0], 600, t["acento"], 0, ESCRITURA_PUESTO)}</g>')
        y += puesto[1] + huecos[1]
        o.append(
            f'<g class="e" style="animation-delay:.4s">{lz.caja(0, y, 42 + f.ancho(ESTADO, 14, 500), 30, 6, t["estado"], t["estado_linea"])}'
            f'<circle class="v" cx="17" cy="{y + 15}" r="4" fill="{VERDE}"/>{lz.texto(29, y, 30, ESTADO, 14, 500, t["estado_texto"])}</g>'
        )
        y += 30 + huecos[2]
        resumen, h = lz.parrafo(0, y, ancho, parrafo[1], RESUMEN, parrafo[0], 400, t["texto"], t["titulo"])
        comprobar("cabecera", minimo, y + h, alto)
        return "".join(o) + f'<g class="e" style="animation-delay:.5s">{resumen}</g>'

    lz.composiciones(list(medidas), dibujar)
    return lz.svg(f"{NOMBRE}, {PUESTO}")


def boton(f, t, texto, icono, estilo):
    margen = {"lleno": 16, "borde": 17, "plano": 12}[estilo]
    color = {"lleno": "#fff", "borde": t["titulo"], "plano": t["plano"]}[estilo]
    w = round(margen * 2 + 28 + f.ancho(texto, 16, 500))
    lz = Lienzo(f, t, 44, w)
    if estilo != "plano":
        lz.cuerpo.append(lz.caja(0, 0, w, 44, 6, t[estilo], t["borde_linea"] if estilo == "borde" else None))
    lz.cuerpo.append(lz.icono(icono, margen, 12, 20, color) + lz.texto(margen + 28, 0, 44, texto, 16, 500, color))
    return lz.svg(texto)


def titulo(f, t, texto):
    lz = Lienzo(f, t, 32, round(f.ancho(texto, 24, 700, -25)) + 1)
    lz.cuerpo.append(lz.texto(0, 0, 32, texto, 24, 700, t["titulo"], -25))
    return lz.svg(texto)


# Los dos bloques de experiencia van en paralelo en el escritorio y apilados en el móvil, donde
# la línea del primero enlaza con la del segundo. Por eso tienen el mismo alto.
ALTO_EXPERIENCIA = 326


def experiencia_actual(f, t):
    lz = Lienzo(f, t, ALTO_EXPERIENCIA)
    lz.css.append(MOVIMIENTO % LATIDO)

    def dibujar(minimo):
        x, y = 30, 90
        tam_puesto, tam, interlineado = (18, 16, 24) if minimo > ANCHOS[-1] else (17, 15, 22)
        cx = x + f.ancho(ACTUAL["fechas"], 14, 500) + 12
        o = [
            lz.texto(x, 2, 20, ACTUAL["fechas"], 14, 500, t["suave"]),
            lz.caja(cx, 0, 34 + f.ancho("Actual", 14, 500), 24, 6, t["actual"], t["actual_linea"]),
            f'<circle class="v" cx="{cx + 14:g}" cy="12" r="3" fill="{VERDE}"/>',
            lz.texto(cx + 23, 0, 24, "Actual", 14, 500, t["actual_texto"]),
            lz.texto(x, 28, 28, ACTUAL["puesto"], tam_puesto, 600, t["titulo"]),
            lz.texto(x, 56, 24, ACTUAL["lugar"], 16, 500, t["medio"]),
        ]
        for punto in ACTUAL["puntos"]:
            parrafo, h = lz.parrafo(x + 16, y, minimo - x - 16, interlineado, punto, tam, 400, t["suave"])
            o.append(f'<circle cx="{x + 5}" cy="{y + interlineado / 2:g}" r="2.5" fill="{t["suave"]}"/>{parrafo}')
            y += h + 6
        comprobar("experiencia-actual", minimo, y - 6, ALTO_EXPERIENCIA - 20)
        # Apilados, la línea sigue hasta abajo. Se alarga de más (el SVG la recorta) para que también
        # llegue cuando el bloque se encoge.
        fin = y - 10 if minimo == ANCHOS[0] else ALTO_EXPERIENCIA + 100
        return (
            f'<path d="M7.5 12V{fin}" stroke="{t["linea"]}"/><circle cx="7.5" cy="12" r="7.5" fill="{t["halo"]}"/>'
            f'<circle cx="7.5" cy="12" r="5" fill="{t["acento"]}"/>{"".join(o)}'
        )

    lz.composiciones(ANCHOS, dibujar)
    return lz.svg(f'{ACTUAL["puesto"]} en {ACTUAL["lugar"]}')


def experiencia_antes(f, t):
    lz = Lienzo(f, t, ALTO_EXPERIENCIA)

    def dibujar(minimo):
        x, y, o, puntos = 30, 0, [], []
        for fechas, puesto, lugar in ANTES:
            nombre, h = lz.parrafo(x, y + 24, minimo - x, 24, puesto, 16, 600, t["titulo"])
            sitio, h2 = lz.parrafo(x, y + 24 + h, minimo - x, 24, lugar, 16 if minimo > 306 else 15, 500, t["medio"])
            o += [lz.texto(x, y + 2, 20, fechas, 14, 500, t["suave"]), nombre, sitio]
            puntos.append(f'<circle cx="7.5" cy="{y + 12}" r="5" fill="{t["punto"]}"/>')
            y += 24 + h + h2 + 30
        comprobar("experiencia-antes", minimo, y - 30, ALTO_EXPERIENCIA)
        inicio = 12 if minimo == ANCHOS[0] else 0
        return f'<path d="M7.5 {inicio}V{y - 34}" stroke="{t["linea"]}"/>{"".join(puntos + o)}'

    lz.composiciones(ANCHOS, dibujar)
    return lz.svg("Formación y prácticas")


ALTO_TARJETA, SEPARACION = 360, 20
ANCHO_IZQUIERDA, ANCHO_DERECHA = 420, 404  # la izquierda incluye el hueco entre columnas
ANCHO_TOTAL = ANCHO_IZQUIERDA + 4 + ANCHO_DERECHA  # los 4 son el espacio entre las dos imágenes
EN_HORIZONTAL = 780  # desde este ancho, las anchas llevan la portada al lado del texto


def portada(ruta, ancho=900):
    im = Image.open(ruta).convert("RGB")
    im = im.resize((ancho, round(im.height * ancho / im.width)), Image.LANCZOS)
    datos = io.BytesIO()
    im.save(datos, "WEBP", quality=84, method=6)
    return ancho, im.height, base64.b64encode(datos.getvalue()).decode()


def columna_de(i):
    """La primera va a todo el ancho y el resto en dos columnas; si la última queda sola, también a lo ancho."""
    if i == 0 or (i % 2 and i == len(PROYECTOS) - 1):
        return "ancha"
    return "izquierda" if i % 2 else "derecha"


def tarjeta(f, t, proyecto, foto, columna):
    """`columna`: "ancha", "izquierda" o "derecha"."""
    iw, ih, datos = foto
    radio = 16  # en píxeles de la portada: unos 5 o 6 en pantalla
    H = ALTO_TARJETA
    lz = Lienzo(f, t, H + SEPARACION)
    lz.defs.append(
        f'<clipPath id="r"><rect width="{iw}" height="{ih}" rx="{radio}"/></clipPath>'
        f'<image id="i" width="{iw}" height="{ih}" clip-path="url(#r)" href="data:image/webp;base64,{datos}"/>'
    )

    def foto_en(cx, cy, ancho, alto):
        """La portada entera, sin recortar, centrada en (cx, cy). `cx` admite "50%"."""
        s = min(ancho / iw, alto / ih)
        w, h = iw * s, ih * s
        return (
            f'<svg x="{cx}" overflow="visible"><g transform="translate({-w / 2:.2f} {cy - h / 2:.2f})"><use href="#i" transform="scale({s:.5f})"/>'
            f'<rect x="-.5" y="-.5" width="{w + 1:.2f}" height="{h + 1:.2f}" rx="{radio * s + 0.5:.2f}" fill="none" stroke="{t["marco"]}"/></g></svg>'
        )

    def etiquetas(x, y, ancho):
        o, fin = [], x + ancho
        for etiqueta in proyecto["etiquetas"]:
            w = f.ancho(etiqueta, 14, 500) + 20
            if x + w > fin:
                break
            o.append(lz.caja(x, y, w, 28, 6, t["etiqueta"]) + lz.texto(x + 10, y, 28, etiqueta, 14, 500, t["etiqueta_texto"]))
            x += w + 8
        return "".join(o)

    def fondo(w):
        sombra = lz.caja(0, 1, w, H, 8, t["sombra"]) if t["sombra"] else ""
        return sombra + lz.caja(0, 0, w, H, 8, t["tarjeta"], t["tarjeta_linea"])

    def ancho_boton(margen, tam, icono):
        return 2 * margen + icono + 8 + f.ancho(proyecto["boton"], tam, 500)

    def boton(x, y, alto, margen, tam, icono):
        """El botón azul del portfolio."""
        return (
            lz.caja(x, y, ancho_boton(margen, tam, icono), alto, 6, t["lleno"])
            + lz.icono("externo", x + margen, y + (alto - icono) / 2, icono, "#fff")
            + lz.texto(x + margen + icono + 8, y, alto, proyecto["boton"], tam, 500, "#fff")
        )

    def horizontal():
        """La portada a la izquierda y el texto a la derecha."""
        largo = proyecto.get("largo", proyecto["texto"])
        extra = 20 + 44 if "boton" in proyecto else 0
        _, h = lz.parrafo(24, 0, 356, 26, largo, 16, 400, t["texto"])
        y = round((H - 82 - h - extra) / 2)
        comprobar(proyecto["archivo"], EN_HORIZONTAL, 82 + h + extra, H - 48)
        texto = lz.texto(24, y, 28, proyecto["titulo"], 20, 600, t["titulo"])
        texto += lz.parrafo(24, y + 38, 356, 26, largo, 16, 400, t["texto"])[0] + etiquetas(24, y + 54 + h, 366)
        if extra:
            texto += boton(24, y + 54 + h + 28 + 20, 44, 16, 16, 16)
        return (
            fondo("100%")
            + f'<rect x="1" y="1" style="width:50%" height="{H - 2}" rx="7" fill="{t["panel"]}"/>'
            + f'<svg x="50%" overflow="visible"><rect x="-9" y="1" width="9" height="{H - 2}" fill="{t["panel"]}"/>'
            + f'<rect y="1" width="9" height="{H - 2}" fill="{t["tarjeta"]}"/></svg>'
            + foto_en("25%", H / 2, 370, H - 48)
            + f'<svg x="50%" overflow="visible">{texto}</svg>'
        )

    def pie(margen, ancho, ancho_tarjeta):
        """Etiquetas y, si lo tiene, el botón pegado al borde derecho de la tarjeta."""
        if "boton" not in proyecto:
            return etiquetas(margen, H - 46, ancho)
        w = ancho_boton(10, 14, 14)
        if ancho_tarjeta:
            svg = boton(ancho_tarjeta - margen - w, H - 46, 28, 10, 14, 14)
        else:  # la tarjeta ocupa el 100 %: se mide desde su borde derecho
            svg = f'<svg x="100%" overflow="visible">{boton(-margen - w, H - 46, 28, 10, 14, 14)}</svg>'
        return etiquetas(margen, H - 46, ancho - w - 8) + svg

    def dibujar(minimo):
        if minimo == EN_HORIZONTAL:
            return horizontal()
        en_columna = minimo == ANCHO_IZQUIERDA  # deja libre a su derecha el hueco entre columnas
        w, dentro, centro = (ANCHO_DERECHA, ANCHO_DERECHA - 2, ANCHO_DERECHA / 2) if en_columna else ("100%", "100% - 2px", "50%")
        amplia = minimo >= ANCHO_DERECHA
        panel, margen = (210, 20) if amplia else (186, 16)
        tam, interlineado = (16, 24) if minimo > ANCHOS[-1] else (15, 22)
        ancho = min(minimo, ANCHO_DERECHA) - 2 * margen
        texto, h = lz.parrafo(margen, panel + 44, ancho, interlineado, proyecto["texto"], tam, 400, t["texto"])
        comprobar(proyecto["archivo"], minimo, panel + 44 + h, H - 46 - 10)
        return (
            fondo(w)
            + lz.caja(1, 1, dentro, panel + 8, 7, t["panel"])
            + lz.caja(1, panel + 1, dentro, 10, 0, t["tarjeta"])
            + foto_en(centro, panel / 2 + 1, min(minimo, ANCHO_DERECHA) - 24, panel - 24)
            + lz.texto(margen, panel + 13, 28, proyecto["titulo"], 20, 600, t["titulo"])
            + texto
            + pie(margen, ancho, ANCHO_DERECHA if en_columna else None)
        )

    # Entre móvil y escritorio, las anchas miden lo mismo que las de columna, para que queden alineadas.
    anchos = {"ancha": [EN_HORIZONTAL, ANCHO_IZQUIERDA, *ANCHOS], "izquierda": [ANCHO_IZQUIERDA, *ANCHOS[1:]], "derecha": ANCHOS}
    lz.composiciones(anchos[columna], dibujar)
    return lz.svg(proyecto["titulo"])


ALTO_ACTIVIDAD = 320


def leyenda(f, nombres, ancho):
    """Posición (x, línea) de cada lenguaje de la leyenda al repartirlos en `ancho` píxeles."""
    posiciones, x, linea = [], 0, 0
    for nombre in nombres:
        w = 14 + f.ancho(nombre, 14, 500)
        if x and x + w > ancho:
            x, linea = 0, linea + 1
        posiciones.append((x, linea))
        x += w + 16
    return posiciones


def recortar_lenguajes(f, lenguajes):
    """Si la leyenda no cabe en tres líneas en el móvil más estrecho, junta los últimos en "Otros"."""
    for n in range(len(lenguajes), 0, -1):
        resto = sum(v for _, v in lenguajes[n:])
        lista = lenguajes[:n] + ([["Otros", resto]] if resto else [])
        if leyenda(f, [nombre for nombre, _ in lista], ANCHOS[-1] - 32)[-1][1] < 3:
            return lista
    return []


def actividad(f, t, datos):
    """Una tarjeta ancha con las cifras de GitHub y los lenguajes."""
    H = ALTO_ACTIVIDAD
    lz = Lienzo(f, t, H)
    cifras = [
        (datos["commits"], "commits"),
        (datos["ultimo_anio"], "en el último año"),
        (datos["prs"], "PRs fusionados"),
        (datos["repos"], "repositorios" if datos.get("privados") else "repos públicos"),
    ]
    lenguajes = recortar_lenguajes(f, datos["lenguajes"])
    total = sum(n for _, n in lenguajes)
    fecha = "/".join(reversed(datos["fecha"].split("-")))
    alcance = "Públicos y privados" if datos.get("privados") else "Repositorios públicos"

    def contenido(minimo, w, margen, interior, columnas, y, tam, alto_cifra):
        """Las cifras en `columnas`, una raya, la barra de lenguajes, su leyenda y la fecha."""
        o = [lz.caja(0, 1, w, H, 8, t["sombra"])] if t["sombra"] else []
        o.append(lz.caja(0, 0, w, H, 8, t["tarjeta"], t["tarjeta_linea"]))
        for i, (valor, nombre) in enumerate(cifras):
            x, arriba = margen + (i % columnas) * interior / columnas, y + (i // columnas) * (alto_cifra + 24)
            o.append(lz.texto(x, arriba, alto_cifra, str(valor), tam, 700, t["titulo"], -25))
            o.append(lz.texto(x, arriba + alto_cifra, 20, nombre, 14, 500, t["suave"]))
        y += (len(cifras) // columnas) * (alto_cifra + 24) + 6
        o.append(f'<rect x="{margen}" y="{y}" width="{interior}" height="1" fill="{t["linea"]}"/>')
        y += 14
        o.append(lz.texto(margen, y, 24, "Lenguajes", 16, 600, t["titulo"]))
        y += 28
        recorte = f"barra{len(lz.defs)}"  # en <defs>: dentro de una composición oculta no recortaría
        lz.defs.append(f'<clipPath id="{recorte}"><rect x="{margen}" y="{y}" width="{interior}" height="10" rx="5"/></clipPath>')
        o.append(f'<g clip-path="url(#{recorte})">')
        x = margen
        for nombre, n in lenguajes:
            ancho = interior * n / total
            o.append(f'<rect x="{x:.2f}" y="{y}" width="{max(ancho - 2, 1):.2f}" height="10" fill="{LENGUAJES.get(nombre, t["punto"])}"/>')
            x += ancho
        o.append("</g>")
        y += 20
        for (nombre, _), (dx, linea) in zip(lenguajes, leyenda(f, [n for n, _ in lenguajes], interior)):
            x, arriba = margen + dx, y + 24 * linea
            o.append(f'<circle cx="{x + 4:.2f}" cy="{arriba + 12}" r="4" fill="{LENGUAJES.get(nombre, t["punto"])}"/>')
            o.append(lz.texto(x + 14, arriba, 24, nombre, 14, 500, t["texto"]))
        y = arriba + 32
        o.append(lz.texto(margen, y, 20, f"{alcance} · {fecha}", 14, 400, t["suave"]))
        comprobar("actividad", minimo, y + 20, H - 6)
        return "".join(o)

    def dibujar(minimo):
        if minimo == EN_HORIZONTAL:  # se dibuja a 828 px y se ajusta si hay algo menos
            lz.limite = ANCHO_TOTAL
            dentro = contenido(minimo, ANCHO_TOTAL, 32, ANCHO_TOTAL - 64, 4, 56, 44, 56)
            return f'<svg width="100%" height="{H}" viewBox="0 0 {ANCHO_TOTAL} {H}" preserveAspectRatio="xMinYMin meet">{dentro}</svg>'
        fija = minimo == ANCHO_IZQUIERDA
        margen = 20 if minimo >= ANCHO_DERECHA else 16
        interior = min(minimo, ANCHO_DERECHA) - 2 * margen
        return contenido(minimo, ANCHO_DERECHA if fija else "100%", margen, interior, 2, 16, 30, 38)

    lz.composiciones([EN_HORIZONTAL, ANCHO_IZQUIERDA, *ANCHOS], dibujar)
    return lz.svg("Actividad en GitHub")


# ───────────────────────────────── README ──────────────────────────────────


def readme(datos):
    def imagen(archivo, medidas, alt, enlace):
        # Todo seguido: un espacio dentro del enlace saldría subrayado.
        return (
            f'<a href="{enlace}"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/{archivo}-dark.svg">'
            f'<img src="assets/{archivo}-light.svg" {medidas} alt="{escape(alt)}"></picture></a>'
        )

    puntos = " ".join(ACTUAL["puntos"])
    antes = " ".join(f"{fechas}: {puesto}. {lugar}." for fechas, puesto, lugar in ANTES)
    botones = "&nbsp;\n".join(imagen(f"boton-{archivo}", 'height="44"', texto, enlace) for archivo, texto, _, _, enlace in BOTONES)
    repositorios = f"{GITHUB}?tab=repositories"
    cifras = (
        f"Actividad en GitHub a {'/'.join(reversed(datos['fecha'].split('-')))}: {datos['commits']} commits "
        f"({datos['ultimo_anio']} en el último año), {datos['prs']} pull requests fusionados y "
        f"{datos['repos']} repositorios{' (públicos y privados)' if datos.get('privados') else ' públicos'}. Lenguajes: {', '.join(n for n, _ in datos['lenguajes'])}."
    )
    medida = {"ancha": ANCHO_TOTAL, "izquierda": ANCHO_IZQUIERDA, "derecha": ANCHO_DERECHA}
    proyectos = "\n".join(
        imagen(
            f"proyecto-{p['archivo']}",
            f'width="{medida[columna_de(i)]}" align="top"',
            f"{p['titulo']}. {p.get('largo', p['texto'])} {', '.join(p['etiquetas'])}."
            + (f" {p['boton']}." if "boton" in p else ""),
            p["enlace"],
        )
        for i, p in enumerate(PROYECTOS)
    )
    return f"""<!-- Generado con scripts/generar.py: los textos se cambian allí. -->

{imagen("cabecera", 'width="100%"', f"{NOMBRE}, {PUESTO}. {ESTADO}. {RESUMEN.replace('**', '')}", WEB)}

{botones}

<h3>{imagen("titulo-experiencia", 'height="32"', "Formación y Experiencia", f"{WEB}/#experiencia")}</h3>

{imagen("experiencia-actual", f'width="{ANCHO_IZQUIERDA}" align="top"', f"{ACTUAL['fechas']}: {ACTUAL['puesto']}. {ACTUAL['lugar']}. {puntos}", f"{WEB}/#experiencia")}
{imagen("experiencia-antes", f'width="{ANCHO_DERECHA}" align="top"', antes, f"{WEB}/#experiencia")}

<h3>{imagen("titulo-proyectos", 'height="32"', "Proyectos", f"{WEB}/#proyectos")}</h3>

{proyectos}

{CIERRE}

<h3>{imagen("titulo-actividad", 'height="32"', "Actividad en GitHub", repositorios)}</h3>

{imagen("actividad", f'width="{ANCHO_TOTAL}" align="top"', cifras, repositorios)}
"""


def main():
    argumentos = sys.argv[1:]
    if len(argumentos) == 2 and argumentos[0] == "--actividad":
        portfolio, fuente = None, Path(argumentos[1])
    elif len(argumentos) == 1:
        portfolio = Path(argumentos[0])
        fuente = portfolio / "node_modules/@fontsource-variable/onest/files/onest-latin-wght-normal.woff2"
    else:
        sys.exit(__doc__)
    raiz = Path(__file__).resolve().parent.parent
    f = Fuente(fuente)
    datos = json.loads((raiz / "datos" / "actividad.json").read_text(encoding="utf-8"))

    archivos = {"README.md": readme(datos)}
    for tema, t in TEMAS.items():
        bloques = {
            "titulo-actividad": titulo(f, t, "Actividad en GitHub"),
            "actividad": actividad(f, t, datos),
        }
        if portfolio:  # el resto del perfil
            bloques |= {
                "cabecera": cabecera(f, t),
                "titulo-experiencia": titulo(f, t, "Formación y Experiencia"),
                "titulo-proyectos": titulo(f, t, "Proyectos"),
                "experiencia-actual": experiencia_actual(f, t),
                "experiencia-antes": experiencia_antes(f, t),
            }
            for archivo, texto, icono, estilo, _ in BOTONES:
                bloques[f"boton-{archivo}"] = boton(f, t, texto, icono, estilo)
            for i, proyecto in enumerate(PROYECTOS):
                foto = portada(portfolio / "public/assets/images/projects" / f"img_{proyecto['archivo']}-{tema}.webp")
                bloques[f"proyecto-{proyecto['archivo']}"] = tarjeta(f, t, proyecto, foto, columna_de(i))
        archivos |= {f"assets/{nombre}-{tema}.svg": svg for nombre, svg in bloques.items()}

    if desbordes:
        sys.exit("No se ha escrito nada, porque hay textos que no caben:\n  " + "\n  ".join(dict.fromkeys(desbordes)))
    (raiz / "assets").mkdir(exist_ok=True)
    for ruta, contenido in archivos.items():
        (raiz / ruta).write_text(contenido, encoding="utf-8")
    print(f"README.md y {len(archivos) - 1} imágenes en {raiz}")


if __name__ == "__main__":
    main()
