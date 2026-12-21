"""El estado de la corrida en vivo en el Hub (despliegue/estado_vivo.py), con un huggingface_hub falso."""

import sys
import types
from pathlib import Path

import pytest

from despliegue import estado_vivo
from tetouan_power_forecast import en_vivo
from tetouan_power_forecast import temperatura_pronosticada as tp

COMMIT_A, COMMIT_B = "a" * 40, "b" * 40


def info(nombre="rosewt"):
    return {"name": nombre, "orgs": [], "auth": {"accessToken": {"role": "fineGrained"}}}


def datos_vivos(carpeta: Path) -> Path:
    """Una carpeta de datos con la forma de la de la corrida, más lo que no va al estado."""
    r = en_vivo.rutas(carpeta)
    rutas = [r.silver, r.en_vivo, r.procedencia, r.bronze / "2026-12-19" / "AnexoA_1912.xlsx", r.pronosticos,
             r.seguimiento, r.resumen, r.corridas, r.log, tp.carpeta(carpeta) / "gfs_seamless_2026.json",
             tp.carpeta(carpeta) / "reciente" / "gfs_seamless_2026-12-21.json",
             carpeta / "reportes/sein/fundacionales/chronos2ftcal_c2048.parquet",
             carpeta / "exogenas/silver/temperatura_areas.parquet",
             # Lo que no va: el candado, el log del cron de la Lenovo y lo que no es de la corrida
             r.reportes / ".corrida.lock", r.reportes / "cron.log", carpeta / "modelos/sein/app/metadatos.json"]
    for ruta in rutas:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_bytes(f"contenido de {ruta.name}".encode())
    return carpeta


def test_el_estado_cubre_lo_que_lee_y_escribe_la_corrida(tmp_path):
    datos = datos_vivos(tmp_path)
    r = en_vivo.rutas(datos)
    for ruta in [r.silver, r.en_vivo, r.procedencia, r.pronosticos, r.seguimiento, r.resumen, r.corridas, r.log,
                 tp.carpeta(datos) / f"ajuste_nivel_{tp.MODELO}.csv"]:
        assert estado_vivo.en_estado(ruta.relative_to(datos).as_posix()), ruta
    locales = estado_vivo.archivos_locales(datos)
    assert "coes/bronze/ieod_diario/2026-12-19/AnexoA_1912.xlsx" in locales
    assert "exogenas/bronze/open_meteo_previous_runs/reciente/gfs_seamless_2026-12-21.json" in locales
    assert not [x for x in locales if x.endswith((".corrida.lock", "cron.log")) or x.startswith("modelos/")]
    assert len(locales) == 13


def test_los_pesos_quedan_donde_los_busca_la_corrida():
    assert Path.home() / ".cache" / "tpf-vivo" / estado_vivo.PESOS == en_vivo.PESOS_CHRONOS


@pytest.fixture
def hub(monkeypatch):
    """Un Hub falso: guarda los commits y rechaza los que no parten del último."""
    estado = {"sha": COMMIT_A, "commits": [], "padres": [], "privado": True}

    class HfApi:
        token = "hf_personal"

        def __init__(self, token):
            assert token == "hf_personal"

        def whoami(self):
            return info()

        def dataset_info(self, _):
            return types.SimpleNamespace(sha=estado["sha"], private=estado["privado"])

        def create_repo(self, *a, **k):
            assert k["private"] is True

        def create_commit(self, repo_id, operaciones, parent_commit=None, **k):
            assert repo_id == "rosewt/curva-vivo"
            if parent_commit is not None and parent_commit != estado["sha"]:
                raise RuntimeError("A commit has happened since. Please refresh and try again.")
            estado["commits"].append(sorted(o["path_in_repo"] for o in operaciones))
            estado["padres"].append(parent_commit)
            estado["sha"] = COMMIT_B if estado["sha"] == COMMIT_A else COMMIT_A
            return types.SimpleNamespace(oid=estado["sha"])

    falso = types.ModuleType("huggingface_hub")
    falso.HfApi, falso.CommitOperationAdd = HfApi, lambda **k: k
    monkeypatch.setitem(sys.modules, "huggingface_hub", falso)
    monkeypatch.setenv("HF_TOKEN", "hf_personal")
    return estado


