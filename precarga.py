"""
precarga.py - Carga de datos de prueba de SIGT-LAB en MySQL y MongoDB.

Autores: Julián, Ana, Valeria, Emmanuel

Lee los archivos de datos/ y los inserta en las bases ya creadas.
    MySQL:   pacientes.csv, muestras.csv, antibiogramas.csv
    MongoDB: notas_microbiologia.json, y opcionalmente archivos_adjuntos.json
             y telemetria_incubadora.json si existen.

Requisitos:
    - Haber ejecutado esquema_mysql.sql antes (para que existan las tablas y los usuarios).
    - MySQL y MongoDB encendidos.

Características:
    - Cada fila se valida. Las filas inválidas (edad negativa, texto en un número,
      fecha imposible, tinción fuera de Positivo/Negativo, CMI <= 0) se descartan
      con un aviso [DESCARTADA] y la carga sigue.
    - Idempotente: si un registro ya existe, se omite sin error. Se puede ejecutar
      varias veces.
    - Las interpretaciones de CMI se calculan con analisis.interpretar_cmi
      (puntos de corte de datos/puntos_corte.json).

Uso:
    python precarga.py
Use help(precarga) para ver esta descripción.
"""

import csv
import json
import os

from mysql.connector import Error as MySQLError
from pymongo.errors import PyMongoError

import validaciones as val
from conexion_db import conectar_mysql, cerrar_mysql, conectar_mongo, cerrar_mongo

try:
    import analisis as an
except ImportError:
    an = None

CARPETA_BASE = os.path.dirname(os.path.abspath(__file__))
CARPETA_DATOS = os.path.join(CARPETA_BASE, "datos")

SERVICIOS_VALIDOS = ["UCI", "Urgencias", "Hospitalizacion"]
TIPOS_MUESTRA_VALIDOS = ["Sangre/Hemocultivo", "Orina", "Esputo", "Liquido Cefalorraquideo"]
GRAM_VALIDOS = ["Positivo", "Negativo"]
INTERPRETACIONES_VALIDAS = ["Sensible", "Intermedio", "Resistente"]
USUARIO_POR_DEFECTO = "usr_bacteriologo1"

# Equivalencias del CSV (sin distinguir mayúsculas) -> valor exacto del ENUM de MySQL
EQUIVALENCIAS_TIPO_MUESTRA = {
    "sangre": "Sangre/Hemocultivo",
    "hemocultivo": "Sangre/Hemocultivo",
    "orina": "Orina",
    "esputo": "Esputo",
    "lcr": "Liquido Cefalorraquideo",
    "liquido cefalorraquideo": "Liquido Cefalorraquideo",
    "líquido cefalorraquídeo": "Liquido Cefalorraquideo",
}
for _valor_enum in TIPOS_MUESTRA_VALIDOS:
    EQUIVALENCIAS_TIPO_MUESTRA[_valor_enum.lower()] = _valor_enum


# ---------------------------------------------------------------------
# Lectura de archivos
# ---------------------------------------------------------------------
def _leer_csv(nombre_archivo):
    """Devuelve las filas del CSV como diccionarios con espacios recortados. [] si no existe."""
    ruta = os.path.join(CARPETA_DATOS, nombre_archivo)
    if not os.path.exists(ruta):
        print(f"[AVISO] No se encontró datos/{nombre_archivo}. Se omite.")
        return []
    with open(ruta, mode="r", encoding="utf-8-sig", newline="") as archivo:
        return [
            {(clave or "").strip(): (valor or "").strip() for clave, valor in fila.items()}
            for fila in csv.DictReader(archivo)
        ]


def _leer_json(nombre_archivo):
    """Devuelve la lista de documentos del JSON. [] si no existe o no se puede leer."""
    ruta = os.path.join(CARPETA_DATOS, nombre_archivo)
    if not os.path.exists(ruta):
        print(f"[AVISO] No se encontró datos/{nombre_archivo}. Se omite.")
        return []
    try:
        with open(ruta, mode="r", encoding="utf-8-sig") as archivo:
            datos = json.load(archivo)
    except (json.JSONDecodeError, OSError) as error:
        print(f"[ERROR] No se pudo leer datos/{nombre_archivo}: {error}")
        return []
    if isinstance(datos, dict):
        datos = [datos]
    if not isinstance(datos, list):
        print(f"[ERROR] datos/{nombre_archivo} debe contener una lista de documentos.")
        return []
    return datos


