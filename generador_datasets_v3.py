"""
generador_datasets_v3.py - Generador automatizado de datasets clínicos y casos QA de SIGT-LAB.

Autores: Julián, Ana, Valeria, Emmanuel

Genera los archivos de prueba coherentes con MySQL, MongoDB y analisis.py:
    - datos/puntos_corte.json           (formato híbrido: bloques por microorganismo + respaldo plano CLSI)
    - datos/pacientes.csv               (ENUM UCI, Urgencias, Hospitalizacion; edad 0-120)
    - datos/muestras.csv                (ENUM exactos MySQL y usuarios válidos)
    - datos/antibiogramas.csv           (perfiles MDR, no-MDR, MRSA e intermedios coherentes con CLSI)
    - datos/notas_microbiologia.json    (incluye condiciones_incubacion, olor y etiquetas)
    - datos/archivos_adjuntos.json      (imágenes Gram, MALDI-TOF y fotometría)
    - datos/telemetria_incubadora.json  (serie cronológica 6h, 12h, 18h compatible con calcular_tendencia)
    - pruebas/casos_invalidos_qa.csv    (filas trampa aisladas para documentación de QA #3)

Use help(generador_datasets_v3) para ver esta descripción.
"""

import csv
import json
import os

CARPETA_BASE = os.path.dirname(os.path.abspath(__file__))
CARPETA_DATOS = os.path.join(CARPETA_BASE, "datos")
CARPETA_PRUEBAS = os.path.join(CARPETA_BASE, "pruebas")

FUENTE_CLSI = "CLSI M100 (34th-36th Ed.) - Referencia académica SIGT-LAB"

# Puntos de corte clínicos por microorganismo en µg/mL: S <= sensible_max, R >= resistente_min
PUNTOS_CORTE_CLSI = {
    "Pseudomonas aeruginosa": {
        "Ceftazidima": {
            "familia": "Cefalosporinas",
            "sensible_max": 8.0,
            "resistente_min": 32.0,
            "fuente": f"{FUENTE_CLSI} (P. aeruginosa)",
        },
        "Ciprofloxacina": {
            "familia": "Fluoroquinolonas",
            "sensible_max": 0.5,
            "resistente_min": 2.0,
            "fuente": f"{FUENTE_CLSI} (P. aeruginosa)",
        },
        "Meropenem": {
            "familia": "Carbapenemicos",
            "sensible_max": 2.0,
            "resistente_min": 8.0,
            "fuente": f"{FUENTE_CLSI} (P. aeruginosa)",
        },
        "Amikacina": {
            "familia": "Aminoglucosidos",
            "sensible_max": 16.0,
            "resistente_min": 64.0,
            "fuente": f"{FUENTE_CLSI} (P. aeruginosa)",
        },
    },
    "Escherichia coli": {
        "Ceftriaxona": {
            "familia": "Cefalosporinas",
            "sensible_max": 1.0,
            "resistente_min": 4.0,
            "fuente": f"{FUENTE_CLSI} (Enterobacterales)",
        },
        "Meropenem": {
            "familia": "Carbapenemicos",
            "sensible_max": 1.0,
            "resistente_min": 4.0,
            "fuente": f"{FUENTE_CLSI} (Enterobacterales)",
        },
        "Ciprofloxacina": {
            "familia": "Fluoroquinolonas",
            "sensible_max": 0.25,
            "resistente_min": 1.0,
            "fuente": f"{FUENTE_CLSI} (Enterobacterales)",
        },
        "Gentamicina": {
            "familia": "Aminoglucosidos",
            "sensible_max": 4.0,
            "resistente_min": 16.0,
            "fuente": f"{FUENTE_CLSI} (Enterobacterales)",
        },
    },
    "Staphylococcus aureus": {
        "Oxacilina": {
            "familia": "Penicilinas",
            "sensible_max": 2.0,
            "resistente_min": 4.0,
            "fuente": f"{FUENTE_CLSI} (S. aureus - control MRSA)",
        },
        "Vancomicina": {
            "familia": "Glicopeptidos",
            "sensible_max": 2.0,
            "resistente_min": 16.0,
            "fuente": f"{FUENTE_CLSI} (S. aureus)",
        },
        "Linezolid": {
            "familia": "Oxazolidinonas",
            "sensible_max": 4.0,
            "resistente_min": 8.0,
            "fuente": f"{FUENTE_CLSI} (S. aureus)",
        },
    },
    "Klebsiella pneumoniae": {
        "Ceftriaxona": {
            "familia": "Cefalosporinas",
            "sensible_max": 1.0,
            "resistente_min": 4.0,
            "fuente": f"{FUENTE_CLSI} (Enterobacterales)",
        },
        "Ciprofloxacina": {
            "familia": "Fluoroquinolonas",
            "sensible_max": 0.25,
            "resistente_min": 1.0,
            "fuente": f"{FUENTE_CLSI} (Enterobacterales)",
        },
        "Meropenem": {
            "familia": "Carbapenemicos",
            "sensible_max": 1.0,
            "resistente_min": 4.0,
            "fuente": f"{FUENTE_CLSI} (Enterobacterales)",
        },
    },
}

