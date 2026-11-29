"""
crud_mysql.py - Operaciones CRUD sobre MySQL para SIGT-LAB.

Autores: Julián, Ana, Valeria, Emmanuel

Entidades: administradores, usuarios, pacientes, muestras_cultivos y antibiogramas,
más buscar_cultivos() con filtros combinables.

Convenciones de retorno:
    crear_* / eliminar_* / actualizar_*  -> True si se hizo el cambio, False si no.
        En UPDATE y DELETE, False también significa "el ID no existe".
    obtener_* / buscar_*  -> lista de diccionarios (o un diccionario, o None si no existe).
        Si falla la conexión, devuelven [] (o None cuando buscan un solo registro).

Todas las consultas usan parámetros (%s) para evitar inyección SQL.
Use help(crud_mysql) o help(crud_mysql.buscar_cultivos) para ver la documentación.
"""

from mysql.connector import Error as MySQLError
from conexion_db import conectar_mysql, cerrar_mysql


def hay_conexion_mysql():
    """
    Indica si MySQL responde en este momento.

    Sirve para distinguir "el registro no existe" (las consultas devuelven None o [])
    de "no hay conexión con la base de datos".

    Retorna:
        bool: True si se pudo abrir y cerrar una conexión.
    """
    conexion = conectar_mysql()
    if conexion is None:
        return False
    cerrar_mysql(conexion)
    return True


def _ejecutar_escritura(query, parametros=(), verificar_filas=False):
    """
    Ejecuta INSERT, UPDATE o DELETE con su propia conexión.

    Parámetros:
        query (str): sentencia SQL parametrizada.
        parametros (tuple): valores a enlazar.
        verificar_filas (bool): si es True, devuelve True solo cuando la sentencia
            afectó al menos una fila (usar en UPDATE y DELETE).

    Retorna:
        bool: resultado de la operación. False si hay error de conexión o de SQL.
    """
    conexion = conectar_mysql()
    if not conexion:
        return False

    cursor = None
    try:
        cursor = conexion.cursor()
        cursor.execute(query, parametros)
        filas_afectadas = cursor.rowcount
        conexion.commit()
        if verificar_filas:
            return filas_afectadas > 0
        return True
    except MySQLError as error:
        conexion.rollback()
        print(f"[ERROR SQL ESCRITURA] {error}")
        return False
    finally:
        if cursor is not None:
            cursor.close()
        cerrar_mysql(conexion)


def _ejecutar_lectura(query, parametros=(), uno=False):
    """
    Ejecuta un SELECT y devuelve los resultados como diccionarios.

    Parámetros:
        query (str): sentencia SELECT parametrizada.
        parametros (tuple): valores a enlazar.
        uno (bool): True para devolver un solo registro, False para la lista completa.

    Retorna:
        dict | list[dict] | None: registro(s) encontrados. Si falla, None (uno=True) o [].
    """
    conexion = conectar_mysql()
    if not conexion:
        return None if uno else []

    cursor = None
    try:
        cursor = conexion.cursor(dictionary=True)
        cursor.execute(query, parametros)
        return cursor.fetchone() if uno else cursor.fetchall()
    except MySQLError as error:
        print(f"[ERROR SQL LECTURA] {error}")
        return None if uno else []
    finally:
        if cursor is not None:
            cursor.close()
        cerrar_mysql(conexion)


# ==============================================================================
# 1. CRUD ADMINISTRADORES
# ==============================================================================

def crear_administrador(id_admin, nombre, usuario_login, correo):
    """Registra un nuevo administrador. Devuelve True si se insertó."""
    sql = """
        INSERT INTO administradores (id_admin, nombre, usuario_login, correo)
        VALUES (%s, %s, %s, %s)
    """
    return _ejecutar_escritura(sql, (id_admin, nombre, usuario_login, correo))


def obtener_administradores():
    """Devuelve la lista de administradores registrados."""
    return _ejecutar_lectura("SELECT * FROM administradores")


def actualizar_administrador(id_admin, nombre, correo):
    """Actualiza nombre y correo de un administrador. False si el ID no existe."""
    sql = "UPDATE administradores SET nombre = %s, correo = %s WHERE id_admin = %s"
    return _ejecutar_escritura(sql, (nombre, correo, id_admin), verificar_filas=True)


def eliminar_administrador(id_admin):
    """Elimina un administrador. False si el ID no existe."""
    sql = "DELETE FROM administradores WHERE id_admin = %s"
    return _ejecutar_escritura(sql, (id_admin,), verificar_filas=True)


# ==============================================================================
# 2. CRUD USUARIOS (BACTERIÓLOGOS / ANALISTAS)
# ==============================================================================

