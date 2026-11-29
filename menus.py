"""
menus.py - Menús de consola de SIGT-LAB (Administrador y Bacteriólogo).

Autores: Julián, Ana, Valeria, Emmanuel

Cada opción está conectada a un módulo real del proyecto:
    crud_mysql     usuarios, administradores, pacientes, muestras y antibiogramas
    crud_mongo     notas de microbiología, archivos adjuntos y telemetría
    analisis       interpretación de CMI, alerta MDR y tendencia de crecimiento
    exportaciones  reporte JSON, resumen TXT y orden XML (HL7/FHIR)
    auth           credenciales CSV, desbloqueo de cuentas y log de ingresos

Funciones públicas:
    menu_admin(sesion)        menú del Administrador (Jefe de Laboratorio)
    menu_bacteriologo(sesion) menú del Bacteriólogo / Analista

Si MySQL o MongoDB no responden, las consultas devuelven vacío y el menú lo informa.
Use help(menus) para ver esta descripción.
"""

import csv
import datetime
import json
import os
import re
import uuid

import validaciones as val
import crud_mysql as mysql_db
import crud_mongo as mongo_db
import analisis as an
import exportaciones as exp
import auth

ROLES = ["Administrador", "Bacteriologo"]
TIPOS_MUESTRA = ["Sangre/Hemocultivo", "Orina", "Esputo", "Liquido Cefalorraquideo"]
GRAM = ["Positivo", "Negativo"]
SERVICIOS = ["UCI", "Urgencias", "Hospitalizacion"]
HEMOLISIS = ["Alfa", "Beta", "Gamma", "No aplica"]
AMBIENTES = ["Aerobio", "Anaerobio", "Microaerofilo"]
TIPOS_ADJUNTO = ["imagen_microscopio", "espectro_maldi", "analisis_fotometrico"]


# ---------------------------------------------------------------------
# Utilidades de entrada y de presentación
# ---------------------------------------------------------------------
def mostrar_encabezado(titulo):
    """Muestra la cabecera formateada de la consola."""
    print("\n" + "=" * 65)
    print(f"      SIGT-LAB | {titulo.upper()}")
    print("=" * 65)


def _texto(mensaje, campo, max_len=255):
    """Pide un texto no vacío."""
    return val.pedir_dato_interactivo(mensaje, val.validar_texto, campo=campo, max_len=max_len)


def _opcion(mensaje, opciones, campo="Opción"):
    """Pide una opción que debe estar exactamente en la lista."""
    return val.pedir_dato_interactivo(mensaje, val.validar_opcion, opciones_validas=opciones, campo=campo)


def _elegir(titulo, opciones, campo):
    """Muestra una lista numerada y devuelve el valor exacto elegido."""
    print(f"\n{titulo}")
    for numero, texto in enumerate(opciones, 1):
        print(f"  {numero}. {texto}")
    numeros = [str(n) for n in range(1, len(opciones) + 1)]
    indice = int(_opcion("Seleccione el número: ", numeros, campo)) - 1
    return opciones[indice]


def _entero(mensaje, campo, minimo=0, maximo=120):
    """Pide un entero dentro de un rango."""
    return val.pedir_dato_interactivo(mensaje, val.validar_entero, campo=campo, minimo=minimo, maximo=maximo)


def _flotante(mensaje, campo, minimo=0.0, maximo=None, estricto=False):
    """Pide un número decimal finito dentro de un rango."""
    return val.pedir_dato_interactivo(mensaje, val.validar_flotante, campo=campo,
                                      minimo=minimo, maximo=maximo, estricto=estricto)


def _fecha(mensaje, campo="Fecha"):
    """Pide una fecha AAAA-MM-DD real."""
    return val.pedir_dato_interactivo(mensaje, val.validar_fecha, campo=campo)


def _leer_opcional(mensaje):
    """Lee una línea que puede quedar vacía. Respeta el cierre de entrada (Ctrl+Z / Ctrl+D)."""
    try:
        return input(mensaje).strip()
    except EOFError:
        print()
        raise val.EntradaTerminada("Entrada cerrada por el usuario.")


def _confirmar(mensaje):
    """Pregunta S/N y devuelve True si el usuario confirma."""
    respuesta = _opcion(f"{mensaje} (S/N): ", ["s", "n", "S", "N"], campo="Confirmación")
    return respuesta.lower() == "s"


def _generar_id(prefijo):
    """Genera un identificador único legible, por ejemplo NOT_BAC_1A2B3C4D."""
    return f"{prefijo}_{uuid.uuid4().hex[:8].upper()}"


def _resultado(ok, mensaje_ok, mensaje_fallo):
    """Muestra el resultado de una operación de escritura."""
    print(f"\n{mensaje_ok if ok else mensaje_fallo}")


def _mostrar_tabla(filas, columnas, ancho=18):
    """Imprime filas (diccionarios) como tabla. Avisa si no hay datos."""
    if not filas:
        print("\nNo hay registros para mostrar (o no hay conexión a la base de datos).")
        return
    print()
    print(" | ".join(f"{c:<{ancho}}" for c in columnas))
    print("-" * (len(columnas) * (ancho + 3)))
    for fila in filas:
        print(" | ".join(f"{str(fila.get(c, 'N/A'))[:ancho]:<{ancho}}" for c in columnas))


def _imprimir_documentos(titulo, documentos):
    """Imprime documentos de MongoDB en formato JSON legible."""
    print(f"\n{titulo} ({len(documentos)}):")
    if not documentos:
        print("  (ninguno registrado)")
        return
    for documento in documentos:
        print(json.dumps(documento, ensure_ascii=False, default=str, indent=2))


