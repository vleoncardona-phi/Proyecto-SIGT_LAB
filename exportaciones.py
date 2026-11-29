"""
exportaciones.py - Exportación de reportes de SIGT-LAB.

Autores: Julián, Ana, Valeria, Emmanuel

Funciones:
    exportar_reporte_json(datos_paciente, ruta_salida)  -> reporte JSON
    exportar_resumen_txt(datos_paciente, ruta_salida)   -> informe impreso en TXT
    exportar_orden_xml(datos_muestra, ruta_salida)      -> orden HL7/FHIR ServiceRequest en XML
    leer_orden_xml(ruta_xml)                            -> diccionario con los datos de la orden

Las rutas por defecto apuntan a la carpeta datos/ del proyecto, sin depender
de desde dónde se ejecute el programa.

Use help(exportaciones) para ver esta descripción.
"""

import datetime
import json
import os
import xml.etree.ElementTree as ET
from decimal import Decimal

CARPETA_BASE = os.path.dirname(os.path.abspath(__file__))
CARPETA_DATOS = os.path.join(CARPETA_BASE, "datos")


def _serializar_extra(obj):
    """
    Convierte a JSON los tipos que json no maneja por sí solo:
    Decimal (CMI de MySQL) -> float; date/datetime -> texto ISO; cualquier otro -> str.
    """
    if isinstance(obj, Decimal):
        return float(obj)
    if isinstance(obj, (datetime.date, datetime.datetime)):
        return obj.isoformat()
    return str(obj)


def _crear_carpeta_de(ruta):
    """Crea la carpeta de una ruta si no existe."""
    directorio = os.path.dirname(ruta)
    if directorio:
        os.makedirs(directorio, exist_ok=True)


def exportar_reporte_json(datos_paciente, ruta_salida=os.path.join(CARPETA_DATOS, "reporte_paciente.json")):
    """
    Exporta la información consolidada de un paciente y su muestra a JSON.

    Retorna:
        bool: True si se escribió el archivo, False si hubo error.
    """
    if not isinstance(datos_paciente, dict):
        print("Error: 'datos_paciente' debe ser un diccionario válido.")
        return False

    try:
        _crear_carpeta_de(ruta_salida)
        with open(ruta_salida, "w", encoding="utf-8") as archivo:
            json.dump(datos_paciente, archivo, indent=4, ensure_ascii=False, default=_serializar_extra)
        print(f"Reporte JSON generado exitosamente en: '{ruta_salida}'")
        return True
    except (OSError, TypeError, ValueError) as error:
        print(f"Error crítico al exportar reporte JSON en '{ruta_salida}': {error}")
        return False


