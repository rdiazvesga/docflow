"""
Genera PDFs sintéticos colombianos para pruebas de DocFlow.

Uso:
    python scripts/generate_sample_docs.py
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer,
    Table, TableStyle, HRFlowable
)
from reportlab.lib.enums import TA_CENTER

OUT = Path("clients/demo/sample_docs")
OUT.mkdir(parents=True, exist_ok=True)


def build_factura_1():
    doc = SimpleDocTemplate(
        str(OUT / "factura_001.pdf"),
        pagesize=letter,
        rightMargin=2*cm, leftMargin=2*cm,
        topMargin=2*cm,   bottomMargin=2*cm,
    )
    styles = getSampleStyleSheet()
    bold   = ParagraphStyle("bold", parent=styles["Normal"],
                             fontName="Helvetica-Bold")
    small  = ParagraphStyle("small", parent=styles["Normal"], fontSize=8)

    elements = []
    elements.append(Paragraph(
        "SUMINISTROS TECNOLÓGICOS DEL NORTE S.A.S.", bold))
    elements.append(Paragraph("NIT: 900.456.789-3", styles["Normal"]))
    elements.append(Paragraph(
        "Calle 72 No. 15-30, Bogotá D.C.", styles["Normal"]))
    elements.append(Paragraph(
        "Tel: (601) 234-5678  |  tecnorte@email.com", styles["Normal"]))
    elements.append(Spacer(1, 0.4*cm))
    elements.append(HRFlowable(width="100%", thickness=2,
                               color=colors.darkblue))
    elements.append(Spacer(1, 0.3*cm))
    elements.append(Paragraph(
        "FACTURA DE VENTA No. FV-2024-00847", bold))
    elements.append(Spacer(1, 0.3*cm))

    datos = [
        ["Señores:",       "Instituto Educativo San José S.A.S."],
        ["NIT Cliente:",   "830.215.674-1"],
        ["Dirección:",     "Carrera 13 No. 85-40, Bogotá D.C."],
        ["Fecha Emisión:", "15/03/2024"],
        ["Fecha Vence:",   "15/04/2024"],
        ["Forma de Pago:", "Crédito 30 días"],
    ]
    t = Table(datos, colWidths=[4*cm, 12*cm])
    t.setStyle(TableStyle([
        ("FONTNAME",      (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE",      (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    elements.append(t)
    elements.append(Spacer(1, 0.4*cm))

    headers = [["#", "Descripción", "Cant.", "V. Unitario", "V. Total"]]
    items = [
        ["1", "Computador portátil HP 15s\nIntel i5, RAM 8GB, SSD 256GB",
         "5", "$2.850.000", "$14.250.000"],
        ["2", "Mouse inalámbrico Logitech M170",
         "10", "$45.000", "$450.000"],
        ["3", "Teclado USB HP K1000",
         "8", "$65.000", "$520.000"],
        ["4", "Servicio instalación y configuración",
         "1", "$380.000", "$380.000"],
    ]
    t2 = Table(headers + items,
               colWidths=[1*cm, 8*cm, 1.5*cm, 3*cm, 3*cm])
    t2.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, 0), colors.darkblue),
        ("TEXTCOLOR",     (0, 0), (-1, 0), colors.white),
        ("FONTNAME",      (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE",      (0, 0), (-1, -1), 8),
        ("GRID",          (0, 0), (-1, -1), 0.5, colors.grey),
        ("ALIGN",         (2, 0), (-1, -1), "RIGHT"),
        ("ROWBACKGROUNDS",(0, 1), (-1, -1), [colors.white, colors.lightgrey]),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    elements.append(t2)
    elements.append(Spacer(1, 0.3*cm))

    totales = [
        ["", "", "Subtotal:",      "$15.600.000"],
        ["", "", "IVA (19%):",     "$2.964.000"],
        ["", "", "TOTAL A PAGAR:", "$18.564.000"],
    ]
    t3 = Table(totales, colWidths=[1*cm, 8*cm, 3.5*cm, 3*cm])
    t3.setStyle(TableStyle([
        ("FONTNAME",   (2, 0), (2, -1), "Helvetica-Bold"),
        ("FONTSIZE",   (0, 0), (-1, -1), 9),
        ("ALIGN",      (2, 0), (-1, -1), "RIGHT"),
        ("BACKGROUND", (2, 2), (3, 2), colors.darkblue),
        ("TEXTCOLOR",  (2, 2), (3, 2), colors.white),
    ]))
    elements.append(t3)
    elements.append(Spacer(1, 0.5*cm))
    elements.append(HRFlowable(width="100%", thickness=1, color=colors.grey))
    elements.append(Paragraph(
        "Resolución DIAN No. 18764000981287 del 10/01/2023 · "
        "Del 1 al 2000 · Vigencia hasta 10/01/2025", small))

    doc.build(elements)
    print("  ✓ factura_001.pdf")


def build_factura_2():
    doc = SimpleDocTemplate(
        str(OUT / "factura_002.pdf"),
        pagesize=letter,
        rightMargin=2*cm, leftMargin=2*cm,
        topMargin=2*cm,   bottomMargin=2*cm,
    )
    styles = getSampleStyleSheet()
    bold  = ParagraphStyle("bold", parent=styles["Normal"],
                            fontName="Helvetica-Bold")
    small = ParagraphStyle("small", parent=styles["Normal"], fontSize=8)

    elements = []
    elements.append(Paragraph("SERVICIOS GRÁFICOS Y DISEÑO LTDA.", bold))
    elements.append(Paragraph("NIT: 800.234.567-8", styles["Normal"]))
    elements.append(Paragraph(
        "Avenida El Dorado No. 68C-61, Bogotá D.C.", styles["Normal"]))
    elements.append(Paragraph(
        "serviciosgraficos@correo.co  |  (601) 987-6543", styles["Normal"]))
    elements.append(Spacer(1, 0.3*cm))
    elements.append(HRFlowable(width="100%", thickness=2,
                               color=colors.darkgreen))
    elements.append(Spacer(1, 0.3*cm))
    elements.append(Paragraph(
        "FACTURA ELECTRÓNICA DE VENTA No. SEIG-2024-0312", bold))
    elements.append(Spacer(1, 0.3*cm))

    datos = [
        ["Cliente:",     "Constructora Andina S.A."],
        ["NIT:",         "901.123.456-2"],
        ["Dirección:",   "Carrera 7 No. 32-90 Of. 502, Bogotá"],
        ["Fecha:",       "22/05/2024"],
        ["Vencimiento:", "22/06/2024"],
        ["Pago:",        "Transferencia bancaria"],
    ]
    t = Table(datos, colWidths=[4*cm, 12*cm])
    t.setStyle(TableStyle([
        ("FONTNAME",      (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE",      (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    elements.append(t)
    elements.append(Spacer(1, 0.4*cm))

    headers = [["#", "Concepto", "Horas", "Tarifa/Hora", "Total"]]
    items = [
        ["1", "Diseño de identidad corporativa\nLogo + manual de marca",
         "40", "$85.000", "$3.400.000"],
        ["2", "Diseño material impreso\nBrochure, tarjetas, papelería",
         "25", "$75.000", "$1.875.000"],
        ["3", "Diseño digital\nPosts redes sociales (20 piezas)",
         "16", "$70.000", "$1.120.000"],
    ]
    t2 = Table(headers + items,
               colWidths=[1*cm, 9*cm, 1.5*cm, 2.5*cm, 2.5*cm])
    t2.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, 0), colors.darkgreen),
        ("TEXTCOLOR",     (0, 0), (-1, 0), colors.white),
        ("FONTNAME",      (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE",      (0, 0), (-1, -1), 8),
        ("GRID",          (0, 0), (-1, -1), 0.5, colors.grey),
        ("ALIGN",         (2, 0), (-1, -1), "RIGHT"),
        ("ROWBACKGROUNDS",(0, 1), (-1, -1), [colors.white, colors.lightgrey]),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    elements.append(t2)
    elements.append(Spacer(1, 0.3*cm))

    totales = [
        ["", "", "Subtotal:", "$6.395.000"],
        ["", "", "IVA (19%):", "$1.215.050"],
        ["", "", "TOTAL:",     "$7.610.050"],
    ]
    t3 = Table(totales, colWidths=[1*cm, 9*cm, 3.5*cm, 2.5*cm])
    t3.setStyle(TableStyle([
        ("FONTNAME",   (2, 0), (2, -1), "Helvetica-Bold"),
        ("FONTSIZE",   (0, 0), (-1, -1), 9),
        ("ALIGN",      (2, 0), (-1, -1), "RIGHT"),
        ("BACKGROUND", (2, 2), (3, 2), colors.darkgreen),
        ("TEXTCOLOR",  (2, 2), (3, 2), colors.white),
    ]))
    elements.append(t3)
    elements.append(Spacer(1, 0.5*cm))
    elements.append(HRFlowable(width="100%", thickness=1, color=colors.grey))
    elements.append(Paragraph(
        "Resolución DIAN No. 18764000445123 del 05/03/2023", small))
    doc.build(elements)
    print("  ✓ factura_002.pdf")


def build_contrato():
    doc = SimpleDocTemplate(
        str(OUT / "contrato_servicios_001.pdf"),
        pagesize=letter,
        rightMargin=2.5*cm, leftMargin=2.5*cm,
        topMargin=2*cm,     bottomMargin=2*cm,
    )
    styles = getSampleStyleSheet()
    title  = ParagraphStyle("title", parent=styles["Normal"],
                             fontName="Helvetica-Bold", fontSize=13,
                             alignment=TA_CENTER, spaceAfter=10)
    bold   = ParagraphStyle("bold", parent=styles["Normal"],
                             fontName="Helvetica-Bold")
    body   = ParagraphStyle("body", parent=styles["Normal"],
                             fontSize=9, leading=14)
    clause = ParagraphStyle("clause", parent=styles["Normal"],
                             fontName="Helvetica-Bold",
                             fontSize=9, spaceAfter=4)

    elements = []
    elements.append(Paragraph("CONTRATO DE PRESTACIÓN DE SERVICIOS", title))
    elements.append(Paragraph("No. CPS-2024-0089", title))
    elements.append(Spacer(1, 0.3*cm))
    elements.append(Paragraph("PARTES CONTRATANTES", bold))
    elements.append(Spacer(1, 0.2*cm))
    elements.append(Paragraph(
        "<b>CONTRATANTE:</b> FUNDACIÓN EDUCATIVA INTEGRAL, "
        "NIT 860.023.451-5, Carrera 15 No. 93-75, Bogotá D.C., "
        "representada por MARÍA FERNANDA OSPINA REYES, "
        "C.C. 52.456.789.", body))
    elements.append(Spacer(1, 0.2*cm))
    elements.append(Paragraph(
        "<b>CONTRATISTA:</b> CARLOS ANDRÉS MENDOZA VILLA, "
        "C.C. 79.654.321, Ingeniería de Sistemas, "
        "Mat. Prof. No. 45.678.", body))
    elements.append(Spacer(1, 0.3*cm))

    clausulas = [
        ("PRIMERA - OBJETO",
         "Desarrollo de software y consultoría tecnológica para "
         "sistema de gestión académica con módulos de registro, "
         "asistencia, calificaciones y reportes."),
        ("SEGUNDA - VALOR",
         "Valor total DOCE MILLONES DE PESOS ($12.000.000 COP), "
         "pagaderos: 40% inicio, 30% al 50% de avance, "
         "30% en entrega final."),
        ("TERCERA - PLAZO",
         "CUATRO (4) MESES desde el 01 de abril de 2024 "
         "hasta el 31 de julio de 2024."),
        ("CUARTA - LUGAR",
         "Servicios remotos y presenciales cuando se requiera en "
         "Carrera 15 No. 93-75, Bogotá D.C."),
    ]
    for titulo, texto in clausulas:
        elements.append(Paragraph(titulo, clause))
        elements.append(Paragraph(texto, body))
        elements.append(Spacer(1, 0.3*cm))

    elements.append(Spacer(1, 0.5*cm))
    elements.append(Paragraph(
        "Firmado en Bogotá D.C., el 01 de abril de 2024.", body))
    elements.append(Spacer(1, 1.5*cm))

    firmas = [
        ["_______________________", "_______________________"],
        ["CONTRATANTE",            "CONTRATISTA"],
        ["María Fernanda Ospina",  "Carlos Andrés Mendoza"],
        ["C.C. 52.456.789",        "C.C. 79.654.321"],
    ]
    t = Table(firmas, colWidths=[8*cm, 8*cm])
    t.setStyle(TableStyle([
        ("ALIGN",    (0, 0), (-1, -1), "CENTER"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
    ]))
    elements.append(t)
    doc.build(elements)
    print("  ✓ contrato_servicios_001.pdf")


if __name__ == "__main__":
    print("Generando PDFs de prueba...")
    build_factura_1()
    build_factura_2()
    build_contrato()
    print(f"\n✓ 3 PDFs en: {OUT.resolve()}")