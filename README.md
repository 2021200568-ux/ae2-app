# Proyecto AE2 · App interactiva (Streamlit)

App del proyecto final de **Análisis Estructural II**: vivienda multifamiliar de 6 pisos + caseta
(Acobamba, Tarma · zona 2). Recalcula con Python/numpy las mismas fórmulas del Excel
`AE2_PROYECTO_FINAL_5.xlsx` y las compara celda por celda (319 resultados, todos CUMPLE).

## Archivos

| Archivo | Qué hace |
|---|---|
| `motor.py` | Motor de cálculo: [k] con φ y brazo rígido, ensamble por códigos, condensación a [K_L], sismo E.030, [A], KT, CR, torsión, derivas, diseño de vigas del eje 2 y del muro PL-2. |
| `lector.py` | Lee del Excel los datos de entrada y los resultados de referencia. |
| `validacion.py` | Tabla app vs. Excel con CUMPLE en cada resultado. |
| `graficos.py` | Gráficos interactivos (plotly). |
| `app.py` | Interfaz con las 7 pantallas. |
| `data/AE2.xlsx` | Excel del proyecto (se puede subir otro desde la barra lateral). |
| `tests/test_validacion.py` | `pytest`: comprueba que el motor reproduce el Excel. |
| `generar_qr.py` | Genera el QR con el enlace de la app publicada. |

## Pantallas

0. **Edificio**: planta con los 9 ejes, placas, CM y CR. Clic en la burbuja de un eje → abre su pórtico.
1. **Pórtico (método sistematizado)**: códigos, mapa de colores de [K], condensación a [K_L], deformada y momentos (CM, CV del eje 2 y sismo de cualquier eje). Interruptores corte/brazo → los 4 casos de la clase.
2. **Sismo E.030**: zona, uso, R0, S, Tp, TL → C, ZUCS/R, V y Fi por nivel; espectro.
3. **Pseudotridimensional**: CM y CR, diafragma animado, cortante por pórtico y derivas con semáforo.
4. **Diseño**: envolvente y estribos de las vigas del eje 2; diagrama de interacción del muro PL-2 con (Pu, Mu).
5. **¿Qué pasa si…?**: largo de PL-1/PL-2/PL-3, secciones de columnas y R0 → todo el edificio se recalcula (≈ 10 ms).
6. **Validación**: app vs. Excel.

## Correr en tu computadora

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Publicar en Streamlit Community Cloud (gratis) y sacar el QR

1. Crea un repositorio en GitHub (puede ser privado) y sube **todo el contenido de esta carpeta**
   (incluida `data/AE2.xlsx` y la carpeta `.streamlit`).
   Desde la web: *New repository* → *uploading an existing file* → arrastra los archivos.
2. Entra a <https://share.streamlit.io> con tu cuenta de GitHub → **Create app** →
   *Deploy a public app from GitHub*.
3. Elige el repositorio, rama `main` y archivo principal **`app.py`**.
   En *Advanced settings* elige **Python 3.12** (o 3.13).
4. Pon un subdominio fácil, por ejemplo `ae2-acobamba`, y pulsa **Deploy**. En 2–3 minutos queda en
   `https://ae2-acobamba.streamlit.app`.
5. QR: abre la app, barra lateral → **📱 Compartir con QR** → *Descargar QR*.
   O en tu computadora: `python generar_qr.py https://ae2-acobamba.streamlit.app`.

> Si la app es pública, cualquiera con el enlace ve los datos del proyecto. Para restringirla:
> en share.streamlit.io → *Settings* → *Sharing* → sólo las personas invitadas por correo.

## Criterios del modelo (los del Excel)

- EA = ∞: un desplazamiento lateral por nivel + un giro por nudo. Giro horario positivo.
- Placas con deformación por corte (φ = 12EI/(G·As·L²), As = A/1.2); brazo rígido en las vigas que llegan a placas.
- En el eje B las placas trabajan por su eje débil (sin corte ni brazo). Ejes 4 = 5 = 2, 6 = 1, C = A.
- Caseta sumada a la azotea. Muros de albañilería fuera de la rigidez. CM de ETABS.
- Torsión de clase: momento real (−Qθ) ± accidental (0.05·L·Vi), 2 casos por dirección.
- Deriva = 0.75·R·Δ/h, límite 0.007. Las derivas que no cumplen se presentan tal como salen.
- En «¿Qué pasa si…?» el peso por piso se ajusta con γ·h·Δ(área) de placas y columnas; el CM se mantiene.