def _menu(titulo, opciones, campo="Menú"):
    """
    Menú genérico numerado. 'opciones' es una lista de (texto, funcion).
    La opción cuya funcion es None cierra el menú.
    """
    while True:
        mostrar_encabezado(titulo)
        for numero, (texto, _) in enumerate(opciones, 1):
            print(f"{numero}. {texto}")
        print("=" * 65)
        numeros = [str(n) for n in range(1, len(opciones) + 1)]
        elegido = int(_opcion(f"Seleccione una opción (1-{len(opciones)}): ", numeros, campo)) - 1
        accion = opciones[elegido][1]
        if accion is None:
            return
        accion()


def _buscar_muestra(id_muestra):
    """Devuelve la muestra de MySQL o None. Avisa si no existe o si MySQL no responde."""
    muestra = mysql_db.obtener_muestra_por_id(id_muestra)
    if muestra is None:
        if mysql_db.hay_conexion_mysql():
            print("\nNo existe una muestra con ese ID.")
        else:
            print("\nNo hay conexión con MySQL. Revise que el servidor esté encendido.")
    return muestra


def _antibiogramas_con_microorganismo(id_muestra, microorganismo):
    """Antibiogramas de una muestra, con el microorganismo añadido para el análisis."""
    antis = mysql_db.obtener_antibiogramas_por_muestra(id_muestra) or []
    for antibiograma in antis:
        antibiograma.setdefault("microorganismo", microorganismo)
    return antis


# ---------------------------------------------------------------------
# MENÚ DEL ADMINISTRADOR
# ---------------------------------------------------------------------
def menu_admin(sesion):
    """Menú del Administrador / Jefe de Laboratorio: gestión total."""
    usuario = sesion.get("usuario", "Admin")
    _menu(f"MENÚ ADMINISTRADOR (Sesión: {usuario})", [
        ("Gestión de usuarios y administradores (MySQL)", _submenu_usuarios),
        ("Pacientes, muestras y cultivos (MySQL)", lambda: _submenu_cultivos(True)),
        ("Notas, adjuntos y telemetría (MongoDB)", lambda: _submenu_mongo(sesion, True)),
        ("Ver logs de ingreso", _ver_logs),
        ("Cerrar sesión", None),
    ], campo="Menú Administrador")
    print(f"\nSesión de {usuario} finalizada.")


def _submenu_usuarios():
    """Gestión de usuarios (bacteriólogos) y de administradores en MySQL."""
    _menu("GESTIÓN DE USUARIOS Y ADMINISTRADORES", [
        ("Crear usuario (bacteriólogo o administrador)", _crear_usuario),
        ("Listar usuarios", _listar_usuarios),
        ("Actualizar rol o estado de un usuario", _actualizar_usuario),
        ("Eliminar usuario", _eliminar_usuario),
        ("Desbloquear cuenta por intentos fallidos", _desbloquear_cuenta),
        ("Registrar administrador", _crear_administrador),
        ("Listar administradores", _listar_administradores),
        ("Modificar administrador", _actualizar_administrador),
        ("Eliminar administrador", _eliminar_administrador),
        ("Volver", None),
    ], campo="Menú Usuarios")


def _agregar_credencial(id_usuario, username, clave):
    """
    Agrega el acceso (usuario y clave con hash) a usuarios_credenciales.csv,
    para que el nuevo usuario pueda iniciar sesión.

    Retorna:
        tuple[bool, str]: (agregado, mensaje).
    """
    ruta = auth.ARCHIVO_CREDENCIALES
    try:
        if auth.buscar_usuario(username, ruta) is not None:
            return False, f"El usuario de acceso '{username}' ya existe en el CSV."
        with open(ruta, mode="a", encoding="utf-8", newline="") as archivo:
            escritor = csv.DictWriter(archivo, fieldnames=auth.COLUMNAS_CSV)
            escritor.writerow({
                "id_usuario": id_usuario,
                "username": username,
                "password_hash": auth.generar_hash(clave),
                "ultimo_acceso": "",
                "intentos_fallidos": "0",
            })
        return True, "Acceso agregado a usuarios_credenciales.csv."
    except (FileNotFoundError, KeyError, OSError) as error:
        return False, f"No se pudo escribir en el CSV de credenciales: {error}"


def _crear_usuario():
    """Crea un usuario en MySQL y su acceso en el CSV de credenciales."""
    id_usuario = _texto("ID del usuario (ej. usr_bacteriologo3): ", "ID de usuario", 30)
    nombre = _texto("Nombre completo: ", "Nombre", 100)
    tarjeta = _texto("Tarjeta profesional: ", "Tarjeta profesional", 50)
    rol = _elegir("Rol del usuario:", ROLES, "Rol")
    username = _texto("Nombre de usuario para iniciar sesión (ej. bact_nuevo): ", "Usuario de acceso", 50)
    clave = _texto("Contraseña inicial (mínimo 6 caracteres): ", "Contraseña", 100)
    if len(clave) < 6:
        print("\nLa contraseña debe tener al menos 6 caracteres. Operación cancelada.")
        return

    if not mysql_db.crear_usuario(id_usuario, nombre, tarjeta, rol):
        print("\nNo se creó el usuario en MySQL (ID o tarjeta repetidos, o sin conexión).")
        return

    agregado, mensaje = _agregar_credencial(id_usuario, username, clave)
    print(f"\nUsuario '{id_usuario}' creado en MySQL con rol {rol}. {mensaje}")
    if not agregado:
        print("ATENCIÓN: el usuario no podrá iniciar sesión hasta agregar su acceso al CSV.")


def _listar_usuarios():
    """Lista los usuarios de MySQL."""
    _mostrar_tabla(mysql_db.obtener_usuarios(), ["id_usuario", "nombre", "rol", "estado"])


