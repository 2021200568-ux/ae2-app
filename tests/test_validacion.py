"""pytest: el motor reproduce todos los resultados del Excel."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lector, motor, validacion  # noqa: E402


def test_app_igual_a_excel():
    x = lector.leer_excel(Path(__file__).resolve().parents[1] / "data" / "AE2.xlsx")
    R = motor.analizar(lector.datos_entrada(x))
    filas = validacion.tabla(x, R)
    malas = [f for f in filas if f["Estado"] != "CUMPLE"]
    assert len(filas) > 300
    assert not malas, malas[:5]
