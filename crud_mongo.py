"""
crud_mongo.py - Operaciones CRUD sobre MongoDB para SIGT-LAB.

Autores: Julián, Ana, Valeria, Emmanuel

Colecciones:
    notas_microbiologia   -> identificador: id_nota
    archivos_adjuntos     -> identificador: id_archivo
    telemetria_incubadora -> identificador: id_registro (se genera si no se envía)

Todas las funciones insertan una COPIA del documento recibido, así el diccionario
original del usuario no se modifica (pymongo agrega el campo _id al documento que
recibe en insert_one, y la copia evita que ese cambio llegue al código que llama).

Use help(crud_mongo) para ver esta descripción.
"""

import uuid

from pymongo.errors import PyMongoError
from conexion_db import conectar_mongo, cerrar_mongo

# Campos que nunca se pueden cambiar con una actualización
_CAMPOS_PROTEGIDOS_NOTA = {"_id", "id_nota", "id_muestra"}
_CAMPOS_PROTEGIDOS_ARCHIVO = {"_id", "id_archivo", "id_muestra"}
_CAMPOS_PROTEGIDOS_TELEMETRIA = {"_id", "id_registro", "id_muestra"}


def _filtrar_campos(nuevos_campos, protegidos):
    """Devuelve una copia de nuevos_campos sin los campos protegidos."""
    return {clave: valor for clave, valor in nuevos_campos.items() if clave not in protegidos}


# ==============================================================================
# 1. CRUD NOTAS DE MICROBIOLOGÍA (notas_microbiologia)
# ==============================================================================

def crear_nota_microbiologia(documento_nota):
    """
    Inserta una nota de observación microscópica.

    Parámetros:
        documento_nota (dict): id_nota, id_muestra, id_usuario, fecha_registro,
            observacion_microscopia, etiquetas, morfologia_colonia, condiciones_incubacion.

    Retorna:
        bool: True si se insertó, False si hubo error.
    """
    cliente, db = conectar_mongo()
    if db is None:
        return False
    try:
        db.notas_microbiologia.insert_one(dict(documento_nota))
        return True
    except PyMongoError as error:
        print(f"[ERROR MONGO INSERTAR NOTA] {error}")
        return False
    finally:
        cerrar_mongo(cliente)


def obtener_notas_por_muestra(id_muestra):
    """Devuelve las notas asociadas a un id_muestra (sin el campo _id)."""
    cliente, db = conectar_mongo()
    if db is None:
        return []
    try:
        return list(db.notas_microbiologia.find({"id_muestra": id_muestra}, {"_id": 0}))
    except PyMongoError as error:
        print(f"[ERROR MONGO LEER NOTAS] {error}")
        return []
    finally:
        cerrar_mongo(cliente)


def buscar_notas_por_etiqueta(etiqueta):
    """Devuelve las notas que contienen una etiqueta (por ejemplo 'MDR_Sospecha')."""
    cliente, db = conectar_mongo()
    if db is None:
        return []
    try:
        return list(db.notas_microbiologia.find({"etiquetas": etiqueta}, {"_id": 0}))
    except PyMongoError as error:
        print(f"[ERROR MONGO BUSCAR ETIQUETA] {error}")
        return []
    finally:
        cerrar_mongo(cliente)


def actualizar_nota_microbiologia(id_nota, nueva_observacion, nuevas_etiquetas=None):
    """
    Actualiza la observación y, opcionalmente, las etiquetas de una nota.
    Retorna True si la nota existe (aunque el texto sea igual), False si no existe o hay error.
    """
    cliente, db = conectar_mongo()
    if db is None:
        return False
    try:
        campos = {"observacion_microscopia": nueva_observacion}
        if nuevas_etiquetas is not None:
            campos["etiquetas"] = nuevas_etiquetas
        resultado = db.notas_microbiologia.update_one({"id_nota": id_nota}, {"$set": campos})
        return resultado.matched_count > 0
    except PyMongoError as error:
        print(f"[ERROR MONGO ACTUALIZAR NOTA] {error}")
        return False
    finally:
        cerrar_mongo(cliente)


def eliminar_nota_microbiologia(id_nota):
    """Elimina una nota por su id_nota. True si se borró algo."""
    cliente, db = conectar_mongo()
    if db is None:
        return False
    try:
        resultado = db.notas_microbiologia.delete_one({"id_nota": id_nota})
        return resultado.deleted_count > 0
    except PyMongoError as error:
        print(f"[ERROR MONGO ELIMINAR NOTA] {error}")
        return False
    finally:
        cerrar_mongo(cliente)


# ==============================================================================
# 2. CRUD ARCHIVOS ADJUNTOS (archivos_adjuntos)
# ==============================================================================

def registrar_archivo_adjunto(documento_archivo):
    """
    Registra la ruta y los metadatos de una imagen o espectro asociado a una muestra.
    Retorna True si se insertó, False si hubo error.
    """
    cliente, db = conectar_mongo()
    if db is None:
        return False
    try:
        db.archivos_adjuntos.insert_one(dict(documento_archivo))
        return True
    except PyMongoError as error:
        print(f"[ERROR MONGO INSERTAR ARCHIVO] {error}")
        return False
    finally:
        cerrar_mongo(cliente)