def crear_usuario(id_usuario, nombre, tarjeta_profesional, rol="Bacteriologo", estado="Activo"):
    """
    Crea un usuario en MySQL.

    Parámetros:
        rol (str): 'Administrador' o 'Bacteriologo' (valores del ENUM de la tabla).
        estado (str): 'Activo' o 'Inactivo'.
    """
    sql = """
        INSERT INTO usuarios (id_usuario, nombre, tarjeta_profesional, rol, estado)
        VALUES (%s, %s, %s, %s, %s)
    """
    return _ejecutar_escritura(sql, (id_usuario, nombre, tarjeta_profesional, rol, estado))


def obtener_usuarios():
    """Devuelve todos los usuarios registrados."""
    return _ejecutar_lectura("SELECT * FROM usuarios")


def obtener_usuario_por_id(id_usuario):
    """Devuelve un usuario por su id_usuario, o None si no existe."""
    return _ejecutar_lectura("SELECT * FROM usuarios WHERE id_usuario = %s", (id_usuario,), uno=True)


def actualizar_usuario(id_usuario, nombre, rol, estado):
    """Modifica nombre, rol o estado de un usuario. False si el ID no existe."""
    sql = "UPDATE usuarios SET nombre = %s, rol = %s, estado = %s WHERE id_usuario = %s"
    return _ejecutar_escritura(sql, (nombre, rol, estado, id_usuario), verificar_filas=True)


def eliminar_usuario(id_usuario):
    """Elimina un usuario. False si el ID no existe o si tiene muestras asociadas."""
    sql = "DELETE FROM usuarios WHERE id_usuario = %s"
    return _ejecutar_escritura(sql, (id_usuario,), verificar_filas=True)


# ==============================================================================
# 3. CRUD PACIENTES
# ==============================================================================

def crear_paciente(id_paciente, nombre, edad, servicio_hospitalario):
    """Registra un paciente y su servicio hospitalario (UCI, Urgencias, Hospitalizacion)."""
    sql = """
        INSERT INTO pacientes (id_paciente, nombre, edad, servicio_hospitalario)
        VALUES (%s, %s, %s, %s)
    """
    return _ejecutar_escritura(sql, (id_paciente, nombre, edad, servicio_hospitalario))


def obtener_pacientes():
    """Devuelve todos los pacientes registrados."""
    return _ejecutar_lectura("SELECT * FROM pacientes")


def obtener_paciente_por_id(id_paciente):
    """Devuelve un paciente por su ID, o None si no existe."""
    return _ejecutar_lectura("SELECT * FROM pacientes WHERE id_paciente = %s", (id_paciente,), uno=True)


def actualizar_paciente(id_paciente, nombre, edad, servicio_hospitalario):
    """Actualiza los datos demográficos de un paciente. False si el ID no existe."""
    sql = """
        UPDATE pacientes
        SET nombre = %s, edad = %s, servicio_hospitalario = %s
        WHERE id_paciente = %s
    """
    return _ejecutar_escritura(sql, (nombre, edad, servicio_hospitalario, id_paciente), verificar_filas=True)


def eliminar_paciente(id_paciente):
    """Elimina un paciente y sus muestras (en cascada). False si el ID no existe."""
    sql = "DELETE FROM pacientes WHERE id_paciente = %s"
    return _ejecutar_escritura(sql, (id_paciente,), verificar_filas=True)


# ==============================================================================
# 4. CRUD MUESTRAS Y CULTIVOS
# ==============================================================================

def crear_muestra(id_muestra, id_paciente, id_usuario, tipo_muestra,
                  microorganismo_aislado, tincion_gram, fecha_aislamiento):
    """Registra una muestra y su microorganismo aislado. Requiere paciente y usuario existentes."""
    sql = """
        INSERT INTO muestras_cultivos
        (id_muestra, id_paciente, id_usuario, tipo_muestra, microorganismo_aislado, tincion_gram, fecha_aislamiento)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
    """
    params = (id_muestra, id_paciente, id_usuario, tipo_muestra,
              microorganismo_aislado, tincion_gram, fecha_aislamiento)
    return _ejecutar_escritura(sql, params)


def obtener_muestras():
    """Devuelve todas las muestras con los datos de su paciente, de la más reciente a la más antigua."""
    sql = """
        SELECT m.*, p.nombre AS nombre_paciente, p.servicio_hospitalario
        FROM muestras_cultivos m
        INNER JOIN pacientes p ON m.id_paciente = p.id_paciente
        ORDER BY m.fecha_aislamiento DESC
    """
    return _ejecutar_lectura(sql)


def obtener_muestra_por_id(id_muestra):
    """Devuelve el detalle de una muestra con los datos de su paciente, o None."""
    sql = """
        SELECT m.*, p.nombre AS nombre_paciente, p.edad, p.servicio_hospitalario
        FROM muestras_cultivos m
        INNER JOIN pacientes p ON m.id_paciente = p.id_paciente
        WHERE m.id_muestra = %s
    """
    return _ejecutar_lectura(sql, (id_muestra,), uno=True)


