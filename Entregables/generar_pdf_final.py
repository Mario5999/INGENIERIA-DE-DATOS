from __future__ import annotations

import base64
import mimetypes
import subprocess
import tempfile
from pathlib import Path

from PyPDF2 import PdfMerger, PdfReader


ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent
SOURCE_HTML = OUT / "informe_final_miraiacademy.html"
COVER_PDF = ROOT / "PORTADA PARA FOMATOS DE CLAUDE (6).pdf"
FINAL_PDF = OUT / "Informe_Final_MiraiAcademy.pdf"
CDP_PRINTER = OUT / "print_html_cdp.mjs"


def inline_project_images(html: str) -> str:
    paths = {
        "../Implementacion/evidencia/fase5_capturas/estudiante-recomendaciones-390.png": ROOT
        / "Implementacion/evidencia/fase5_capturas/estudiante-recomendaciones-390.png",
        "../Implementacion/evidencia/fase5_capturas/administrador-temas-390.png": ROOT
        / "Implementacion/evidencia/fase5_capturas/administrador-temas-390.png",
        "../Implementacion/evidencia/fase5_capturas/profesor-red-detalle-1440.png": ROOT
        / "Implementacion/evidencia/fase5_capturas/profesor-red-detalle-1440.png",
    }
    for source, image_path in paths.items():
        if not image_path.is_file():
            raise FileNotFoundError(f"Falta una captura incluida en el informe: {image_path}")
        mime = mimetypes.guess_type(image_path.name)[0] or "application/octet-stream"
        encoded = base64.b64encode(image_path.read_bytes()).decode("ascii")
        html = html.replace(source, f"data:{mime};base64,{encoded}")
    return html