def _actualizar_usuario():
    """Cambia el rol o el estado (Activo/Inactivo) de un usuario."""
    id_usuario = _texto("ID del usuario a modificar: ", "ID de usuario", 30)
    actual = mysql_db.obtener_usuario_por_id(id_usuario)
    if actual is None:
        print("\nNo existe un usuario con ese ID (o no hay conexión a MySQL).")
        return
    print(f"\nUsuario: {actual['nombre']} | Rol actual: {actual['rol']} | Estado: {actual['estado']}")
    rol = _elegir("Nuevo rol:", ROLES, "Rol")
    estado = _elegir("Nuevo estado:", ["Activo", "Inactivo"], "Estado")
    ok = mysql_db.actualizar_usuario(id_usuario, actual["nombre"], rol, estado)
    _resultado(ok, f"Usuario '{id_usuario}' actualizado: {rol} ({estado}).",
               "No se pudo actualizar el usuario.")


def _eliminar_usuario():
    """Elimina un usuario de MySQL (no se borra si tiene muestras registradas)."""
    id_usuario = _texto("ID del usuario a eliminar: ", "ID de usuario", 30)
    if not _confirmar(f"¿Eliminar al usuario '{id_usuario}'?"):
        print("Operación cancelada.")
        return
    ok = mysql_db.eliminar_usuario(id_usuario)
    _resultado(ok, f"Usuario '{id_usuario}' eliminado de MySQL.",
               "No se eliminó: no existe o tiene muestras registradas.")
    if ok:
        print("Recuerde quitar también su acceso de usuarios_credenciales.csv.")


def _desbloquear_cuenta():
    """Reinicia los intentos fallidos de un usuario en usuarios_credenciales.csv."""
    id_usuario = _texto("ID del usuario a desbloquear (id_usuario del CSV): ", "ID de usuario", 30)
    try:
        auth.desbloquear_usuario(id_usuario)
        print(f"\nIntentos fallidos de '{id_usuario}' reiniciados. Si el ID existe en el CSV, ya puede ingresar.")
    except (FileNotFoundError, KeyError, OSError) as error:
        print(f"\nNo se pudo desbloquear la cuenta: {error}")


def _crear_administrador():
    """Registra un administrador en MySQL y crea su acceso con hash en el CSV de credenciales."""
    id_admin = _texto("ID del administrador (ej. ADM002): ", "ID de administrador", 30)
    nombre = _texto("Nombre completo: ", "Nombre", 100)
    usuario_login = _texto("Usuario de acceso: ", "Usuario de acceso", 50)
    correo = _texto("Correo institucional: ", "Correo", 100)
    if "@" not in correo:
        print("\nEl correo debe contener '@'. Operación cancelada.")
        return
    clave = _texto("Contraseña inicial (mínimo 6 caracteres): ", "Contraseña", 100)
    if len(clave) < 6:
        print("\nLa contraseña debe tener al menos 6 caracteres. Operación cancelada.")
        return

    if not mysql_db.crear_administrador(id_admin, nombre, usuario_login, correo):
        print("\nNo se pudo registrar el administrador en MySQL (ID o usuario repetido, o sin conexión).")
        return

    agregado, mensaje = _agregar_credencial(id_admin, usuario_login, clave)
    print(f"\nAdministrador '{id_admin}' registrado en MySQL. {mensaje}")
    if not agregado:
        print("ATENCIÓN: el administrador no podrá iniciar sesión hasta agregar su acceso al CSV.")


def _listar_administradores():
    """Lista los administradores de MySQL."""
    _mostrar_tabla(mysql_db.obtener_administradores(), ["id_admin", "nombre", "usuario_login", "correo"])


def _actualizar_administrador():
    """Modifica nombre y correo de un administrador."""
    id_admin = _texto("ID del administrador a modificar: ", "ID de administrador", 30)
    nombre = _texto("Nuevo nombre completo: ", "Nombre", 100)
    correo = _texto("Nuevo correo: ", "Correo", 100)
    if "@" not in correo:
        print("\nEl correo debe contener '@'. Operación cancelada.")
        return
    ok = mysql_db.actualizar_administrador(id_admin, nombre, correo)
    _resultado(ok, f"Administrador '{id_admin}' actualizado.", "No existe ese administrador.")


def _eliminar_administrador():
    """Elimina un administrador de MySQL."""
    id_admin = _texto("ID del administrador a eliminar: ", "ID de administrador", 30)
    if not _confirmar(f"¿Eliminar al administrador '{id_admin}'?"):
        print("Operación cancelada.")
        return
    ok = mysql_db.eliminar_administrador(id_admin)
    _resultado(ok, f"Administrador '{id_admin}' eliminado.", "No existe ese administrador.")
    if ok:
        print("Recuerde quitar también su acceso de usuarios_credenciales.csv.")


# ---------------------------------------------------------------------
# PACIENTES, MUESTRAS Y CULTIVOS (MySQL) - compartido por ambos roles
# ---------------------------------------------------------------------
def _submenu_cultivos(puede_modificar):
    """Submenú de pacientes, muestras y búsqueda. Las opciones de modificar solo para el Administrador."""
    opciones = [
        ("Registrar paciente", _registrar_paciente),
        ("Listar pacientes", _listar_pacientes),
        ("Buscar cultivos con filtros", _buscar_cultivos),
        ("Ver detalle de una muestra y sus antibiogramas", _ver_detalle_muestra),
    ]
    if puede_modificar:
        opciones += [
            ("Modificar paciente", _modificar_paciente),
            ("Eliminar paciente (borra también sus muestras)", _eliminar_paciente),
            ("Modificar hallazgo de una muestra", _modificar_muestra),
            ("Eliminar muestra", _eliminar_muestra),
            ("Modificar antibiograma (CMI)", _modificar_antibiograma),
            ("Eliminar antibiograma", _eliminar_antibiograma),
        ]
    opciones.append(("Volver", None))
    _menu("PACIENTES, MUESTRAS Y CULTIVOS (MySQL)", opciones, campo="Menú Cultivos")