def actualizar_muestra(id_muestra, tipo_muestra, microorganismo_aislado, tincion_gram):
    """Actualiza el hallazgo microbiológico de una muestra. False si el ID no existe."""
    sql = """
        UPDATE muestras_cultivos
        SET tipo_muestra = %s, microorganismo_aislado = %s, tincion_gram = %s
        WHERE id_muestra = %s
    """
    return _ejecutar_escritura(sql, (tipo_muestra, microorganismo_aislado, tincion_gram, id_muestra),
                               verificar_filas=True)


def eliminar_muestra(id_muestra):
    """Elimina una muestra (y sus antibiogramas). False si el ID no existe."""
    sql = "DELETE FROM muestras_cultivos WHERE id_muestra = %s"
    return _ejecutar_escritura(sql, (id_muestra,), verificar_filas=True)


def buscar_muestras_filtro(criterio, valor):
    """
    Filtra muestras por un solo criterio: 'microorganismo', 'servicio' o 'tipo_muestra'.
    Devuelve lista vacía si el criterio no es válido.
    """
    mapa_columnas = {
        "microorganismo": "m.microorganismo_aislado",
        "servicio": "p.servicio_hospitalario",
        "tipo_muestra": "m.tipo_muestra",
    }
    columna = mapa_columnas.get(criterio)
    if not columna:
        print("[ADVERTENCIA] Criterio de búsqueda inválido.")
        return []

    sql = f"""
        SELECT m.*, p.nombre AS nombre_paciente, p.servicio_hospitalario
        FROM muestras_cultivos m
        INNER JOIN pacientes p ON m.id_paciente = p.id_paciente
        WHERE {columna} LIKE %s
    """
    return _ejecutar_lectura(sql, (f"%{valor}%",))


def buscar_cultivos(microorganismo=None, servicio=None, tipo_muestra=None):
    """
    Busca cultivos combinando filtros opcionales. Un filtro que no se pasa (None o vacío)
    no restringe el resultado; si no se pasa ninguno, devuelve todos los cultivos.

    Parámetros:
        microorganismo (str, opcional): texto contenido en el microorganismo aislado.
        servicio (str, opcional): texto del servicio (UCI, Urgencias, Hospitalizacion).
        tipo_muestra (str, opcional): texto del tipo de muestra.

    Retorna:
        list[dict]: cultivos que cumplen todos los filtros dados. Lista vacía [] si no
        hay coincidencias o si falla la conexión.

    Ejemplo:
        buscar_cultivos(servicio="UCI", microorganismo="Pseudomonas aeruginosa")
    """
    condiciones = []
    parametros = []

    filtros = [
        ("m.microorganismo_aislado", microorganismo),
        ("p.servicio_hospitalario", servicio),
        ("m.tipo_muestra", tipo_muestra),
    ]
    for columna, valor in filtros:
        if valor is None or not str(valor).strip():
            continue
        # Se escapan los comodines % y _ para que el texto se busque tal cual
        texto = str(valor).strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        condiciones.append(f"{columna} LIKE %s")
        parametros.append(f"%{texto}%")

    sql = """
        SELECT m.*, p.nombre AS nombre_paciente, p.servicio_hospitalario
        FROM muestras_cultivos m
        INNER JOIN pacientes p ON m.id_paciente = p.id_paciente
    """
    if condiciones:
        sql += " WHERE " + " AND ".join(condiciones)
    sql += " ORDER BY m.fecha_aislamiento DESC"

    resultado = _ejecutar_lectura(sql, tuple(parametros))
    return resultado or []


# ==============================================================================
# 5. CRUD ANTIBIOGRAMAS (CMI)
# ==============================================================================

def crear_antibiograma(id_muestra, antibiotico, familia_antibiotico, cmi_ug_ml, interpretacion):
    """Registra la lectura de CMI de un antibiótico para una muestra."""
    sql = """
        INSERT INTO antibiogramas
        (id_muestra, antibiotico, familia_antibiotico, cmi_ug_ml, interpretacion)
        VALUES (%s, %s, %s, %s, %s)
    """
    return _ejecutar_escritura(sql, (id_muestra, antibiotico, familia_antibiotico, cmi_ug_ml, interpretacion))


def obtener_antibiogramas_por_muestra(id_muestra):
    """Devuelve todos los antibióticos evaluados en una muestra."""
    return _ejecutar_lectura("SELECT * FROM antibiogramas WHERE id_muestra = %s", (id_muestra,))


def actualizar_antibiograma(id_antibiograma, cmi_ug_ml, interpretacion):
    """Actualiza la CMI y la interpretación de un antibiograma. False si el ID no existe."""
    sql = "UPDATE antibiogramas SET cmi_ug_ml = %s, interpretacion = %s WHERE id_antibiograma = %s"
    return _ejecutar_escritura(sql, (cmi_ug_ml, interpretacion, id_antibiograma), verificar_filas=True)


def eliminar_antibiograma(id_antibiograma):
    """Elimina un antibiograma por su ID. False si el ID no existe."""
    sql = "DELETE FROM antibiogramas WHERE id_antibiograma = %s"
    return _ejecutar_escritura(sql, (id_antibiograma,), verificar_filas=True)
