"""Genera el QR de la app publicada.  Uso:  python generar_qr.py https://tu-app.streamlit.app"""
import sys
import qrcode

url = sys.argv[1] if len(sys.argv) > 1 else input("Enlace de la app: ").strip()
img = qrcode.make(url, box_size=12, border=2)
img.save("qr_app_ae2.png")
print("QR guardado en qr_app_ae2.png →", url)