def exportar_resumen_txt(datos_paciente, ruta_salida=os.path.join(CARPETA_DATOS, "resumen_paciente.txt")):
    """
    Genera un informe en texto plano con datos del paciente, la muestra, la alerta
    MDR, el antibiograma (CMI) y las notas de incubación.

    Lee las llaves de MySQL (servicio_hospitalario, microorganismo_aislado, tincion_gram)
    y, si no existen, los nombres cortos (servicio, microorganismo, gram).

    Retorna:
        bool: True si se escribió el archivo, False si hubo error.
    """
    if not isinstance(datos_paciente, dict):
        print("Error: 'datos_paciente' debe ser un diccionario válido.")
        return False

    try:
        _crear_carpeta_de(ruta_salida)
        fecha_actual = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        with open(ruta_salida, "w", encoding="utf-8") as f:
            f.write("======================================================================\n")
            f.write("        SIGT-LAB | SISTEMA DE TRAZABILIDAD MICROBIOLÓGICA             \n")
            f.write("             INFORME CLÍNICO IMPRESO DE MICROBIOLOGÍA                 \n")
            f.write("======================================================================\n")
            f.write(f"Fecha de Emisión: {fecha_actual}\n")
            f.write("----------------------------------------------------------------------\n\n")

            # Sección 1: Paciente
            info_pac = datos_paciente.get("paciente") or {}
            f.write("[1. DATOS DEL PACIENTE]\n")
            f.write(f"  • ID Paciente      : {info_pac.get('id_paciente', 'N/A')}\n")
            f.write(f"  • Nombre Completo  : {info_pac.get('nombre', 'N/A')}\n")
            f.write(f"  • Edad             : {info_pac.get('edad', 'N/A')} años\n")
            f.write(f"  • Servicio Hospital: {info_pac.get('servicio_hospitalario') or info_pac.get('servicio', 'N/A')}\n\n")

            # Sección 2: Muestra y aislamiento
            info_mue = datos_paciente.get("muestra") or {}
            f.write("[2. DATOS DE LA MUESTRA E AISLAMIENTO]\n")
            f.write(f"  • Código Muestra   : {info_mue.get('id_muestra', 'N/A')}\n")
            f.write(f"  • Tipo de Muestra  : {info_mue.get('tipo_muestra', 'N/A')}\n")
            f.write(f"  • Microorganismo   : {info_mue.get('microorganismo_aislado') or info_mue.get('microorganismo', 'N/A')}\n")
            f.write(f"  • Tinción Gram     : {info_mue.get('tincion_gram') or info_mue.get('gram', 'N/A')}\n")
            f.write(f"  • Fecha Aislamiento: {info_mue.get('fecha_aislamiento', 'N/A')}\n\n")

            # Sección 3: Alerta MDR
            alerta = datos_paciente.get("alerta_mdr") or {}
            f.write("[3. EVALUACIÓN DE RESISTENCIA Y ALERTAS]\n")
            if alerta.get("es_mdr", False):
                f.write("ALERTA CRÍTICA: CEPA MULTIDROGORESISTENTE (MDR) DETECTADA\n")
                f.write(f"  • Detalle Alerta   : {alerta.get('mensaje_alerta') or alerta.get('mensaje', 'Resistencia a >=3 familias')}\n")
            else:
                f.write("Estado          : Cepa No MDR / Resistencia dentro de límites bajo control.\n")
            for advertencia in alerta.get("advertencias", []) or []:
                f.write(f"  • Advertencia      : {advertencia}\n")
            f.write("\n")

            # Sección 4: Antibiograma (CMI)
            antibiograma = datos_paciente.get("antibiograma") or []
            f.write("[4. RESULTADOS DE ANTIBIOGRAMA (CMI)]\n")
            if antibiograma and isinstance(antibiograma, list):
                f.write(f"  {'Antibiótico':<25} | {'CMI (µg/mL)':<12} | {'Interpretación':<15}\n")
                f.write("  " + "-" * 58 + "\n")
                for item in antibiograma:
                    anti = str(item.get("antibiotico", "N/A"))[:24]
                    cmi = str(item.get("cmi_ug_ml", "N/A"))
                    inter = str(item.get("interpretacion", "N/A"))
                    f.write(f"  {anti:<25} | {cmi:<12} | {inter:<15}\n")
            else:
                f.write("  • No hay registros de antibiograma cargados.\n")

            # Sección 5: Notas de morfología e incubación (MongoDB)
            notas = datos_paciente.get("notas_microbiologia") or []
            if notas:
                f.write("\n[5. OBS. DE MORFOLOGÍA E INCUBACIÓN]\n")
                for i, n in enumerate(notas, 1):
                    condiciones = n.get("condiciones_incubacion") or {}
                    temperatura = condiciones.get("temperatura_c", n.get("temperatura_c", "N/A"))
                    f.write(f"  Nota #{i}: {n.get('observacion_microscopia', 'N/A')} "
                            f"(Temp: {temperatura}°C)\n")

            f.write("\n======================================================================\n")
            f.write("            FIN DEL INFORME - SIGT-LAB COMITÉ DE INFECCIONES           \n")
            f.write("======================================================================\n")

        print(f"Resumen TXT generado exitosamente en: '{ruta_salida}'")
        return True
    except (OSError, TypeError, ValueError, AttributeError) as error:
        print(f"Error al exportar resumen TXT en '{ruta_salida}': {error}")
        return False