def _registrar_paciente():
    """Registra un paciente nuevo."""
    id_paciente = _texto("ID del paciente: ", "ID Paciente", 30)
    nombre = _texto("Nombre del paciente: ", "Nombre", 100)
    edad = _entero("Edad (0-120): ", "Edad", 0, 120)
    servicio = _elegir("Servicio hospitalario:", SERVICIOS, "Servicio")
    ok = mysql_db.crear_paciente(id_paciente, nombre, edad, servicio)
    _resultado(ok, f"Paciente '{id_paciente}' registrado.",
               "No se registró el paciente (ID repetido o sin conexión).")


def _listar_pacientes():
    """Lista los pacientes."""
    _mostrar_tabla(mysql_db.obtener_pacientes(), ["id_paciente", "nombre", "edad", "servicio_hospitalario"])


def _modificar_paciente():
    """Cambia nombre, edad y servicio de un paciente."""
    id_paciente = _texto("ID del paciente a modificar: ", "ID Paciente", 30)
    actual = mysql_db.obtener_paciente_por_id(id_paciente)
    if actual is None:
        print("\nNo existe ese paciente (o no hay conexión a MySQL).")
        return
    nombre = _texto(f"Nombre [{actual['nombre']}]: ", "Nombre", 100)
    edad = _entero("Edad (0-120): ", "Edad", 0, 120)
    servicio = _elegir("Servicio hospitalario:", SERVICIOS, "Servicio")
    ok = mysql_db.actualizar_paciente(id_paciente, nombre, edad, servicio)
    _resultado(ok, "Paciente actualizado.", "No se pudo actualizar el paciente.")


def _eliminar_paciente():
    """Elimina un paciente; MySQL borra en cascada sus muestras y antibiogramas."""
    id_paciente = _texto("ID del paciente a eliminar: ", "ID Paciente", 30)
    print("ATENCIÓN: también se borrarán sus muestras y antibiogramas.")
    if not _confirmar(f"¿Eliminar al paciente '{id_paciente}'?"):
        print("Operación cancelada.")
        return
    ok = mysql_db.eliminar_paciente(id_paciente)
    _resultado(ok, "Paciente eliminado.", "No existe ese paciente.")


def _registrar_muestra(sesion):
    """
    Registra una muestra y su paciente. Si el paciente no existe, primero pide sus datos.
    El id_usuario se toma de la sesión iniciada.
    """
    id_usuario = sesion.get("id_usuario")
    if not id_usuario:
        print("\nLa sesión no tiene un usuario asociado: no se puede registrar la muestra.")
        return

    id_paciente = _texto("ID del paciente: ", "ID Paciente", 30)
    paciente = mysql_db.obtener_paciente_por_id(id_paciente)
    if paciente is None and not mysql_db.hay_conexion_mysql():
        print("\nNo hay conexión con MySQL. Revise que el servidor esté encendido.")
        return
    if paciente is None:
        print("El paciente no existe. Regístrelo primero:")
        nombre = _texto("Nombre del paciente: ", "Nombre", 100)
        edad = _entero("Edad (0-120): ", "Edad", 0, 120)
        servicio = _elegir("Servicio hospitalario:", SERVICIOS, "Servicio")
        if not mysql_db.crear_paciente(id_paciente, nombre, edad, servicio):
            print("\nNo se pudo registrar el paciente. Operación cancelada.")
            return
        print("Paciente registrado.")

    id_muestra = _texto("ID de la muestra (ej. MUE_2026_050): ", "ID Muestra", 30)
    tipo = _elegir("Tipo de muestra:", TIPOS_MUESTRA, "Tipo de muestra")
    microorganismo = _texto("Microorganismo aislado (ej. Pseudomonas aeruginosa): ", "Microorganismo", 100)
    gram = _elegir("Tinción Gram:", GRAM, "Tinción Gram")
    fecha = _fecha("Fecha de aislamiento (AAAA-MM-DD): ", "Fecha de aislamiento")

    ok = mysql_db.crear_muestra(id_muestra, id_paciente, id_usuario, tipo, microorganismo, gram, fecha)
    _resultado(ok, f"Muestra '{id_muestra}' registrada por {id_usuario}.",
               "No se registró la muestra (ID repetido o sin conexión).")


def _buscar_cultivos():
    """Búsqueda combinada por microorganismo, servicio y tipo de muestra. Cualquier filtro puede quedar vacío."""
    print("\nDeje vacío un filtro para no aplicarlo.")
    microorganismo = _leer_opcional("Microorganismo (ej. Pseudomonas): ")
    servicio = _leer_opcional("Servicio (UCI, Urgencias, Hospitalizacion): ")
    tipo = _leer_opcional("Tipo de muestra (ej. Orina): ")

    resultados = mysql_db.buscar_cultivos(
        microorganismo=microorganismo or None,
        servicio=servicio or None,
        tipo_muestra=tipo or None,
    )
    if not resultados:
        if mysql_db.hay_conexion_mysql():
            print("\nSin resultados: no hay cultivos que cumplan esos filtros.")
        else:
            print("\nNo hay conexión con MySQL. Revise que el servidor esté encendido.")
        return
    print(f"\n{len(resultados)} cultivo(s) encontrado(s):")
    _mostrar_tabla(resultados, ["id_muestra", "nombre_paciente", "servicio_hospitalario",
                                "tipo_muestra", "microorganismo_aislado", "fecha_aislamiento"], ancho=22)