def _registrar_descarte(resumen, origen, numero, motivo):
    """Cuenta una fila descartada y muestra el motivo en consola."""
    resumen["descartadas"] += 1
    print(f"[DESCARTADA] {origen} fila {numero}: {motivo}")


# ---------------------------------------------------------------------
# Validación y mapeo de columnas (CSV -> MySQL)
# ---------------------------------------------------------------------
def _validar_paciente(fila):
    """
    Valida una fila de pacientes.csv.
    Mapea 'servicio' -> servicio_hospitalario.

    Lanza:
        ValueError con un mensaje claro si la fila no es válida.
    """
    return {
        "id_paciente": val.validar_texto(fila.get("id_paciente"), campo="id_paciente", max_len=30),
        "nombre": val.validar_texto(fila.get("nombre"), campo="nombre", max_len=100),
        "edad": val.validar_entero(fila.get("edad"), campo="edad", minimo=0, maximo=120),
        "servicio": val.validar_opcion(
            fila.get("servicio") or fila.get("servicio_hospitalario"),
            SERVICIOS_VALIDOS,
            campo="servicio",
        ),
    }


def _validar_muestra(fila):
    """
    Valida una fila de muestras.csv.
    Mapea tipo_muestra (sangre, orina, esputo, LCR) al ENUM de MySQL,
    microorganismo -> microorganismo_aislado y asigna usr_bacteriologo1 si no trae id_usuario.

    Lanza:
        ValueError con un mensaje claro si la fila no es válida.
    """
    tipo_csv = val.validar_texto(fila.get("tipo_muestra"), campo="tipo_muestra", max_len=50)
    tipo = EQUIVALENCIAS_TIPO_MUESTRA.get(tipo_csv.lower())
    if tipo is None:
        raise ValueError(f"tipo_muestra '{tipo_csv}' no es válido (use sangre, orina, esputo o LCR).")

    return {
        "id_muestra": val.validar_texto(fila.get("id_muestra"), campo="id_muestra", max_len=30),
        "id_paciente": val.validar_texto(fila.get("id_paciente"), campo="id_paciente", max_len=30),
        "id_usuario": fila.get("id_usuario") or USUARIO_POR_DEFECTO,
        "tipo_muestra": tipo,
        "microorganismo": val.validar_texto(
            fila.get("microorganismo") or fila.get("microorganismo_aislado"),
            campo="microorganismo",
            max_len=100,
        ),
        "tincion_gram": val.validar_opcion(fila.get("tincion_gram"), GRAM_VALIDOS, campo="tincion_gram"),
        "fecha_aislamiento": val.validar_fecha(fila.get("fecha_aislamiento"), campo="fecha_aislamiento"),
    }


def _interpretar_cmi(antibiotico, cmi, microorganismo, interpretacion_csv):
    """
    Calcula la interpretación (Sensible/Intermedio/Resistente) con analisis.py.
    Si el CSV trae otra interpretación, avisa y usa la calculada.

    Lanza:
        ValueError si el antibiótico no está en los puntos de corte o la CMI no es válida.
    """
    if an is None:
        return val.validar_opcion(interpretacion_csv, INTERPRETACIONES_VALIDAS, campo="interpretacion")
    try:
        calculada = an.interpretar_cmi(antibiotico, cmi, microorganismo=microorganismo)
    except (KeyError, ValueError, FileNotFoundError) as error:
        detalle = error.args[0] if error.args else error
        raise ValueError(f"no se pudo interpretar la CMI de {antibiotico}: {detalle}")

    if interpretacion_csv and interpretacion_csv != calculada:
        print(f"[AVISO] {antibiotico} CMI {cmi}: el CSV dice '{interpretacion_csv}' "
              f"y los puntos de corte dan '{calculada}'. Se usa '{calculada}'.")
    return calculada