def exportar_orden_xml(datos_muestra, ruta_salida=os.path.join(CARPETA_DATOS, "orden_servicio.xml")):
    """
    Genera una orden de laboratorio con la estructura HL7/FHIR ServiceRequest simplificada.

    Parámetros (claves de datos_muestra): id_muestra, status, tipo_muestra, id_paciente,
    fecha_aislamiento, medico_solicitante. Las que falten usan un valor por defecto.

    Retorna:
        bool: True si se escribió el XML, False si hubo error.
    """
    if not isinstance(datos_muestra, dict):
        print("Error: 'datos_muestra' debe ser un diccionario válido.")
        return False

    try:
        _crear_carpeta_de(ruta_salida)

        root = ET.Element("ServiceRequest", {"version": "4.0.1"})

        ET.SubElement(root, "id").set("value", str(datos_muestra.get("id_muestra", "MUE_2026_001")))
        ET.SubElement(root, "status").set("value", str(datos_muestra.get("status", "active")))
        ET.SubElement(root, "intent").set("value", "order")

        category_elem = ET.SubElement(root, "category")
        cat_coding = ET.SubElement(category_elem, "coding")
        ET.SubElement(cat_coding, "display").set("value", "Microbiology Laboratory Order")

        code_elem = ET.SubElement(root, "code")
        ET.SubElement(code_elem, "text").set("value", str(datos_muestra.get("tipo_muestra", "Hemocultivo")))

        subject_elem = ET.SubElement(root, "subject")
        ET.SubElement(subject_elem, "reference").set(
            "value", f"Patient/{datos_muestra.get('id_paciente', 'PAC_1001')}")

        ET.SubElement(root, "occurrenceDateTime").set(
            "value", str(datos_muestra.get("fecha_aislamiento", datetime.date.today().isoformat())))

        requester_elem = ET.SubElement(root, "requester")
        ET.SubElement(requester_elem, "display").set(
            "value", str(datos_muestra.get("medico_solicitante", "Dr. Infectólogo de Turno")))

        tree = ET.ElementTree(root)
        ET.indent(tree, space="  ")
        tree.write(ruta_salida, encoding="utf-8", xml_declaration=True)

        print(f"Orden XML HL7/FHIR generada exitosamente en: '{ruta_salida}'")
        return True
    except (OSError, TypeError, ValueError) as error:
        print(f"Error al exportar orden XML HL7/FHIR en '{ruta_salida}': {error}")
        return False


def leer_orden_xml(ruta_xml):
    """
    Lee una orden ServiceRequest en XML y devuelve sus datos clave.

    Retorna:
        dict | None: id_muestra, status, id_paciente, tipo_muestra, fecha_orden,
        medico_solicitante ('N/A' si falta algún dato). None si el archivo no existe
        o el XML no es válido.
    """
    if not os.path.exists(ruta_xml):
        print(f"El archivo XML '{ruta_xml}' no existe.")
        return None

    try:
        tree = ET.parse(ruta_xml)
        root = tree.getroot()

        for elem in root.iter():
            if "}" in elem.tag:
                elem.tag = elem.tag.split("}", 1)[1]

        def valor_de(ruta):
            nodo = root.find(ruta)
            if nodo is not None and "value" in nodo.attrib:
                return nodo.attrib["value"]
            return "N/A"

        orden_dict = {
            "id_muestra": valor_de("id"),
            "status": valor_de("status"),
            "id_paciente": valor_de("subject/reference"),
            "tipo_muestra": valor_de("code/text"),
            "fecha_orden": valor_de("occurrenceDateTime"),
            "medico_solicitante": valor_de("requester/display"),
        }

        print(f"Orden XML '{ruta_xml}' leída e interpretada correctamente.")
        return orden_dict

    except ET.ParseError as error:
        print(f"Error de sintaxis XML en '{ruta_xml}': {error}")
        return None
    except OSError as error:
        print(f"Error inesperado al leer el archivo XML '{ruta_xml}': {error}")
        return None