# Respaldo general en nivel plano para consultas sin microorganismo o cepas nuevas
PUNTOS_CORTE_GENERALES = {
    "Ceftazidima": {
        "familia": "Cefalosporinas",
        "sensible_max": 8.0,
        "resistente_min": 32.0,
        "fuente": f"{FUENTE_CLSI} (General / P. aeruginosa)",
    },
    "Ciprofloxacina": {
        "familia": "Fluoroquinolonas",
        "sensible_max": 0.5,
        "resistente_min": 2.0,
        "fuente": f"{FUENTE_CLSI} (General / P. aeruginosa)",
    },
    "Meropenem": {
        "familia": "Carbapenemicos",
        "sensible_max": 2.0,
        "resistente_min": 8.0,
        "fuente": f"{FUENTE_CLSI} (General / P. aeruginosa)",
    },
    "Ceftriaxona": {
        "familia": "Cefalosporinas",
        "sensible_max": 1.0,
        "resistente_min": 4.0,
        "fuente": f"{FUENTE_CLSI} (General / Enterobacterales)",
    },
    "Oxacilina": {
        "familia": "Penicilinas",
        "sensible_max": 2.0,
        "resistente_min": 4.0,
        "fuente": f"{FUENTE_CLSI} (General / S. aureus)",
    },
    "Penicilina": {
        "familia": "Penicilinas",
        "sensible_max": 0.12,
        "resistente_min": 0.25,
        "fuente": f"{FUENTE_CLSI} (General)",
    },
    "Gentamicina": {
        "familia": "Aminoglucosidos",
        "sensible_max": 4.0,
        "resistente_min": 16.0,
        "fuente": f"{FUENTE_CLSI} (General)",
    },
    "Amikacina": {
        "familia": "Aminoglucosidos",
        "sensible_max": 16.0,
        "resistente_min": 64.0,
        "fuente": f"{FUENTE_CLSI} (General)",
    },
    "Vancomicina": {
        "familia": "Glicopeptidos",
        "sensible_max": 2.0,
        "resistente_min": 16.0,
        "fuente": f"{FUENTE_CLSI} (General / S. aureus)",
    },
    "Linezolid": {
        "familia": "Oxazolidinonas",
        "sensible_max": 4.0,
        "resistente_min": 8.0,
        "fuente": f"{FUENTE_CLSI} (General / S. aureus)",
    },
}


def construir_puntos_corte_hibrido():
    """
    Combina los bloques por microorganismo y las entradas generales planas en un
    único diccionario compatible con todas las búsquedas de analisis.py.

    Retorna:
        dict: Tabla híbrida lista para guardarse en datos/puntos_corte.json.
    """
    tabla = {}
    tabla.update(PUNTOS_CORTE_CLSI)
    tabla.update(PUNTOS_CORTE_GENERALES)
    return tabla


def clasificar_cmi_clsi(microorganismo, antibiotico, cmi):
    """
    Clasifica una CMI según la tabla CLSI del microorganismo indicado.

    Parámetros:
        microorganismo (str): Nombre del microorganismo en PUNTOS_CORTE_CLSI.
        antibiotico (str): Nombre del antibiótico evaluado.
        cmi (float): Concentración Mínima Inhibitoria en µg/mL.

    Retorna:
        tuple[str, str]: (familia, interpretacion) donde interpretacion es
        'Sensible', 'Intermedio' o 'Resistente'.
    """
    reglas_mo = PUNTOS_CORTE_CLSI[microorganismo]
    regla = reglas_mo[antibiotico]
    if cmi <= regla["sensible_max"]:
        interp = "Sensible"
    elif cmi >= regla["resistente_min"]:
        interp = "Resistente"
    else:
        interp = "Intermedio"
    return regla["familia"], interp


