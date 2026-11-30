"""Lee del Excel AE2 los datos de entrada y los resultados de referencia.

Solo se leen valores (no fórmulas): el motor recalcula todo con numpy y la
pantalla de validación compara contra los valores que guardó Excel.
"""
from __future__ import annotations

import io
import openpyxl

HOJAS = {
    "datos": "1. Datos",
    "metrado": "3. Metrado de cargas",
    "sismo": "4. Análisis sísmico",
    "mr": "5. Matriz de rigidez",
    "p51": "5.1 Pórtico eje 2",
    "placas": "6. Placas y brazo rígido",
    "rl": "7. Rigidez lateral pórticos",
    "p3d": "8. Pseudotridimensional",
    "dv": "9. Diseño eje 2",
    "dm": "10. Diseño muro PL-2",
}

# celdas que se necesitan de cada hoja (rangos tipo "D23:D29" o celdas sueltas)
CELDAS = {
    "datos": ["D23:D29", "H23:H31", "L23:L31", "D38:D43", "H38:H44", "L38:L44",
              "D64:D66", "H64:H66", "D12:D13", "H5:H6"],
    "metrado": ["G703:K704", "J713:K713", "I730:M730", "K548:L548", "I608:I615"],
    "sismo": ["H190", "D191", "H217", "D244", "H244", "L244", "D245", "D284", "H285",
              "D297:D303", "K297:K303", "D548:H554", "L585", "E588:E594", "I588:I594",
              "G588:G594", "K588:K594", "D596", "H596", "H383", "D383", "H343"],
    "mr": ["D284:K289", "D398:K403"],
    "p51": ["E258", "J258", "E259", "J259", "E365", "H365", "E366", "H366", "E387", "J387",
            "G167:H190"],
    "placas": ["D193:D196", "E193:E196", "H78:K81", "D202:D205"],
    "rl": ["G532:N540"],
    "p3d": ["F202:G207", "K202:L207", "E333:E341", "I333:K341", "D345:D346"],
    "dv": ["D82:L93", "D95", "D143:L154", "D168:M179", "D165", "H165", "L165"],
    "dm": ["M62:N67", "H69", "D77", "H77", "L77", "L84", "H85", "L85", "F121:F123",
           "D146", "K146", "D153", "H153", "L153", "D154", "H154", "L154", "H155", "L155",
           "D156", "H156", "S96:X118"],
}


def _col2num(col: str) -> int:
    n = 0
    for ch in col:
        n = n * 26 + (ord(ch) - 64)
    return n


def _num2col(n: int) -> str:
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def _split(ref: str):
    col = "".join(ch for ch in ref if ch.isalpha())
    row = int("".join(ch for ch in ref if ch.isdigit()))
    return col, row


def _expand(rng: str):
    if ":" not in rng:
        return [rng]
    a, b = rng.split(":")
    ca, ra = _split(a)
    cb, rb = _split(b)
    out = []
    for r in range(ra, rb + 1):
        for c in range(_col2num(ca), _col2num(cb) + 1):
            out.append(f"{_num2col(c)}{r}")
    return out


def leer_excel(fuente) -> dict:
    """fuente: ruta o bytes del .xlsx. Devuelve {clave_hoja: {celda: valor}}."""
    if isinstance(fuente, (bytes, bytearray)):
        fuente = io.BytesIO(fuente)
    wb = openpyxl.load_workbook(fuente, read_only=True, data_only=True)
    out = {}
    for clave, nombre in HOJAS.items():
        if nombre not in wb.sheetnames:
            raise ValueError(f"Falta la hoja «{nombre}» en el Excel")
        ws = wb[nombre]
        pedidas = set()
        for rng in CELDAS[clave]:
            pedidas.update(_expand(rng))
        rows = [int(_split(c)[1]) for c in pedidas]
        cols = [_col2num(_split(c)[0]) for c in pedidas]
        vals = {}
        for row in ws.iter_rows(min_row=min(rows), max_row=max(rows),
                                min_col=min(cols), max_col=max(cols)):
            for cell in row:
                coord = getattr(cell, "coordinate", None)
                if coord in pedidas:
                    vals[coord] = cell.value
        out[clave] = vals
    wb.close()
    return out


def datos_entrada(x: dict) -> dict:
    """Convierte las celdas en los datos que usa el motor (unidades t, m)."""
    D, M, S = x["datos"], x["metrado"], x["sismo"]
    d = dict(
        proyecto=D.get("D12"), ubicacion=D.get("D13"),
        fc=D["D23"], fy=D["D24"], gamma=D["D25"], E=D["D27"], nu=D["D28"], G=D["D29"],
        h=[D[f"H{r}"] for r in range(23, 29)], h_caseta=D["H29"],
        LAB=D["L23"], LBC=D["L24"], L12=D["L25"], L23=D["L26"], L34=D["L27"],
        L45=D["L28"], L56=D["L29"], Lx=D["L30"], Ly=D["L31"],
        c1_x=D["D38"], c1_y=D["D39"], n_c1=D["D40"], c2_x=D["D41"], c2_y=D["D42"], n_c2=D["D43"],
        vp_b=D["H38"], vp_h=D["H39"], vs_b=D["H40"], vs_h=D["H41"],
        t_pl=D["L38"], L_pl1=D["L39"], L_pl2=D["L41"], L_pl3=D["L43"],
        n_pl1=D["L40"], n_pl2=D["L42"], n_pl3=D["L44"],
        Z=D["D64"], U=D["D65"], S=D["H64"], Tp=D["H65"], TL=D["H66"],
        CT=S["H190"], R0=S["D244"], Ia=S["H244"], Ip=S["L244"],
        P=[S[f"D{r}"] for r in range(297, 304)],  # 6 pisos + caseta
        xcm=[S[f"D{r}"] for r in range(548, 554)], ycm=[S[f"E{r}"] for r in range(548, 554)],
        xcr_etabs=[S[f"G{r}"] for r in range(548, 554)], ycr_etabs=[S[f"H{r}"] for r in range(548, 554)],
        deriva_lim=S["L585"],
        deriva_etabs_x=[S[f"G{r}"] for r in range(588, 594)],
        deriva_etabs_y=[S[f"K{r}"] for r in range(588, 594)],
        V_etabs=S["H383"], W_etabs=S["D383"],
        # cargas de gravedad del eje 2 (hoja 3, sección 9)
        w2_AB=(M["G703"], M["H703"]), w2_BC=(M["G704"], M["H704"]),
        w2_AB_az=(M["J703"], M["K703"]), w2_BC_az=(M["J704"], M["K704"]),
        w_caseta=(M["J713"], M["K713"]),
        wA12=(M["I730"], M["J730"]), wA12_az=(M["L730"], M["M730"]),
        P_B1=(M["K548"], M["L548"]),
    )
    return d