def _validar_antibiograma(fila, microorganismo_por_muestra):
    """
    Valida una fila de antibiogramas.csv.
    Mapea familia -> familia_antibiotico y calcula la interpretación de la CMI.

    Lanza:
        ValueError si la fila no es válida (incluida una CMI <= 0).
    """
    id_muestra = val.validar_texto(fila.get("id_muestra"), campo="id_muestra", max_len=30)
    antibiotico = val.validar_texto(fila.get("antibiotico"), campo="antibiotico", max_len=80)
    familia = val.validar_texto(fila.get("familia") or fila.get("familia_antibiotico"),
                                campo="familia", max_len=80)
    # minimo=-inf: el mensaje de límite lo da el if de abajo, que dice "mayor que 0"
    cmi = val.validar_flotante(fila.get("cmi_ug_ml"), campo="cmi_ug_ml", minimo=float("-inf"))
    if cmi <= 0:
        raise ValueError(f"la CMI de {antibiotico} debe ser mayor que 0 (se recibió {cmi}).")

    interpretacion = _interpretar_cmi(
        antibiotico, cmi, microorganismo_por_muestra.get(id_muestra), fila.get("interpretacion")
    )
    return {
        "id_muestra": id_muestra,
        "antibiotico": antibiotico,
        "familia": familia,
        "cmi": cmi,
        "interpretacion": interpretacion,
    }


# ---------------------------------------------------------------------
# Carga en MySQL
# ---------------------------------------------------------------------
def _insertar_si_falta(conexion, cursor, resumen, origen, sql_existe, params_existe, sql_insert, params_insert):
    """
    Inserta el registro solo si aún no existe. Si la inserción falla (por ejemplo una
    llave foránea inexistente), hace rollback y cuenta la fila como descartada.
    """
    try:
        cursor.execute(sql_existe, params_existe)
        if cursor.fetchone():
            resumen["existentes"] += 1
            return
        cursor.execute(sql_insert, params_insert)
        conexion.commit()
        resumen["insertadas"] += 1
    except MySQLError as error:
        conexion.rollback()
        resumen["descartadas"] += 1
        print(f"[DESCARTADA] {origen}: {error} (revise que el paciente y el usuario existan).")