def _escribir_csv(ruta, columnas, filas):
    """Escribe una lista de diccionarios en un archivo CSV UTF-8 creando su carpeta si falta."""
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, mode="w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=columnas)
        escritor.writeheader()
        escritor.writerows(filas)


def _escribir_json(ruta, datos, sobrescribir=True):
    """Escribe un archivo JSON UTF-8; respeta archivos previos si sobrescribir=False."""
    if not sobrescribir and os.path.exists(ruta):
        print(f"  [OMITIDO] '{os.path.relpath(ruta, CARPETA_BASE)}' ya existe")
        return
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, mode="w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=2)


def construir_datasets_mysql():
    """
    Construye los datasets coherentes de pacientes, muestras y antibiogramas
    para precargar en MySQL (incluye casos MDR, no-MDR, MRSA, Intermedio y multisensible).

    Retorna:
        tuple[list[dict], list[dict], list[dict]]: (pacientes, muestras, antibiogramas).
    """
    pacientes = [
        {"id_paciente": "PAC_1001", "nombre": "Carlos Andrés Mejía", "edad": 67, "servicio_hospitalario": "UCI"},
        {"id_paciente": "PAC_1002", "nombre": "María Fernanda Gómez", "edad": 34, "servicio_hospitalario": "Urgencias"},
        {"id_paciente": "PAC_1003", "nombre": "Jorge Eliécer Ríos", "edad": 58, "servicio_hospitalario": "Hospitalizacion"},
        {"id_paciente": "PAC_1004", "nombre": "Lucía Valentina Castro", "edad": 72, "servicio_hospitalario": "UCI"},
        {"id_paciente": "PAC_1005", "nombre": "Andrés Felipe Morales", "edad": 29, "servicio_hospitalario": "Urgencias"},
    ]

    muestras = [
        {
            "id_muestra": "MUE_2026_041",
            "id_paciente": "PAC_1001",
            "id_usuario": "usr_bacteriologo1",
            "tipo_muestra": "Sangre/Hemocultivo",
            "microorganismo_aislado": "Pseudomonas aeruginosa",
            "tincion_gram": "Negativo",
            "fecha_aislamiento": "2026-11-10",
        },
        {
            "id_muestra": "MUE_2026_042",
            "id_paciente": "PAC_1002",
            "id_usuario": "usr_bacteriologo2",
            "tipo_muestra": "Orina",
            "microorganismo_aislado": "Escherichia coli",
            "tincion_gram": "Negativo",
            "fecha_aislamiento": "2026-11-12",
        },
        {
            "id_muestra": "MUE_2026_043",
            "id_paciente": "PAC_1003",
            "id_usuario": "usr_bacteriologo1",
            "tipo_muestra": "Esputo",
            "microorganismo_aislado": "Staphylococcus aureus",
            "tincion_gram": "Positivo",
            "fecha_aislamiento": "2026-11-14",
        },
        {
            "id_muestra": "MUE_2026_044",
            "id_paciente": "PAC_1004",
            "id_usuario": "usr_bacteriologo2",
            "tipo_muestra": "Liquido Cefalorraquideo",
            "microorganismo_aislado": "Klebsiella pneumoniae",
            "tincion_gram": "Negativo",
            "fecha_aislamiento": "2026-11-16",
        },
        {
            "id_muestra": "MUE_2026_045",
            "id_paciente": "PAC_1005",
            "id_usuario": "usr_bacteriologo1",
            "tipo_muestra": "Orina",
            "microorganismo_aislado": "Escherichia coli",
            "tincion_gram": "Negativo",
            "fecha_aislamiento": "2026-11-18",
        },
    ]

    mo_por_muestra = {m["id_muestra"]: m["microorganismo_aislado"] for m in muestras}

    # Lecturas crudas: (id_muestra, antibiotico, cmi_ug_ml)
    lecturas_cmi = [
        # MUE_2026_041: Caso enunciado MDR (3 familias Resistentes -> dispara alerta MDR)
        ("MUE_2026_041", "Ceftazidima", 32.0),
        ("MUE_2026_041", "Ciprofloxacina", 4.0),
        ("MUE_2026_041", "Meropenem", 8.0),
        # MUE_2026_042: Control no MDR (1 familia Resistente, 1 Sensible -> sin alerta MDR)
        ("MUE_2026_042", "Ceftriaxona", 16.0),
        ("MUE_2026_042", "Meropenem", 0.5),
        # MUE_2026_043: Control MRSA (1 familia Resistente -> sin alerta MDR)
        ("MUE_2026_043", "Oxacilina", 8.0),
        ("MUE_2026_043", "Vancomicina", 1.0),
        # MUE_2026_044: Caso con Intermedio (verifica que 'Intermedio' NO sume a MDR)
        ("MUE_2026_044", "Ceftriaxona", 8.0),
        ("MUE_2026_044", "Ciprofloxacina", 0.5),
        ("MUE_2026_044", "Meropenem", 0.25),
        # MUE_2026_045: Cepa multisensible comunitaria
        ("MUE_2026_045", "Ciprofloxacina", 0.125),
        ("MUE_2026_045", "Gentamicina", 1.0),
    ]

    antibiogramas = []
    for idx, (id_mue, anti, cmi) in enumerate(lecturas_cmi, start=1):
        familia, interp = clasificar_cmi_clsi(mo_por_muestra[id_mue], anti, cmi)
        antibiogramas.append({
            "id_antibiograma": idx,
            "id_muestra": id_mue,
            "antibiotico": anti,
            "familia_antibiotico": familia,
            "cmi_ug_ml": cmi,
            "interpretacion": interp,
        })

    return pacientes, muestras, antibiogramas