def _ver_detalle_muestra():
    """Muestra una muestra con sus antibiogramas."""
    id_muestra = _texto("ID de la muestra: ", "ID Muestra", 30)
    muestra = _buscar_muestra(id_muestra)
    if muestra is None:
        return
    print(f"\nMuestra {muestra['id_muestra']} | Paciente: {muestra['nombre_paciente']} "
          f"({muestra['servicio_hospitalario']})")
    print(f"Tipo: {muestra['tipo_muestra']} | Microorganismo: {muestra['microorganismo_aislado']} "
          f"| Gram: {muestra['tincion_gram']} | Fecha: {muestra['fecha_aislamiento']}")
    _mostrar_tabla(mysql_db.obtener_antibiogramas_por_muestra(id_muestra) or [],
                   ["id_antibiograma", "antibiotico", "familia_antibiotico", "cmi_ug_ml", "interpretacion"], ancho=18)


def _modificar_muestra():
    """Cambia el hallazgo microbiológico de una muestra (tipo, microorganismo y Gram)."""
    id_muestra = _texto("ID de la muestra a modificar: ", "ID Muestra", 30)
    if mysql_db.obtener_muestra_por_id(id_muestra) is None:
        print("\nNo existe esa muestra (o no hay conexión a MySQL).")
        return
    tipo = _elegir("Tipo de muestra:", TIPOS_MUESTRA, "Tipo de muestra")
    microorganismo = _texto("Microorganismo aislado: ", "Microorganismo", 100)
    gram = _elegir("Tinción Gram:", GRAM, "Tinción Gram")
    ok = mysql_db.actualizar_muestra(id_muestra, tipo, microorganismo, gram)
    _resultado(ok, "Muestra actualizada.", "No se pudo actualizar la muestra.")


def _eliminar_muestra():
    """Elimina una muestra y sus antibiogramas."""
    id_muestra = _texto("ID de la muestra a eliminar: ", "ID Muestra", 30)
    if not _confirmar(f"¿Eliminar la muestra '{id_muestra}' y sus antibiogramas?"):
        print("Operación cancelada.")
        return
    ok = mysql_db.eliminar_muestra(id_muestra)
    _resultado(ok, "Muestra eliminada.", "No existe esa muestra.")


def _modificar_antibiograma():
    """Actualiza la CMI de un antibiograma existente y recalcula su interpretación."""
    id_muestra = _texto("ID de la muestra del antibiograma: ", "ID Muestra", 30)
    muestra = _buscar_muestra(id_muestra)
    if muestra is None:
        return

    antis = mysql_db.obtener_antibiogramas_por_muestra(id_muestra) or []
    if not antis:
        print("\nEsta muestra no tiene antibiogramas registrados.")
        return

    _mostrar_tabla(antis, ["id_antibiograma", "antibiotico", "familia_antibiotico",
                           "cmi_ug_ml", "interpretacion"], ancho=18)
    id_antibiograma = _entero("ID del antibiograma a modificar: ", "ID de antibiograma", 1, 999999999)
    seleccion = next((a for a in antis if a.get("id_antibiograma") == id_antibiograma), None)
    if seleccion is None:
        print("\nEse ID de antibiograma no pertenece a la muestra indicada.")
        return

    nueva_cmi = _flotante("Nueva CMI en µg/mL (mayor que 0): ", "CMI", minimo=0, estricto=True)
    try:
        nueva_interp = an.interpretar_cmi(
            seleccion["antibiotico"], nueva_cmi, microorganismo=muestra["microorganismo_aislado"]
        )
    except (ValueError, KeyError, FileNotFoundError) as error:
        detalle = error.args[0] if error.args else error
        print(f"\nNo se pudo interpretar la nueva CMI: {detalle}")
        return

    ok = mysql_db.actualizar_antibiograma(id_antibiograma, nueva_cmi, nueva_interp)
    _resultado(ok,
               f"Antibiograma {id_antibiograma} actualizado: CMI {nueva_cmi} µg/mL ({nueva_interp}).",
               "No se pudo actualizar el antibiograma.")


def _eliminar_antibiograma():
    """Elimina un antibiograma por su ID numérico."""
    id_antibiograma = _entero("ID del antibiograma: ", "ID de antibiograma", 1, 999999999)
    ok = mysql_db.eliminar_antibiograma(id_antibiograma)
    _resultado(ok, "Antibiograma eliminado.", "No existe ese antibiograma.")


# ---------------------------------------------------------------------
# NOTAS, ADJUNTOS Y TELEMETRÍA (MongoDB)
# ---------------------------------------------------------------------
def _submenu_mongo(sesion, puede_modificar):
    """
    Submenú de MongoDB. Ambos roles registran y consultan; el Administrador
    además modifica y elimina.
    """
    opciones = [
        ("Nueva observación microscópica", lambda: _nueva_nota(sesion)),
        ("Adjuntar imagen o espectro", _nuevo_adjunto),
        ("Registrar lectura de telemetría de incubadora", _nueva_telemetria),
        ("Ver notas, adjuntos y telemetría de una muestra", _ver_mongo_muestra),
        ("Buscar notas por etiqueta", _buscar_notas_por_etiqueta),
        ("Calcular tendencia de crecimiento", _tendencia),
    ]
    if puede_modificar:
        opciones += [
            ("Modificar observación de una nota", _modificar_nota),
            ("Modificar descripción de un adjunto", _modificar_adjunto),
            ("Corregir una lectura de telemetría", _corregir_telemetria),
            ("Eliminar nota", _eliminar_nota),
            ("Eliminar adjunto", _eliminar_adjunto),
            ("Eliminar telemetría de una muestra", _eliminar_telemetria_muestra),
        ]
    opciones.append(("Volver", None))
    _menu("NOTAS, ADJUNTOS Y TELEMETRÍA (MongoDB)", opciones, campo="Menú MongoDB")