def cargar_mysql():
    """
    Carga pacientes, muestras y antibiogramas en MySQL en ese orden
    (las muestras necesitan los pacientes, y los antibiogramas las muestras).

    Retorna:
        dict: contadores {'insertadas', 'existentes', 'descartadas'}.
    """
    resumen = {"insertadas": 0, "existentes": 0, "descartadas": 0}

    conexion = conectar_mysql()
    if conexion is None:
        print("[ERROR] Sin conexión a MySQL: se omite la carga relacional.")
        return resumen

    cursor = conexion.cursor()
    try:
        # 1. Pacientes
        for numero, fila in enumerate(_leer_csv("pacientes.csv"), start=2):
            try:
                p = _validar_paciente(fila)
            except ValueError as error:
                _registrar_descarte(resumen, "pacientes.csv", numero, error)
                continue
            _insertar_si_falta(
                conexion, cursor, resumen, f"pacientes.csv fila {numero}",
                "SELECT 1 FROM pacientes WHERE id_paciente = %s", (p["id_paciente"],),
                """INSERT INTO pacientes (id_paciente, nombre, edad, servicio_hospitalario)
                   VALUES (%s, %s, %s, %s)""",
                (p["id_paciente"], p["nombre"], p["edad"], p["servicio"]),
            )

        # 2. Muestras (guardo el microorganismo de cada muestra válida para interpretar la CMI)
        microorganismo_por_muestra = {}
        for numero, fila in enumerate(_leer_csv("muestras.csv"), start=2):
            try:
                m = _validar_muestra(fila)
            except ValueError as error:
                _registrar_descarte(resumen, "muestras.csv", numero, error)
                continue
            microorganismo_por_muestra[m["id_muestra"]] = m["microorganismo"]
            _insertar_si_falta(
                conexion, cursor, resumen, f"muestras.csv fila {numero}",
                "SELECT 1 FROM muestras_cultivos WHERE id_muestra = %s", (m["id_muestra"],),
                """INSERT INTO muestras_cultivos
                   (id_muestra, id_paciente, id_usuario, tipo_muestra, microorganismo_aislado,
                    tincion_gram, fecha_aislamiento)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                (m["id_muestra"], m["id_paciente"], m["id_usuario"], m["tipo_muestra"],
                 m["microorganismo"], m["tincion_gram"], m["fecha_aislamiento"]),
            )

        # 3. Antibiogramas
        for numero, fila in enumerate(_leer_csv("antibiogramas.csv"), start=2):
            try:
                a = _validar_antibiograma(fila, microorganismo_por_muestra)
            except ValueError as error:
                _registrar_descarte(resumen, "antibiogramas.csv", numero, error)
                continue
            _insertar_si_falta(
                conexion, cursor, resumen, f"antibiogramas.csv fila {numero}",
                "SELECT 1 FROM antibiogramas WHERE id_muestra = %s AND antibiotico = %s",
                (a["id_muestra"], a["antibiotico"]),
                """INSERT INTO antibiogramas
                   (id_muestra, antibiotico, familia_antibiotico, cmi_ug_ml, interpretacion)
                   VALUES (%s, %s, %s, %s, %s)""",
                (a["id_muestra"], a["antibiotico"], a["familia"], a["cmi"], a["interpretacion"]),
            )
    finally:
        cursor.close()
        cerrar_mysql(conexion)

    return resumen


# ---------------------------------------------------------------------
# Carga en MongoDB
# ---------------------------------------------------------------------
def _cargar_coleccion(db, coleccion, archivo_json, campos_obligatorios, campo_clave, resumen):
    """
    Inserta los documentos de un JSON en una colección de MongoDB, sin duplicar.

    Parámetros:
        campos_obligatorios (list[str]): campos que deben venir con texto.
        campo_clave (str): identificador único del documento (por ejemplo 'id_nota').
    """
    documentos = _leer_json(archivo_json)
    for numero, doc in enumerate(documentos, start=1):
        origen = f"{archivo_json} documento {numero}"
        try:
            if not isinstance(doc, dict):
                raise ValueError("el elemento no es un objeto JSON.")
            for campo in campos_obligatorios:
                valor = doc.get(campo)
                if not isinstance(valor, str) or not valor.strip():
                    raise ValueError(f"falta '{campo}' o está vacío.")
            clave = doc[campo_clave].strip()
        except ValueError as error:
            _registrar_descarte(resumen, archivo_json, numero, error)
            continue

        try:
            if db[coleccion].find_one({campo_clave: clave}, {"_id": 1}):
                resumen["existentes"] += 1
                continue
            db[coleccion].insert_one(dict(doc))
            resumen["insertadas"] += 1
        except PyMongoError as error:
            _registrar_descarte(resumen, origen, numero, error)


def cargar_mongo():
    """
    Carga las colecciones de MongoDB desde datos/.

    Retorna:
        dict: contadores {'insertadas', 'existentes', 'descartadas'}.
    """
    resumen = {"insertadas": 0, "existentes": 0, "descartadas": 0}

    cliente, db = conectar_mongo()
    if db is None:
        print("[ERROR] Sin conexión a MongoDB: se omite la carga de documentos.")
        return resumen

    try:
        _cargar_coleccion(db, "notas_microbiologia", "notas_microbiologia.json",
                          ["id_nota", "id_muestra"], "id_nota", resumen)
        _cargar_coleccion(db, "archivos_adjuntos", "archivos_adjuntos.json",
                          ["id_archivo", "id_muestra"], "id_archivo", resumen)
        _cargar_coleccion(db, "telemetria_incubadora", "telemetria_incubadora.json",
                          ["id_registro", "id_muestra"], "id_registro", resumen)
    finally:
        cerrar_mongo(cliente)

    return resumen


# ---------------------------------------------------------------------
# Programa principal
# ---------------------------------------------------------------------
def _imprimir_resumen(nombre_motor, resumen):
    """Muestra los contadores de una carga."""
    print(f"  {nombre_motor}: insertadas={resumen['insertadas']}, "
          f"ya existían={resumen['existentes']}, descartadas={resumen['descartadas']}")


def main():
    """Ejecuta la precarga completa en MySQL y MongoDB y muestra un resumen."""
    print("=" * 65)
    print("  PRECARGA SIGT-LAB (datos de prueba)")
    print("=" * 65)

    print("\n[MySQL]")
    resumen_mysql = cargar_mysql()

    print("\n[MongoDB]")
    resumen_mongo = cargar_mongo()

    print("\nRESUMEN")
    _imprimir_resumen("MySQL", resumen_mysql)
    _imprimir_resumen("MongoDB", resumen_mongo)


if __name__ == "__main__":
    main()