def construir_datasets_mongo():
    """
    Construye los documentos de las 3 colecciones de MongoDB: notas_microbiologia,
    archivos_adjuntos y telemetria_incubadora, vinculados a las muestras de MySQL.

    Retorna:
        tuple[list[dict], list[dict], list[dict]]: (notas, adjuntos, telemetria).
    """
    notas = [
        {
            "id_nota": "NOT_BAC_882",
            "id_muestra": "MUE_2026_041",
            "id_usuario": "usr_bacteriologo1",
            "fecha_registro": "2026-11-10",
            "observacion_microscopia": (
                "Bacilos Gram negativos rectos no fermentadores, oxidasa positivos, con pigmento "
                "difusible piocianina y olor característico a uvas/tortilla de maíz. Sospecha alta MDR."
            ),
            "olor_caracteristico": "Aromático dulce (similar a uvas)",
            "etiquetas": ["UCI", "MDR_Sospecha", "Alerta_Epidemiologica", "Gram_Negativo"],
            "morfologia_colonia": {"color": "Verde azulado metálico", "hemolisis": "Beta", "borde": "Irregular"},
            "condiciones_incubacion": {"temperatura_c": 37.0, "tiempo_horas": 24.0, "ambiente": "Aerobio"},
        },
        {
            "id_nota": "NOT_BAC_883",
            "id_muestra": "MUE_2026_042",
            "id_usuario": "usr_bacteriologo2",
            "fecha_registro": "2026-11-12",
            "observacion_microscopia": (
                "Bacilos Gram negativos fermentadores de lactosa en agar MacConkey, indol positivos. "
                "Perfil compatible con BLEE pero conservando sensibilidad completa a carbapenémicos."
            ),
            "olor_caracteristico": "Fétido indólico",
            "etiquetas": ["Urgencias", "BLEE_Positivo", "Control_No_MDR"],
            "morfologia_colonia": {"color": "Rosado intenso", "hemolisis": "Gamma", "borde": "Entero"},
            "condiciones_incubacion": {"temperatura_c": 35.5, "tiempo_horas": 18.0, "ambiente": "Aerobio"},
        },
        {
            "id_nota": "NOT_BAC_884",
            "id_muestra": "MUE_2026_043",
            "id_usuario": "usr_bacteriologo1",
            "fecha_registro": "2026-11-14",
            "observacion_microscopia": (
                "Cocos Gram positivos agrupados en racimos, catalasa y coagulasa positivos. Abundantes "
                "polimorfonucleares. Fenotipo resistente a meticilina/oxacilina (MRSA), requiere aislamiento."
            ),
            "olor_caracteristico": "Ligeramente rancio",
            "etiquetas": ["Hospitalizacion", "MRSA", "Aislamiento_Contacto", "Gram_Positivo"],
            "morfologia_colonia": {"color": "Dorado / Amarillo", "hemolisis": "Beta", "borde": "Entero"},
            "condiciones_incubacion": {"temperatura_c": 36.5, "tiempo_horas": 24.0, "ambiente": "Aerobio"},
        },
    ]

    adjuntos = [
        {
            "id_archivo": "IMG_9012",
            "id_muestra": "MUE_2026_041",
            "fecha": "2026-11-10",
            "ruta_archivo": "/uploads/laboratorio/2026/gram_pseudomonas_041.jpg",
            "tipo": "imagen_microscopio",
            "descripcion": "Fotografía de tinción de Gram 100x con aceite de inmersión (bacilos Gram negativos).",
            "metadatos": {"resolucion": "1920x1080", "aumento": "100x", "microscopio_id": "MIC-BIO-03"},
        },
        {
            "id_archivo": "ESP_9013",
            "id_muestra": "MUE_2026_043",
            "fecha": "2026-11-14",
            "ruta_archivo": "/uploads/laboratorio/2026/maldi_staph_043.mzml",
            "tipo": "espectro_maldi",
            "descripcion": "Captura de espectrometría MALDI-TOF confirmatoria de Staphylococcus aureus.",
            "metadatos": {"score_confianza": 2.36, "equipo_id": "MALDI-BIO-01", "rango_mz": "2000-20000"},
        },
        {
            "id_archivo": "FOT_9014",
            "id_muestra": "MUE_2026_042",
            "fecha": "2026-11-12",
            "ruta_archivo": "/uploads/laboratorio/2026/turbidez_ecoli_042.csv",
            "tipo": "analisis_fotometrico",
            "descripcion": "Curva nefelométrica McFarland 0.5 previo a montaje de microdilución en caldo.",
            "metadatos": {"longitud_onda_nm": 600, "absorbancia_od": 0.09, "escala_mcfarland": 0.5},
        },
    ]

    telemetria = [
        {
            "id_registro": "TEL_041_06H",
            "id_muestra": "MUE_2026_041",
            "fecha_hora": "2026-11-10T06:00:00",
            "tiempo_horas": 6,
            "crecimiento": 1500,
            "temperatura_c": 37.0,
            "co2_pct": 5.0,
            "humedad_pct": 85.0,
        },
        {
            "id_registro": "TEL_041_12H",
            "id_muestra": "MUE_2026_041",
            "fecha_hora": "2026-11-10T12:00:00",
            "tiempo_horas": 12,
            "crecimiento": 52000,
            "temperatura_c": 37.1,
            "co2_pct": 5.1,
            "humedad_pct": 84.6,
        },
        {
            "id_registro": "TEL_041_18H",
            "id_muestra": "MUE_2026_041",
            "fecha_hora": "2026-11-10T18:00:00",
            "tiempo_horas": 18,
            "crecimiento": 410000,
            "temperatura_c": 36.9,
            "co2_pct": 5.0,
            "humedad_pct": 85.3,
        },
    ]

    return notas, adjuntos, telemetria