def print_html_to_pdf(html: str, html_path: Path, pdf_path: Path) -> None:
    html_path.write_text(html, encoding="utf-8")
    result = subprocess.run(
        ["node", str(CDP_PRINTER), str(html_path.resolve()), str(pdf_path)],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    if result.returncode != 0 or not pdf_path.is_file() or pdf_path.stat().st_size < 10_000:
        raise RuntimeError(
            f"Edge no pudo renderizar {html_path.name}. "
            f"Código={result.returncode}; stderr={result.stderr[-1200:]}"
        )


def reconstructed_cover_html() -> str:
    return """<!doctype html><html lang='es'><head><meta charset='utf-8'><style>
@page{size:A4;margin:0}*{box-sizing:border-box}body{margin:0;font-family:'Segoe UI',Arial,sans-serif;color:#173c3a}
.page{width:210mm;height:297mm;padding:25mm 23mm 20mm;position:relative;overflow:hidden;background:#f8fbf9}
.band{height:13mm;background:#087e70;margin:-25mm -23mm 27mm;}
.seal{width:22mm;height:22mm;border:2px solid #087e70;border-radius:50%;margin:0 auto 10mm;display:flex;align-items:center;justify-content:center;color:#087e70;font-weight:bold;font-size:10pt}
.univ{text-align:center;letter-spacing:2px;font-size:13pt;font-weight:700;color:#174a44;margin:0 0 8mm}
.tag{text-align:center;font-size:10pt;letter-spacing:2px;text-transform:uppercase;color:#a47a35;margin-top:8mm}
h1{text-align:center;font-size:31pt;letter-spacing:1px;margin:4mm 0;color:#087e70}
.subtitle{text-align:center;font-size:14pt;line-height:1.45;max-width:155mm;margin:0 auto 17mm;color:#526764}
.line{height:1px;background:#c9ded6;margin:0 auto 13mm;width:58mm}
.student{text-align:center;font-size:16pt;font-weight:650;margin-bottom:3mm}
.id{text-align:center;color:#087e70;font-size:11pt;margin-bottom:13mm}
.info{width:150mm;margin:0 auto;border-collapse:collapse;font-size:10.5pt}.info td{padding:3mm 2mm;border-bottom:1px solid #e0eae5}.info td:first-child{width:42mm;color:#627671;font-weight:600}
.footer{position:absolute;bottom:16mm;left:23mm;right:23mm;text-align:center;color:#647975;font-size:9pt}
.rule{position:absolute;left:23mm;right:23mm;bottom:25mm;height:2px;background:#087e70}
</style></head><body><main class='page'><div class='band'></div><div class='seal'>UP</div>
<p class='univ'>UNIVERSIDAD POLITÉCNICA DE CHIAPAS</p><p class='tag'>Proyecto final · Bases de datos</p>
<h1>MIRAI ACADEMY</h1><p class='subtitle'>Diseño, desarrollo e integración de tres modelos de bases de datos en una plataforma académica colaborativa</p>
<div class='line'></div><p class='student'>Mario Alberto Velazquez Tovilla</p><p class='id'>Matrícula 243716</p>
<table class='info'><tr><td>Materia</td><td>Base de datos en la nube</td></tr><tr><td>Grado y grupo</td><td>7.º “B”</td></tr><tr><td>Programa</td><td>Licenciatura en Ingeniería en Tecnologías de la Información e Innovación Digital</td></tr><tr><td>Fecha</td><td>4 de diciembre de 2026</td></tr><tr><td>Lugar</td><td>Suchiapa, Chiapas</td></tr></table>
<div class='rule'></div><p class='footer'>ENTREGA FINAL · PROYECTO INTEGRADOR DE BASES DE DATOS</p></main></body></html>"""


def main() -> None:
    if not SOURCE_HTML.is_file():
        raise FileNotFoundError("No se encontró el HTML del informe.")
    if not CDP_PRINTER.is_file():
        raise FileNotFoundError(f"No se encontró el renderer CDP {CDP_PRINTER}")

    html = inline_project_images(SOURCE_HTML.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(prefix="miraiacademy-pdf-") as temp:
        temp_path = Path(temp)
        render_html = temp_path / "informe.html"
        body_pdf = temp_path / "informe_sin_portada.pdf"
        cover_pdf = COVER_PDF if COVER_PDF.is_file() else temp_path / "portada_equivalente.pdf"
        print_html_to_pdf(html, render_html, body_pdf)
        if not COVER_PDF.is_file():
            print_html_to_pdf(
                reconstructed_cover_html(),
                temp_path / "portada.html",
                cover_pdf,
            )

        cover_reader = PdfReader(str(cover_pdf))
        body_reader = PdfReader(str(body_pdf))
        if len(cover_reader.pages) != 1 or len(body_reader.pages) < 10:
            raise RuntimeError(
                f"Conteo de páginas inesperado: portada={len(cover_reader.pages)}, "
                f"cuerpo={len(body_reader.pages)}"
            )

        merger = PdfMerger()
        merger.append(str(cover_pdf))
        merger.append(str(body_pdf))
        merger.add_metadata(
            {
                "/Title": "Mirai Academy — Proyecto final de bases de datos",
                "/Author": "Mario Alberto Velazquez Tovilla",
                "/Subject": "Diseño, desarrollo e integración de PostgreSQL, MongoDB y Neo4j",
                "/Keywords": "Mirai Academy, bases de datos, FastAPI, PostgreSQL, MongoDB, Neo4j",
            }
        )
        with FINAL_PDF.open("wb") as output:
            merger.write(output)
        merger.close()

    final_reader = PdfReader(str(FINAL_PDF))
    if len(final_reader.pages) != 1 + len(body_reader.pages):
        raise RuntimeError("La unión de portada y cuerpo no conservó todas las páginas.")
    print(f"PDF generado: {FINAL_PDF}")
    print(f"Portada: {'PDF proporcionado' if COVER_PDF.is_file() else 'equivalente reconstruida con los datos recuperados'}")
    print(f"Páginas: {len(final_reader.pages)} (portada incluida)")
    print(f"Tamaño: {FINAL_PDF.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
