"""
conexion_db.py - Conexiones a MySQL y MongoDB para SIGT-LAB.

Autores: Julián, Ana, Valeria, Emmanuel

Abre y cierra las conexiones. Los parámetros se leen de config.py.
Funciones principales:
    conectar_mysql()  -> conexión MySQL activa, o None si falla.
    cerrar_mysql(c)   -> cierra la conexión MySQL.
    conectar_mongo()  -> (cliente, base_de_datos), o (None, None) si falla.
    cerrar_mongo(c)   -> cierra el cliente MongoDB.
Use help(conexion_db) para ver esta descripción.
"""

import mysql.connector
from mysql.connector import Error as MySQLError
from mysql.connector.constants import ClientFlag
from pymongo import MongoClient
from pymongo.errors import PyMongoError

from config import DB_HOST, DB_NAME, DB_USER, DB_PASS, MYSQL_PORT, MONGO_PORT

DB_CONFIG = {
    "host": DB_HOST,
    "database": DB_NAME,
    "user": DB_USER,
    "password": DB_PASS,
    "mysql_port": MYSQL_PORT,
    "mongo_port": MONGO_PORT,
}


def conectar_mysql():
    """
    Abre una conexión a MySQL con los parámetros de config.py.

    Si el servidor está apagado, espera como máximo 5 segundos (connection_timeout)
    antes de devolver None, para que el programa no se quede colgado.

    Retorna:
        MySQLConnection | None: conexión activa, o None si ocurre un error.
    """
    try:
        conexion = mysql.connector.connect(
            host=DB_CONFIG["host"],
            port=DB_CONFIG["mysql_port"],
            user=DB_CONFIG["user"],
            password=DB_CONFIG["password"],
            database=DB_CONFIG["database"],
            connection_timeout=5,
            # FOUND_ROWS: en UPDATE, rowcount cuenta las filas que coinciden con el WHERE,
            # no solo las que cambiaron. Así un UPDATE con los mismos valores no parece
            # un ID inexistente.
            client_flags=ClientFlag.get_default() | ClientFlag.FOUND_ROWS,
        )
        if conexion.is_connected():
            return conexion
    except MySQLError as error:
        print(f"[ERROR MYSQL] No se pudo conectar a '{DB_CONFIG['database']}': {error}")
    except Exception as error:
        print(f"[ERROR INESPERADO MYSQL] Fallo al iniciar conexión: {error}")
    return None


def cerrar_mysql(conexion):
    """
    Cierra de forma segura una conexión MySQL. No hace nada si la conexión es None.

    Parámetros:
        conexion (MySQLConnection | None): conexión a cerrar.
    """
    try:
        if conexion is not None and conexion.is_connected():
            conexion.close()
    except MySQLError as error:
        print(f"[ERROR MYSQL] Fallo al cerrar la conexión: {error}")


def conectar_mongo():
    """
    Conecta con MongoDB. Primero intenta con usuario y contraseña; si el servidor
    no tiene control de acceso activado, usa una conexión local sin credenciales.

    Retorna:
        tuple[MongoClient | None, Database | None]: (cliente, base_de_datos), o (None, None).
    """
    uri_auth = (f"mongodb://{DB_CONFIG['user']}:{DB_CONFIG['password']}"
                f"@{DB_CONFIG['host']}:{DB_CONFIG['mongo_port']}/{DB_CONFIG['database']}")
    uri_local = f"mongodb://{DB_CONFIG['host']}:{DB_CONFIG['mongo_port']}/"

    for uri in (uri_auth, uri_local):
        cliente = None
        try:
            cliente = MongoClient(uri, serverSelectionTimeoutMS=3000)
            cliente.admin.command("ping")
            return cliente, cliente[DB_CONFIG["database"]]
        except PyMongoError:
            if cliente is not None:
                cliente.close()
            continue
        except Exception as error:
            print(f"[ERROR INESPERADO MONGO] Fallo al conectar: {error}")
            return None, None

    print(f"[ERROR MONGO] No se pudo conectar a '{DB_CONFIG['database']}' en puerto {DB_CONFIG['mongo_port']}.")
    return None, None


def cerrar_mongo(cliente):
    """
    Cierra el cliente MongoDB. No hace nada si el cliente es None.

    Parámetros:
        cliente (MongoClient | None): cliente a cerrar.
    """
    try:
        if cliente is not None:
            cliente.close()
    except PyMongoError as error:
        print(f"[ERROR MONGO] Fallo al cerrar el cliente: {error}")


if __name__ == "__main__":
    print("--- Probando conexiones de SIGT-LAB ---")
    conn_sql = conectar_mysql()
    if conn_sql:
        print(f"OK -> Conexión a MySQL ({DB_NAME}) verificada.")
        cerrar_mysql(conn_sql)

    cliente_mg, db_mg = conectar_mongo()
    if db_mg is not None:
        print(f"OK -> Conexión a MongoDB ({db_mg.name}) verificada.")
        print("Colecciones detectadas:", db_mg.list_collection_names())
        cerrar_mongo(cliente_mg)