def construir_casos_invalidos_qa():
    """
    Construye casos de entrada inválida aislados para documentar la prueba QA #3
    sin contaminar los datasets limpios de producción.

    Retorna:
        list[dict]: Casos trampa con la barrera de validación esperada.
    """
    return [
        {
            "id_caso": "QA3_01",
            "entidad": "pacientes",
            "campo": "edad",
            "valor_trampa": "-5",
            "fila_cruda": "PAC_ERR_01,Paciente Edad Negativa,-5,UCI",
            "barrera_activada": "validaciones.validar_entero (rango 0..120) y CHECK (edad >= 0)",
        },
        {
            "id_caso": "QA3_02",
            "entidad": "pacientes",
            "campo": "edad",
            "valor_trampa": "veinte",
            "fila_cruda": "PAC_ERR_02,Paciente Edad Texto,veinte,Urgencias",
            "barrera_activada": "validaciones.validar_entero (ValueError al convertir texto)",
        },
        {
            "id_caso": "QA3_03",
            "entidad": "muestras_cultivos",
            "campo": "fecha_aislamiento",
            "valor_trampa": "31/02/2026",
            "fila_cruda": "MUE_ERR_01,PAC_1001,usr_bacteriologo1,Orina,Escherichia coli,Negativo,31/02/2026",
            "barrera_activada": "validaciones.validar_fecha (exige AAAA-MM-DD y calendario real)",
        },
        {
            "id_caso": "QA3_04",
            "entidad": "muestras_cultivos",
            "campo": "tincion_gram",
            "valor_trampa": "No informado",
            "fila_cruda": "MUE_ERR_02,PAC_1002,usr_bacteriologo2,Esputo,Staphylococcus aureus,No informado,2026-11-18",
            "barrera_activada": "validaciones.validar_opcion y ENUM('Positivo','Negativo')",
        },
        {
            "id_caso": "QA3_05",
            "entidad": "antibiogramas",
            "campo": "cmi_ug_ml",
            "valor_trampa": "-2.5",
            "fila_cruda": "99,MUE_2026_041,Meropenem,Carbapenemicos,-2.5,Resistente",
            "barrera_activada": "validaciones.validar_flotante con estricto=True (CMI > 0)",
        },
    ]


