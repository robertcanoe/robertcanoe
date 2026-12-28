#!/usr/bin/env python3
"""
Recoge la actividad de GitHub y la guarda en datos/actividad.json, de donde generar.py saca la
tarjeta de actividad del perfil.

    python3 scripts/actividad.py

Necesita la CLI `gh` con un token. Cuenta los repositorios públicos y, si el token puede ver los
privados, también esos; si no, conserva las cifras privadas de la última vez que pudo. De los
privados solo se guardan totales: ni nombres ni ningún otro dato.

De cada repositorio cuenta los commits de su rama principal: los míos y los que Claude hizo en los
míos firmando como autor (los que me llevan a mí de autor y a Claude de coautor ya cuentan como míos).
"""

import json
import subprocess
import sys
import time
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

USUARIO = "robertcanoe"
CLAUDE = "noreply@anthropic.com"
DESTINO = Path(__file__).resolve().parent.parent / "datos" / "actividad.json"


def pedir(tipo, consulta, por_pagina=1):
    orden = ["gh", "api", "-X", "GET", f"search/{tipo}", "-f", f"q={consulta}", "-f", f"per_page={por_pagina}"]
    return subprocess.run(orden, capture_output=True, text=True)


def buscar(tipo, consulta, por_pagina=1):
    """Una búsqueda de GitHub. Reintenta si falla o si devuelve resultados incompletos."""
    for espera in (10, 30, 60):
        r = pedir(tipo, consulta, por_pagina)
        if r.returncode == 0:
            datos = json.loads(r.stdout)
            if not datos.get("incomplete_results"):
                time.sleep(2)  # el buscador admite pocas peticiones por minuto
                return datos
        time.sleep(espera)
    sys.exit(f"La búsqueda de {tipo} no ha respondido: {r.stderr.strip() or 'resultados incompletos'}")


def ve_privados():
    r = pedir("repositories", f"user:{USUARIO} is:private")
    return r.returncode == 0 and json.loads(r.stdout)["total_count"] > 0


def contar(alcance, desde):
    """Las cifras de los repositorios de un alcance ("is:public" o "is:private") y sus lenguajes,
    del usado más recientemente al que menos."""

    def commits(filtro=""):
        mios = buscar("commits", f"author:{USUARIO} {alcance}{filtro}")["total_count"]
        de_claude = buscar("commits", f"author-email:{CLAUDE} user:{USUARIO} {alcance}{filtro}")["total_count"]
        return mios + de_claude

    repos = buscar("repositories", f"user:{USUARIO} {alcance}", 100)
    # El repositorio del perfil no cuenta como proyecto a la hora de mirar lenguajes.
    proyectos = [r for r in repos["items"] if r["language"] and r["name"] != USUARIO]
    lenguajes = Counter(r["language"] for r in proyectos)
    recientes = [r["language"] for r in sorted(proyectos, key=lambda r: r["pushed_at"], reverse=True)]
    cifras = {
        "commits": commits(),
        "ultimo_anio": commits(f" author-date:>{desde}"),
        "prs": buscar("issues", f"author:{USUARIO} {alcance} type:pr is:merged")["total_count"],
        "repos": repos["total_count"],
        "lenguajes": dict(sorted(lenguajes.items())),
    }
    return cifras, recientes


def main():
    hoy = date.today()
    desde = (hoy - timedelta(days=365)).isoformat()
    anterior = json.loads(DESTINO.read_text(encoding="utf-8")) if DESTINO.exists() else {}

    publicos, recientes = contar("is:public", desde)
    if ve_privados():
        privados, _ = contar("is:private", desde)
    else:
        privados = anterior.get("privados")
        print("Sin acceso a repositorios privados: " + ("se conservan sus cifras anteriores." if privados else "no se cuentan."))

    partes = [publicos, privados] if privados else [publicos]
    lenguajes = sum((Counter(parte["lenguajes"]) for parte in partes), Counter())
    datos = {
        "fecha": hoy.isoformat(),
        **{clave: sum(parte[clave] for parte in partes) for clave in ("commits", "ultimo_anio", "prs", "repos")},
        # Del que más repositorios tiene al que menos; si empatan, antes el usado más recientemente.
        "lenguajes": [
            [nombre, total]
            for nombre, total in sorted(
                lenguajes.items(),
                key=lambda par: (-par[1], recientes.index(par[0]) if par[0] in recientes else len(recientes), par[0]),
            )
        ],
        "privados": privados,
    }

    if {k: v for k, v in anterior.items() if k != "fecha"} == {k: v for k, v in datos.items() if k != "fecha"}:
        print("Sin cambios en la actividad.")
        return
    # Si de pronto salen muchas menos cosas, lo más probable es que la búsqueda haya fallado.
    if anterior and (datos["commits"] < 0.9 * anterior["commits"] or datos["repos"] < 0.5 * anterior["repos"]):
        sys.exit(
            f"Las cifras bajan de golpe ({anterior['commits']} → {datos['commits']} commits, "
            f"{anterior['repos']} → {datos['repos']} repositorios) y no se guardan. "
            f"Si es correcto, borra datos/{DESTINO.name} y vuelve a ejecutarlo."
        )
    DESTINO.parent.mkdir(exist_ok=True)
    DESTINO.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Actividad guardada en {DESTINO}")


if __name__ == "__main__":
    main()
