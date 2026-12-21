#!/usr/bin/env python3
"""El estado de la corrida diaria en vivo, en un dataset privado de Hugging Face, para correrla fuera de la laptop.

La corrida diaria (``experimentos/en_vivo/diario.sh``) necesita lo que dejó la anterior: la demanda en vivo, los
anexos del COES con su procedencia, el registro de pronósticos, el archivo de temperatura pronosticada y los pesos de
Chronos-2 ajustado. En la Lenovo vivían en el disco; en GitHub Actions cada corrida empieza en una máquina vacía, así
que los baja de ``USUARIO/curva-vivo`` (privado) antes de correr y sube lo que cambió después.

No va en el dataset público de la app (``curva-datos``): la app lo baja entero en cada arranque en frío y no necesita
nada de esto. El público recibe, como siempre, solo el registro (``actualizar_hf.py``), y siempre después de que el
estado quedó guardado aquí: así la web nunca muestra una fila que la próxima corrida no conozca.

    python despliegue/estado_vivo.py bajar USUARIO                 # estado a TETOUAN_DATA y pesos a ~/.cache/tpf-vivo
    python despliegue/estado_vivo.py subir USUARIO                 # sube lo que cambió desde que se bajó
    python despliegue/estado_vivo.py sembrar USUARIO --pesos DIR   # crea el repo privado y sube todo (una vez)
    ... --dry-run                                                  # qué haría, sin red

``subir`` se apoya en el commit que se bajó: si alguien más escribió en el repo mientras tanto, falla en vez de
pisarlo. Solo agrega o reemplaza archivos, nunca borra.

Códigos de salida: 0 listo; 1 error (la red, el Hub, un conflicto); 2 cuenta prohibida o sin token.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from despliegue.cuenta import ErrorCuenta, revisar_destino, token_personal, verificar_cuenta
from despliegue.paquete import mb, sha256
from despliegue.publicar_hf import datos_por_defecto

REPO = "curva-vivo"
# Lo que lee y escribe la corrida, relativo a TETOUAN_DATA (patrones de fnmatch, como los de huggingface_hub: «*»
# también cruza «/»). Fuera quedan el candado de la corrida y el cron.log de la Lenovo.
ESTADO: tuple[str, ...] = (
    "coes/silver/demanda_areas.parquet",  # la historia, para el contexto de 2048 periodos y la validación del empalme
    "coes/silver/demanda_areas_en_vivo.parquet",
    "coes/bronze/ieod_diario/*",  # los anexos tal cual y procedencia.jsonl (las correcciones del COES se miden aquí)
    "reportes/sein/en_vivo/*.parquet",
    "reportes/sein/en_vivo/corridas.jsonl",
    "reportes/sein/en_vivo/diario.log",
    "reportes/sein/fundacionales/chronos2ftcal_c2048.parquet",  # los errores del base desde 2025, para «+calor»
    "exogenas/bronze/open_meteo_previous_runs/*",
    "exogenas/silver/temperatura_areas.parquet",  # ERA5, por si hay que rehacer el ajuste de nivel
)
# Los pesos van en el mismo repo, con la misma ruta que tienen dentro de ~/.cache/tpf-vivo
PESOS = "pesos/chronos2ftcal/finetuned-ckpt"
ARCHIVOS_PESOS = ("config.json", "model.safetensors")
CACHE_VIVO = Path(os.environ.get("TPF_VIVO") or Path.home() / ".cache" / "tpf-vivo")
# Dentro de la carpeta de datos, fuera de los patrones: el commit bajado y el sha256 de cada archivo
HUELLAS = ".estado-vivo.json"


def en_estado(ruta: str) -> bool:
    return any(fnmatch.fnmatch(ruta, patron) for patron in ESTADO)


def archivos_locales(datos: Path) -> list[str]:
    """Las rutas relativas (con «/») de los archivos del estado que hay en la carpeta de datos."""
    salida = set()
    for patron in ESTADO:
        fijo = patron.split("*", 1)[0]
        if fijo == patron:
            if (datos / patron).is_file():
                salida.add(patron)
            continue
        base = datos / fijo.rsplit("/", 1)[0]
        if base.is_dir():
            for archivo in base.rglob("*"):
                ruta = archivo.relative_to(datos).as_posix()
                if archivo.is_file() and fnmatch.fnmatch(ruta, patron):
                    salida.add(ruta)
    return sorted(salida)


def leer_huellas(datos: Path) -> dict:
    try:
        return json.loads((datos / HUELLAS).read_text())
    except (OSError, ValueError):
        return {}


def guardar_huellas(datos: Path, commit: str | None, archivos: dict[str, str]) -> None:
    temporal = datos / (HUELLAS + ".tmp")
    temporal.write_text(json.dumps({"commit": commit, "archivos": archivos}, indent=1, sort_keys=True) + "\n")
    temporal.replace(datos / HUELLAS)


def huellas_de(datos: Path) -> dict[str, str]:
    return {ruta: sha256(datos / ruta) for ruta in archivos_locales(datos)}


def cambiados(datos: Path, previas: dict[str, str]) -> dict[str, str]:
    """Los archivos del estado nuevos o distintos de lo bajado, con su sha256."""
    return {ruta: huella for ruta, huella in huellas_de(datos).items() if previas.get(ruta) != huella}


def _api(usuario: str):
    from huggingface_hub import HfApi

    api = HfApi(token=token_personal())  # explícito: nunca el token guardado en el disco
    verificar_cuenta(api.whoami(), usuario)
    return api


def _privado(api, repo_id: str):
    """La info del repo, solo si es privado: el estado (y los pesos) no se bajan ni se suben a un repo público."""
    info = api.dataset_info(repo_id)
    if not info.private:
        raise ErrorCuenta(f"{repo_id} es público: el estado en vivo va en un repo privado.")
    return info


def bajar(usuario: str, repo: str, datos: Path, cache: Path, dry_run: bool) -> str:
    repo_id = f"{usuario}/{repo}"
    pesos = cache / PESOS
    faltan_pesos = [a for a in ARCHIVOS_PESOS if not (pesos / a).is_file()]
    if dry_run:
        return (f"Simulación: bajaría el estado de {repo_id} a {datos}"
                + (f" y los pesos a {pesos}" if faltan_pesos else " (los pesos ya están)"))
    from huggingface_hub import hf_hub_download, snapshot_download

    api = _api(usuario)
    commit = _privado(api, repo_id).sha
    datos.mkdir(parents=True, exist_ok=True)
    snapshot_download(repo_id=repo_id, repo_type="dataset", revision=commit, local_dir=datos,
                      allow_patterns=list(ESTADO), token=api.token)
    for archivo in faltan_pesos:
        hf_hub_download(repo_id=repo_id, repo_type="dataset", revision=commit, filename=f"{PESOS}/{archivo}",
                        local_dir=cache, token=api.token)
    archivos = huellas_de(datos)
    guardar_huellas(datos, commit, archivos)
    peso = sum((datos / r).stat().st_size for r in archivos)
    return (f"estado bajado de {repo_id} ({len(archivos)} archivos, {mb(peso)}, commit {commit[:8]}); pesos "
            + (f"bajados a {pesos}" if faltan_pesos else f"ya estaban en {pesos}"))


def subir(usuario: str, repo: str, datos: Path, dry_run: bool) -> str:
    repo_id = f"{usuario}/{repo}"
    huellas = leer_huellas(datos)
    if not huellas.get("commit"):
        raise RuntimeError(f"No hay {HUELLAS} en {datos}: primero «bajar» (o «sembrar», si el repo es nuevo).")
    nuevos = cambiados(datos, huellas.get("archivos", {}))
    detalle = ", ".join(f"{Path(r).name} ({mb((datos / r).stat().st_size)})" for r in nuevos)
    if dry_run:
        return f"Simulación: subiría a {repo_id}: {detalle}" if nuevos else f"Simulación: nada que subir a {repo_id}"
    from huggingface_hub import CommitOperationAdd

    api = _api(usuario)
    actual = _privado(api, repo_id).sha
    if actual != huellas["commit"]:  # aunque no haya nada que subir: lo de aquí ya no es el último estado
        raise RuntimeError(f"{repo_id} avanzó desde que se bajó ({huellas['commit'][:8]} → {actual[:8]}): "
                           "otra corrida u otra máquina escribió el estado. No se sube ni se publica nada.")
    if not nuevos:
        return f"el estado ya está al día en {repo_id}"
    operaciones = [CommitOperationAdd(path_in_repo=r, path_or_fileobj=str(datos / r)) for r in nuevos]
    ahora = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M")
    # parent_commit: si el repo avanzó desde que se bajó (otra corrida, otra máquina), el Hub rechaza el commit
    info = api.create_commit(repo_id, operaciones, repo_type="dataset", parent_commit=huellas["commit"],
                             commit_message=f"Estado en vivo al {ahora}")
    commit = getattr(info, "oid", None) or api.dataset_info(repo_id).sha
    guardar_huellas(datos, commit, {**huellas.get("archivos", {}), **nuevos})
    return f"estado subido a {repo_id}: {detalle}"


def sembrar(usuario: str, repo: str, datos: Path, pesos: Path, dry_run: bool) -> str:
    """Crea el repo privado (si no existe) y sube todo el estado y los pesos, tal como están en este disco."""
    repo_id = f"{usuario}/{repo}"
    archivos = archivos_locales(datos)
    faltan = [a for a in ARCHIVOS_PESOS if not (pesos / a).is_file()]
    if faltan:
        raise RuntimeError(f"Faltan los pesos en {pesos}: {', '.join(faltan)}")
    if not any(r.startswith("reportes/sein/en_vivo/") for r in archivos):
        raise RuntimeError(f"No hay registro en vivo en {datos}: ¿es la carpeta de datos de la corrida?")
    peso = sum((datos / r).stat().st_size for r in archivos) + sum((pesos / a).stat().st_size for a in ARCHIVOS_PESOS)
    if dry_run:
        return f"Simulación: crearía {repo_id} (privado) y subiría {len(archivos)} archivos y los pesos ({mb(peso)})"
    from huggingface_hub import CommitOperationAdd

    api = _api(usuario)
    api.create_repo(repo_id, repo_type="dataset", private=True, exist_ok=True)
    if not api.dataset_info(repo_id).private:
        raise ErrorCuenta(f"{repo_id} existe y es público: el estado en vivo va en un repo privado.")
    operaciones = [CommitOperationAdd(path_in_repo=r, path_or_fileobj=str(datos / r)) for r in archivos]
    operaciones += [CommitOperationAdd(path_in_repo=f"{PESOS}/{a}", path_or_fileobj=str(pesos / a))
                    for a in ARCHIVOS_PESOS]
    ahora = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M")
    api.create_commit(repo_id, operaciones, repo_type="dataset", commit_message=f"Estado en vivo sembrado al {ahora}")
    return f"sembrado {repo_id} (privado): {len(archivos)} archivos y los pesos ({mb(peso)})"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Baja o sube el estado de la corrida en vivo (dataset privado del Hub).")
    p.add_argument("accion", choices=["bajar", "subir", "sembrar"])
    p.add_argument("usuario", help="tu usuario personal de Hugging Face")
    p.add_argument("--repo", default=REPO, help=f"nombre del dataset privado (por defecto, {REPO})")
    p.add_argument("--datos", type=Path, default=datos_por_defecto(), help="carpeta de datos (TETOUAN_DATA)")
    p.add_argument("--cache", type=Path, default=CACHE_VIVO, help=f"adónde van los pesos al bajar ({CACHE_VIVO})")
    p.add_argument("--pesos", type=Path, default=CACHE_VIVO / PESOS, help="carpeta de los pesos, para sembrar")
    p.add_argument("--dry-run", action="store_true", help="muestra qué haría, sin red")
    args = p.parse_args(argv)
    ahora = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M")
    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
    try:
        revisar_destino(args.usuario)
        if args.accion == "bajar":
            mensaje = bajar(args.usuario, args.repo, args.datos, args.cache, args.dry_run)
        elif args.accion == "subir":
            mensaje = subir(args.usuario, args.repo, args.datos, args.dry_run)
        else:
            mensaje = sembrar(args.usuario, args.repo, args.datos, args.pesos, args.dry_run)
        print(f"{ahora} INFO estado: {mensaje}")
    except ErrorCuenta as error:
        print(f"{ahora} ERROR estado: {error}", file=sys.stderr)
        return 2
    except Exception as error:  # noqa: BLE001 - la red, el Hub o un conflicto: queda en el log de la corrida
        print(f"{ahora} ERROR estado: {args.accion} falló: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