def generar_todo(sobrescribir_puntos_corte=True):
    """
    Ejecuta la escritura completa de datasets en datos/ y pruebas/.

    Parámetros:
        sobrescribir_puntos_corte (bool): True para escribir la tabla híbrida actualizada
            en datos/puntos_corte.json; False para conservar un archivo existente.

    Retorna:
        bool: True si todos los archivos se escribieron correctamente, False si hubo error.
    """
    try:
        pacientes, muestras, antibiogramas = construir_datasets_mysql()
        notas, adjuntos, telemetria = construir_datasets_mongo()
        casos_qa = construir_casos_invalidos_qa()

        _escribir_json(
            os.path.join(CARPETA_DATOS, "puntos_corte.json"),
            construir_puntos_corte_hibrido(),
            sobrescribir=sobrescribir_puntos_corte,
        )

        _escribir_csv(
            os.path.join(CARPETA_DATOS, "pacientes.csv"),
            ["id_paciente", "nombre", "edad", "servicio_hospitalario"],
            pacientes,
        )
        _escribir_csv(
            os.path.join(CARPETA_DATOS, "muestras.csv"),
            [
                "id_muestra", "id_paciente", "id_usuario", "tipo_muestra",
                "microorganismo_aislado", "tincion_gram", "fecha_aislamiento",
            ],
            muestras,
        )
        _escribir_csv(
            os.path.join(CARPETA_DATOS, "antibiogramas.csv"),
            [
                "id_antibiograma", "id_muestra", "antibiotico",
                "familia_antibiotico", "cmi_ug_ml", "interpretacion",
            ],
            antibiogramas,
        )

        _escribir_json(os.path.join(CARPETA_DATOS, "notas_microbiologia.json"), notas)
        _escribir_json(os.path.join(CARPETA_DATOS, "archivos_adjuntos.json"), adjuntos)
        _escribir_json(os.path.join(CARPETA_DATOS, "telemetria_incubadora.json"), telemetria)

        _escribir_csv(
            os.path.join(CARPETA_PRUEBAS, "casos_invalidos_qa.csv"),
            ["id_caso", "entidad", "campo", "valor_trampa", "fila_cruda", "barrera_activada"],
            casos_qa,
        )

        print("Datasets generados exitosamente:")
        print(f"  - MySQL CSVs   : {len(pacientes)} pacientes, {len(muestras)} muestras, {len(antibiogramas)} antibiogramas.")
        print(f"  - MongoDB JSONs: {len(notas)} notas, {len(adjuntos)} adjuntos, {len(telemetria)} lecturas de telemetría.")
        print(f"  - Pruebas QA #3: {len(casos_qa)} casos trampa aislados en pruebas/casos_invalidos_qa.csv.")
        return True

    except (OSError, KeyError, ValueError) as error:
        print(f"[ERROR GENERADOR DATASETS] No se pudieron generar los archivos: {error}")
        return False


if __name__ == "__main__":
    generar_todo()