def test_subir_solo_manda_lo_que_cambio_y_parte_del_commit_bajado(tmp_path, hub, capsys):
    datos = datos_vivos(tmp_path)
    argumentos = ["subir", "rosewt", "--datos", str(datos)]
    assert estado_vivo.main(argumentos) == 1  # sin bajar antes no sabe desde qué commit parte
    estado_vivo.guardar_huellas(datos, COMMIT_A, estado_vivo.huellas_de(datos))  # lo que deja «bajar»
    assert estado_vivo.main(argumentos) == 0 and hub["commits"] == []  # nada cambió: ningún commit
    r = en_vivo.rutas(datos)
    r.pronosticos.write_bytes(b"filas nuevas")
    r.corridas.write_bytes(b"otra linea")
    (r.bronze / "2026-12-20").mkdir()
    (r.bronze / "2026-12-20" / "AnexoA_2012.xlsx").write_bytes(b"anexo nuevo")
    assert estado_vivo.main([*argumentos, "--dry-run"]) == 0 and hub["commits"] == []
    assert estado_vivo.main(argumentos) == 0
    assert hub["commits"] == [["coes/bronze/ieod_diario/2026-12-20/AnexoA_2012.xlsx",
                               "reportes/sein/en_vivo/corridas.jsonl", "reportes/sein/en_vivo/pronosticos.parquet"]]
    assert hub["padres"] == [COMMIT_A]  # parte del commit bajado: si el repo avanzó, el Hub lo rechaza
    assert estado_vivo.leer_huellas(datos)["commit"] == COMMIT_B
    assert estado_vivo.main(argumentos) == 0 and len(hub["commits"]) == 1  # ya al día
    # Si alguien escribió en el repo después de bajar, no se pisa, y tampoco se da por bueno sin cambios propios
    hub["sha"] = "c" * 40
    assert estado_vivo.main(argumentos) == 1
    r.corridas.write_bytes(b"una mas")
    assert estado_vivo.main(argumentos) == 1 and len(hub["commits"]) == 1
    assert "avanzó" in capsys.readouterr().err
    # Un repo público con ese nombre: ni se baja ni se sube
    hub["sha"], hub["privado"] = COMMIT_B, False
    assert estado_vivo.main(argumentos) == 2 and len(hub["commits"]) == 1


def test_sembrar_pide_los_pesos_y_el_registro(tmp_path, hub):
    pesos = tmp_path / "pesos"
    datos = datos_vivos(tmp_path / "datos")
    argumentos = ["sembrar", "rosewt", "--datos", str(datos), "--pesos", str(pesos)]
    assert estado_vivo.main(argumentos) == 1  # sin pesos
    pesos.mkdir()
    for archivo in estado_vivo.ARCHIVOS_PESOS:
        (pesos / archivo).write_bytes(b"pesos")
    assert estado_vivo.main(["sembrar", "rosewt", "--datos", str(tmp_path / "vacia"), "--pesos", str(pesos)]) == 1
    assert estado_vivo.main(argumentos) == 0
    assert len(hub["commits"][0]) == 13 + 2
    assert f"{estado_vivo.PESOS}/model.safetensors" in hub["commits"][0]
    hub["privado"] = False
    assert estado_vivo.main(argumentos) == 2  # un repo público con ese nombre: no se sube nada


def test_las_cuentas_del_trabajo_no_se_usan(tmp_path):
    assert estado_vivo.main(["bajar", "cipotato-it", "--datos", str(tmp_path), "--dry-run"]) == 2