def _nueva_nota(sesion):
    """Crea una observación microscópica con sus condiciones de incubación."""
    id_muestra = _texto("ID de la muestra: ", "ID Muestra", 30)
    if _buscar_muestra(id_muestra) is None:
        return
    observacion = _texto("Observación microscópica (morfología, tinción): ", "Observación", 1000)
    etiquetas = [e.strip() for e in _texto(
        "Etiquetas separadas por coma (ej. UCI, Resistencia_Alta): ", "Etiquetas", 300).split(",") if e.strip()]
    color = _texto("Color de la colonia: ", "Color", 60)
    hemolisis = _elegir("Hemólisis:", HEMOLISIS, "Hemólisis")
    temperatura = _flotante("Temperatura de incubación (°C): ", "Temperatura", minimo=0, maximo=60)
    horas = _flotante("Tiempo de incubación (horas): ", "Tiempo", minimo=0, estricto=True)
    ambiente = _elegir("Ambiente de incubación:", AMBIENTES, "Ambiente")

    documento = {
        "id_nota": _generar_id("NOT_BAC"),
        "id_muestra": id_muestra,
        "id_usuario": sesion.get("id_usuario"),
        "fecha_registro": datetime.date.today().isoformat(),
        "observacion_microscopia": observacion,
        "etiquetas": etiquetas,
        "morfologia_colonia": {"color": color, "hemolisis": hemolisis},
        "condiciones_incubacion": {
            "temperatura_c": temperatura,
            "tiempo_horas": horas,
            "ambiente": ambiente,
        },
    }
    ok = mongo_db.crear_nota_microbiologia(documento)
    _resultado(ok, f"Nota {documento['id_nota']} guardada para la muestra {id_muestra}.",
               "No se guardó la nota (revise la conexión a MongoDB).")


def _nuevo_adjunto():
    """Registra la ruta y los metadatos de un archivo adjunto a una muestra."""
    id_muestra = _texto("ID de la muestra: ", "ID Muestra", 30)
    if _buscar_muestra(id_muestra) is None:
        return
    ruta = _texto("Ruta del archivo (ej. /uploads/laboratorio/2026/gram.jpg): ", "Ruta", 255)
    tipo = _elegir("Tipo de archivo:", TIPOS_ADJUNTO, "Tipo")
    descripcion = _texto("Descripción: ", "Descripción", 300)
    documento = {
        "id_archivo": _generar_id("IMG"),
        "id_muestra": id_muestra,
        "fecha": datetime.date.today().isoformat(),
        "ruta_archivo": ruta,
        "tipo": tipo,
        "descripcion": descripcion,
        "metadatos": {},
    }
    ok = mongo_db.registrar_archivo_adjunto(documento)
    _resultado(ok, f"Adjunto {documento['id_archivo']} registrado para la muestra {id_muestra}.",
               "No se registró el adjunto (revise la conexión a MongoDB).")


def _nueva_telemetria():
    """Registra una lectura de temperatura, CO2 y humedad de una incubadora."""
    id_muestra = _texto("ID de la muestra en incubación: ", "ID Muestra", 30)
    if _buscar_muestra(id_muestra) is None:
        return
    documento = {
        "id_muestra": id_muestra,
        "fecha_hora": datetime.datetime.now().isoformat(timespec="seconds"),
        "temperatura_c": _flotante("Temperatura (°C): ", "Temperatura", minimo=0, maximo=60),
        "co2_pct": _flotante("CO2 (%): ", "CO2", minimo=0, maximo=100),
        "humedad_pct": _flotante("Humedad (%): ", "Humedad", minimo=0, maximo=100),
    }
    id_registro = mongo_db.registrar_telemetria(documento)
    if id_registro:
        print(f"\nLectura registrada (id_registro: {id_registro}).")
    else:
        print("\nNo se registró la lectura (revise la conexión a MongoDB).")


def _ver_mongo_muestra():
    """Muestra las notas, adjuntos y telemetría de una muestra."""
    id_muestra = _texto("ID de la muestra: ", "ID Muestra", 30)
    _imprimir_documentos("Notas de microbiología", mongo_db.obtener_notas_por_muestra(id_muestra))
    _imprimir_documentos("Archivos adjuntos", mongo_db.obtener_archivos_por_muestra(id_muestra))
    _imprimir_documentos("Telemetría de incubadora", mongo_db.obtener_telemetria_por_muestra(id_muestra))


def _buscar_notas_por_etiqueta():
    """Busca notas microscópicas en MongoDB que contengan una etiqueta dada."""
    etiqueta = _texto("Etiqueta a buscar (ej. MDR_Sospecha, UCI): ", "Etiqueta", 80)
    _imprimir_documentos(f"Notas con etiqueta '{etiqueta}'",
                         mongo_db.buscar_notas_por_etiqueta(etiqueta))


def _tendencia():
    """
    Pide varias lecturas (hora y crecimiento) y calcula si el cultivo sube, baja o se mantiene.
    El crecimiento puede ser un conteo en UFC/mL o un texto (sin crecimiento, escaso, moderado, abundante).
    """
    print("\nRegistre cada lectura: hora de incubación y crecimiento.")
    print("Crecimiento: conteo en UFC/mL (ej. 100000) o texto (sin crecimiento, escaso, moderado, abundante).")
    print("Deje la hora vacía para terminar.")
    horas, crecimientos = [], []
    while True:
        texto_hora = _leer_opcional(f"Hora de lectura #{len(horas) + 1} (h, vacío para terminar): ")
        if not texto_hora:
            break
        try:
            hora = val.validar_flotante(texto_hora, campo="Hora de incubación", minimo=0, estricto=True)
        except ValueError as error:
            print(f"Error de validación: {error} Intente de nuevo.\n")
            continue
        crecimiento = _leer_opcional(f"Crecimiento a las {hora} h: ")
        if not crecimiento:
            print("El crecimiento no puede estar vacío. Intente de nuevo.\n")
            continue
        horas.append(hora)
        crecimientos.append(crecimiento)

    if len(horas) < 2:
        print("\nSe necesitan al menos 2 lecturas para calcular la tendencia.")
        return
    try:
        resultado = an.calcular_tendencia(horas, crecimientos)
    except (ValueError, TypeError) as error:
        print(f"\nNo se pudo calcular la tendencia: {error}")
        return
    print(f"\nTendencia: {resultado['tendencia']} | Tipo de dato: {resultado['tipo_dato']}")
    print(resultado["resumen"])


