#!/usr/bin/env python3
"""
Recoge la actividad pública de GitHub y la guarda en datos/actividad.json, de donde generar.py
saca la tarjeta de actividad del perfil.

    python3 scripts/actividad.py

Necesita la CLI `gh` con un token. Solo cuenta repositorios públicos, y de cada uno los commits de
su rama principal. Los commits suman los míos y los que Claude hizo en mis repositorios firmando
como autor; los que llevan mi nombre como autor y a Claude como coautor ya cuentan como míos.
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


def buscar(tipo, consulta, por_pagina=1):
    """Una búsqueda de GitHub. Reintenta si falla o si devuelve resultados incompletos."""
    orden = ["gh", "api", "-X", "GET", f"search/{tipo}", "-f", f"q={consulta}", "-f", f"per_page={por_pagina}"]
    for espera in (10, 30, 60):
        r = subprocess.run(orden, capture_output=True, text=True)
        if r.returncode == 0:
            datos = json.loads(r.stdout)
            if not datos.get("incomplete_results"):
                time.sleep(2)  # el buscador admite pocas peticiones por minuto
                return datos
        time.sleep(espera)
    sys.exit(f"La búsqueda de {tipo} no ha respondido: {r.stderr.strip() or 'resultados incompletos'}")


def commits(filtro=""):
    """Los míos, en cualquier repositorio público, más los de Claude en los míos."""
    mios = buscar("commits", f"author:{USUARIO} is:public{filtro}")["total_count"]
    de_claude = buscar("commits", f"author-email:{CLAUDE} user:{USUARIO} is:public{filtro}")["total_count"]
    return mios + de_claude


def main():
    hoy = date.today()
    propios = f"author:{USUARIO} is:public"
    repos = buscar("repositories", f"user:{USUARIO} is:public", 100)["items"]
    # El repositorio del perfil no cuenta como proyecto a la hora de mirar lenguajes.
    lenguajes = Counter(r["language"] for r in repos if r["language"] and r["name"] != USUARIO)
    datos = {
        "fecha": hoy.isoformat(),
        "commits": commits(),
        "ultimo_anio": commits(f" author-date:>{(hoy - timedelta(days=365)).isoformat()}"),
        "prs": buscar("issues", f"{propios} type:pr is:merged")["total_count"],
        "repos": len(repos),
        "lenguajes": sorted(lenguajes.items(), key=lambda l: (-l[1], l[0])),
    }

    anterior = json.loads(DESTINO.read_text(encoding="utf-8")) if DESTINO.exists() else {}
    nuevo = json.loads(json.dumps(datos))  # con listas en vez de tuplas, como el fichero
    # Si de pronto salen muchas menos cosas, lo más probable es que la búsqueda haya fallado.
    if anterior and (nuevo["commits"] < 0.9 * anterior["commits"] or nuevo["repos"] < 0.5 * anterior["repos"]):
        sys.exit(
            f"Las cifras bajan de golpe ({anterior['commits']} → {nuevo['commits']} commits, "
            f"{anterior['repos']} → {nuevo['repos']} repositorios) y no se guardan. "
            f"Si es correcto, borra datos/{DESTINO.name} y vuelve a ejecutarlo."
        )
    if {k: v for k, v in anterior.items() if k != "fecha"} == {k: v for k, v in nuevo.items() if k != "fecha"}:
        print("Sin cambios en la actividad.")
        return
    DESTINO.parent.mkdir(exist_ok=True)
    DESTINO.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Actividad guardada en {DESTINO}")


if __name__ == "__main__":
    main()