def obtener_archivos_por_muestra(id_muestra):
    """Devuelve los archivos adjuntos de una muestra (sin el campo _id)."""
    cliente, db = conectar_mongo()
    if db is None:
        return []
    try:
        return list(db.archivos_adjuntos.find({"id_muestra": id_muestra}, {"_id": 0}))
    except PyMongoError as error:
        print(f"[ERROR MONGO LEER ARCHIVOS] {error}")
        return []
    finally:
        cerrar_mongo(cliente)


def actualizar_archivo_adjunto(id_archivo, nuevos_campos):
    """
    Cambia campos de un archivo adjunto (por ejemplo 'descripcion' o 'metadatos').
    No permite cambiar id_archivo, id_muestra ni _id.

    Parámetros:
        id_archivo (str): identificador del archivo.
        nuevos_campos (dict): campos a actualizar, por ejemplo {"descripcion": "..."}.

    Retorna:
        bool: True si el archivo existe y se actualizó; False si no existe,
        si no hay campos válidos o si hubo error.
    """
    campos = _filtrar_campos(nuevos_campos, _CAMPOS_PROTEGIDOS_ARCHIVO)
    if not campos:
        return False

    cliente, db = conectar_mongo()
    if db is None:
        return False
    try:
        resultado = db.archivos_adjuntos.update_one({"id_archivo": id_archivo}, {"$set": campos})
        return resultado.matched_count > 0
    except PyMongoError as error:
        print(f"[ERROR MONGO ACTUALIZAR ARCHIVO] {error}")
        return False
    finally:
        cerrar_mongo(cliente)


def eliminar_archivo_adjunto(id_archivo):
    """Elimina el registro de un archivo adjunto. True si se borró algo."""
    cliente, db = conectar_mongo()
    if db is None:
        return False
    try:
        resultado = db.archivos_adjuntos.delete_one({"id_archivo": id_archivo})
        return resultado.deleted_count > 0
    except PyMongoError as error:
        print(f"[ERROR MONGO ELIMINAR ARCHIVO] {error}")
        return False
    finally:
        cerrar_mongo(cliente)


# ==============================================================================
# 3. CRUD TELEMETRÍA DE INCUBADORA (telemetria_incubadora)
# ==============================================================================

def registrar_telemetria(documento_telemetria):
    """
    Inserta una lectura de temperatura, CO2 o humedad de una incubadora.

    Si el documento no trae 'id_registro', se genera uno automáticamente (UUID),
    que es el que hay que usar luego para actualizar o consultar esa lectura.

    Retorna:
        str | None: el id_registro del documento insertado, o None si hubo error.
    """
    copia = dict(documento_telemetria)
    copia.setdefault("id_registro", uuid.uuid4().hex)

    cliente, db = conectar_mongo()
    if db is None:
        return None
    try:
        db.telemetria_incubadora.insert_one(copia)
        return copia["id_registro"]
    except PyMongoError as error:
        print(f"[ERROR MONGO INSERTAR TELEMETRÍA] {error}")
        return None
    finally:
        cerrar_mongo(cliente)


def obtener_telemetria_por_muestra(id_muestra):
    """Devuelve el historial de lecturas de incubadora de una muestra (sin _id)."""
    cliente, db = conectar_mongo()
    if db is None:
        return []
    try:
        return list(db.telemetria_incubadora.find({"id_muestra": id_muestra}, {"_id": 0}))
    except PyMongoError as error:
        print(f"[ERROR MONGO LEER TELEMETRÍA] {error}")
        return []
    finally:
        cerrar_mongo(cliente)


def actualizar_telemetria(id_registro, nuevos_campos):
    """
    Cambia campos de una lectura de telemetría, identificada por id_registro.
    No permite cambiar id_registro, id_muestra ni _id.

    Parámetros:
        id_registro (str): identificador de la lectura.
        nuevos_campos (dict): por ejemplo {"temperatura_c": 37.1}.

    Retorna:
        bool: True si la lectura existe y se actualizó; False en otro caso.
    """
    campos = _filtrar_campos(nuevos_campos, _CAMPOS_PROTEGIDOS_TELEMETRIA)
    if not campos:
        return False

    cliente, db = conectar_mongo()
    if db is None:
        return False
    try:
        resultado = db.telemetria_incubadora.update_one({"id_registro": id_registro}, {"$set": campos})
        return resultado.matched_count > 0
    except PyMongoError as error:
        print(f"[ERROR MONGO ACTUALIZAR TELEMETRÍA] {error}")
        return False
    finally:
        cerrar_mongo(cliente)


def eliminar_telemetria_por_muestra(id_muestra):
    """Elimina todas las lecturas de telemetría de una muestra. True si se borró algo."""
    cliente, db = conectar_mongo()
    if db is None:
        return False
    try:
        resultado = db.telemetria_incubadora.delete_many({"id_muestra": id_muestra})
        return resultado.deleted_count > 0
    except PyMongoError as error:
        print(f"[ERROR MONGO ELIMINAR TELEMETRÍA] {error}")
        return False
    finally:
        cerrar_mongo(cliente)