def _modificar_nota():
    """Cambia la observación y, si se desea, las etiquetas de una nota."""
    id_nota = _texto("ID de la nota (id_nota): ", "ID nota", 40)
    observacion = _texto("Nueva observación microscópica: ", "Observación", 1000)
    etiquetas = None
    if _confirmar("¿Cambiar también las etiquetas?"):
        etiquetas = [e.strip() for e in _texto(
            "Etiquetas separadas por coma: ", "Etiquetas", 300).split(",") if e.strip()]
    ok = mongo_db.actualizar_nota_microbiologia(id_nota, observacion, etiquetas)
    _resultado(ok, "Nota actualizada.", "No existe esa nota (o no hay conexión a MongoDB).")


def _modificar_adjunto():
    """Cambia la descripción de un archivo adjunto."""
    id_archivo = _texto("ID del archivo (id_archivo): ", "ID archivo", 40)
    descripcion = _texto("Nueva descripción: ", "Descripción", 300)
    ok = mongo_db.actualizar_archivo_adjunto(id_archivo, {"descripcion": descripcion})
    _resultado(ok, "Adjunto actualizado.", "No existe ese adjunto (o no hay conexión a MongoDB).")


def _corregir_telemetria():
    """Corrige un valor de una lectura de telemetría."""
    id_registro = _texto("ID de la lectura (id_registro): ", "ID registro", 40)
    campo = _elegir("Campo a corregir:", ["temperatura_c", "co2_pct", "humedad_pct"], "Campo")
    valor = _flotante("Nuevo valor: ", "Valor", minimo=0, maximo=100)
    ok = mongo_db.actualizar_telemetria(id_registro, {campo: valor})
    _resultado(ok, "Lectura corregida.", "No existe esa lectura (o no hay conexión a MongoDB).")


def _eliminar_nota():
    """Elimina una nota por su id_nota."""
    id_nota = _texto("ID de la nota a eliminar: ", "ID nota", 40)
    if _confirmar(f"¿Eliminar la nota '{id_nota}'?"):
        _resultado(mongo_db.eliminar_nota_microbiologia(id_nota),
                   "Nota eliminada.", "No existe esa nota.")
    else:
        print("Operación cancelada.")


def _eliminar_adjunto():
    """Elimina el registro de un archivo adjunto."""
    id_archivo = _texto("ID del archivo a eliminar: ", "ID archivo", 40)
    if _confirmar(f"¿Eliminar el adjunto '{id_archivo}'?"):
        _resultado(mongo_db.eliminar_archivo_adjunto(id_archivo),
                   "Adjunto eliminado.", "No existe ese adjunto.")
    else:
        print("Operación cancelada.")


def _eliminar_telemetria_muestra():
    """Elimina toda la telemetría de una muestra."""
    id_muestra = _texto("ID de la muestra: ", "ID Muestra", 30)
    if _confirmar(f"¿Eliminar toda la telemetría de la muestra '{id_muestra}'?"):
        _resultado(mongo_db.eliminar_telemetria_por_muestra(id_muestra),
                   "Telemetría eliminada.", "No había telemetría para esa muestra.")
    else:
        print("Operación cancelada.")


# ---------------------------------------------------------------------
# LOGS DE INGRESO
# ---------------------------------------------------------------------
def _ver_logs():
    """Muestra los últimos registros del log de ingresos (datos/log_accesos.txt)."""
    try:
        with open(auth.ARCHIVO_LOG, mode="r", encoding="utf-8") as archivo:
            lineas = archivo.read().splitlines()
    except FileNotFoundError:
        print("\nTodavía no hay registros de ingreso (no existe el archivo de log).")
        return
    except OSError as error:
        print(f"\nNo se pudo leer el log de ingresos: {error}")
        return

    if not lineas:
        print("\nEl log de ingresos está vacío.")
        return
    print(f"\nÚltimos {min(40, len(lineas))} registros de {len(lineas)} en total:")
    for linea in lineas[-40:]:
        print("  " + linea)


# ---------------------------------------------------------------------
# MENÚ DEL BACTERIÓLOGO
# ---------------------------------------------------------------------
def menu_bacteriologo(sesion):
    """Menú del Bacteriólogo / Analista: registro, análisis y exportación."""
    usuario = sesion.get("usuario", "Bacteriólogo")
    _menu(f"MENÚ BACTERIÓLOGO (Sesión: {usuario})", [
        ("Registrar paciente y muestra (MySQL)", lambda: _registrar_muestra(sesion)),
        ("Registrar antibiograma y CMI (MySQL)", _registrar_antibiograma),
        ("Observaciones, adjuntos, telemetría y tendencias (MongoDB)", lambda: _submenu_mongo(sesion, False)),
        ("Evaluar alerta MDR de una muestra", _evaluar_mdr),
        ("Exportar informe de una muestra (JSON, TXT y XML)", _exportar_informes),
        ("Leer orden de laboratorio XML (HL7/FHIR)", _leer_orden_xml),
        ("Buscar cultivos con filtros", _buscar_cultivos),
        ("Cerrar sesión", None),
    ], campo="Menú Bacteriólogo")
    print(f"\nSesión de {usuario} finalizada.")


def _registrar_antibiograma():
    """
    Registra una lectura de CMI. La interpretación (Sensible/Intermedio/Resistente) y
    la familia salen de analisis.py según los puntos de corte del microorganismo.
    """
    id_muestra = _texto("ID de la muestra: ", "ID Muestra", 30)
    muestra = _buscar_muestra(id_muestra)
    if muestra is None:
        return

    antibiotico = _texto("Antibiótico (ej. Ceftazidima): ", "Antibiótico", 80)
    existentes = mysql_db.obtener_antibiogramas_por_muestra(id_muestra) or []
    if any(a["antibiotico"].lower() == antibiotico.lower() for a in existentes):
        print(f"\nYa existe un antibiograma de {antibiotico} en la muestra {id_muestra}. No se duplica.")
        return
    cmi = _flotante("CMI en µg/mL (debe ser mayor que 0): ", "CMI", minimo=0, estricto=True)
    microorganismo = muestra["microorganismo_aislado"]

    try:
        interpretacion = an.interpretar_cmi(antibiotico, cmi, microorganismo=microorganismo)
        familia = an.obtener_familia_antibiotico(antibiotico, microorganismo=microorganismo)
    except (ValueError, KeyError, FileNotFoundError) as error:
        detalle = error.args[0] if error.args else error
        print(f"\nNo se pudo interpretar la CMI: {detalle}")
        return

    ok = mysql_db.crear_antibiograma(id_muestra, antibiotico, familia, cmi, interpretacion)
    _resultado(ok,
               f"Antibiograma guardado: {antibiotico} | CMI {cmi} µg/mL | {interpretacion} | familia {familia}.",
               "No se guardó el antibiograma (revise la conexión a MySQL).")


def _evaluar_mdr():
    """Evalúa si la cepa de una muestra es multidrogorresistente (MDR)."""
    id_muestra = _texto("ID de la muestra: ", "ID Muestra", 30)
    muestra = _buscar_muestra(id_muestra)
    if muestra is None:
        return

    antis = _antibiogramas_con_microorganismo(id_muestra, muestra["microorganismo_aislado"])
    if not antis:
        print("\nEsta muestra no tiene antibiogramas registrados. No se puede evaluar MDR.")
        return
    try:
        resultado = an.detectar_mdr(antis)
    except (TypeError, ValueError) as error:
        print(f"\nNo se pudo evaluar la alerta MDR: {error}")
        return

    print(f"\n{resultado['mensaje_alerta']}")
    for advertencia in resultado["advertencias"]:
        print(f"  • Advertencia: {advertencia}")


def _exportar_informes():
    """
    Reúne los datos de una muestra (MySQL y MongoDB), evalúa MDR y genera
    el reporte JSON, el resumen TXT y la orden XML HL7/FHIR en datos/.
    """
    id_muestra = _texto("ID de la muestra a exportar: ", "ID Muestra", 30)
    muestra = _buscar_muestra(id_muestra)
    if muestra is None:
        return

    antis = _antibiogramas_con_microorganismo(id_muestra, muestra["microorganismo_aislado"])
    datos = {
        "paciente": {
            "id_paciente": muestra["id_paciente"],
            "nombre": muestra["nombre_paciente"],
            "edad": muestra["edad"],
            "servicio_hospitalario": muestra["servicio_hospitalario"],
        },
        "muestra": {
            "id_muestra": muestra["id_muestra"],
            "tipo_muestra": muestra["tipo_muestra"],
            "microorganismo_aislado": muestra["microorganismo_aislado"],
            "tincion_gram": muestra["tincion_gram"],
            "fecha_aislamiento": muestra["fecha_aislamiento"],
        },
        "antibiograma": [
            {
                "antibiotico": a["antibiotico"],
                "familia_antibiotico": a["familia_antibiotico"],
                "cmi_ug_ml": a["cmi_ug_ml"],
                "interpretacion": a["interpretacion"],
            }
            for a in antis
        ],
        "alerta_mdr": an.detectar_mdr(antis),
        "notas_microbiologia": mongo_db.obtener_notas_por_muestra(id_muestra),
    }

    seguro = re.sub(r"[^A-Za-z0-9_-]", "_", id_muestra)
    ruta_json = os.path.join(exp.CARPETA_DATOS, f"reporte_{seguro}.json")
    ruta_txt = os.path.join(exp.CARPETA_DATOS, f"resumen_{seguro}.txt")
    ruta_xml = os.path.join(exp.CARPETA_DATOS, f"orden_{seguro}.xml")

    exp.exportar_reporte_json(datos, ruta_json)
    exp.exportar_resumen_txt(datos, ruta_txt)
    exp.exportar_orden_xml({
        "id_muestra": muestra["id_muestra"],
        "tipo_muestra": muestra["tipo_muestra"],
        "id_paciente": muestra["id_paciente"],
        "fecha_aislamiento": str(muestra["fecha_aislamiento"]),
    }, ruta_xml)

    orden = exp.leer_orden_xml(ruta_xml)
    if orden:
        print(f"Verificación de la orden XML: muestra {orden['id_muestra']}, "
              f"paciente {orden['id_paciente']}, estado {orden['status']}.")


def _leer_orden_xml():
    """Lee e interpreta una orden HL7/FHIR ServiceRequest en formato XML."""
    entrada = _texto("Nombre o ruta del archivo XML (ej. orden_MUE_2026_041.xml): ", "Archivo XML", 255)
    ruta = entrada if os.path.exists(entrada) else os.path.join(exp.CARPETA_DATOS, entrada)
    orden = exp.leer_orden_xml(ruta)
    if orden is None:
        return
    print("\n--- CONTENIDO DE LA ORDEN XML (HL7/FHIR) ---")
    for clave, valor in orden.items():
        print(f"  {clave:<20}: {valor}")
