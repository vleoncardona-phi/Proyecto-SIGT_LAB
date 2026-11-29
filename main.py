"""
main.py - Punto de entrada de SIGT-LAB (Sistema de Gestión y Trazabilidad Microbiológica).

Autores: Julián, Ana, Valeria, Emmanuel

Flujo:
    1. Se abre la conexión a MySQL (si no está disponible, se avisa y se continúa).
    2. auth.autenticar() valida usuario y clave contra usuarios_credenciales.csv
       y consulta el rol en MySQL. Siempre devuelve un diccionario.
    3. Según el rol: "Administrador" -> menu_admin, "Bacteriologo" -> menu_bacteriologo.
    4. Al cerrar sesión se vuelve al login. En el login, escribir 'salir' termina el programa.

Para ejecutar: python main.py
Use help(main) para ver esta descripción.
"""

import validaciones as val

try:
    import menus
    ERROR_IMPORT_MENUS = None
except ImportError as error_import:
    menus = None
    ERROR_IMPORT_MENUS = error_import

try:
    import auth
except ImportError:
    auth = None

try:
    import conexion_db
except ImportError:
    conexion_db = None


def _abrir_conexion_mysql():
    """
    Abre la conexión a MySQL para verificar el rol en la base de datos.

    Retorna:
        MySQLConnection | None: conexión activa, o None si no está disponible.
    """
    if conexion_db is None:
        print("[AVISO] No se pudo cargar conexion_db. Revise que estén instaladas "
              "mysql-connector-python y pymongo.")
        return None
    conexion = conexion_db.conectar_mysql()
    if conexion is None:
        print("[AVISO] No hay conexión a MySQL: el rol se tomará en modo simulado (solo pruebas).")
    return conexion


def _normalizar_resultado(resultado):
    """Garantiza que el resultado de auth.autenticar tenga la forma esperada."""
    if isinstance(resultado, dict) and "autenticado" in resultado:
        return resultado
    return {"autenticado": False, "id_usuario": None, "username": None,
            "nombre": None, "rol": None, "mensaje": "Error interno en la autenticación."}


def autenticar_usuario():
    """
    Pide usuario y clave (máximo 3 intentos). Escribir 'salir' en el usuario cierra el programa.

    Retorna:
        dict | None: {'usuario', 'id_usuario', 'nombre', 'rol'} si el ingreso es correcto,
        o None si se cancela, se agotan los intentos o la cuenta queda bloqueada.
    """
    menus.mostrar_encabezado("SISTEMA SIGT-LAB - INICIO DE SESIÓN")
    print("(Escriba 'salir' en el campo de usuario para cerrar el programa.)")

    if auth is None:
        print("[AVISO] No se pudo cargar auth.py: no es posible iniciar sesión.")
        return None

    conexion = _abrir_conexion_mysql()
    try:
        intentos = 0
        while intentos < 3:
            usr = val.pedir_dato_interactivo("Usuario: ", val.validar_texto, campo="Usuario")
            if usr.lower() == "salir":
                return None
            clave = val.pedir_dato_interactivo("Contraseña: ", val.validar_texto, campo="Contraseña")

            resultado = _normalizar_resultado(auth.autenticar(usr, clave, conexion_mysql=conexion))

            if resultado["autenticado"]:
                print(resultado["mensaje"])
                return {
                    "usuario": resultado["username"],
                    "id_usuario": resultado["id_usuario"],
                    "nombre": resultado["nombre"],
                    "rol": resultado["rol"],
                }

            print(resultado["mensaje"] + "\n")
            # Si la cuenta ya quedó bloqueada en el CSV, no tiene sentido seguir intentando
            if "bloqueada" in resultado["mensaje"].lower():
                break
            intentos += 1

        print("Ha superado el límite de intentos de inicio de sesión.")
        return None
    finally:
        if conexion_db is not None:
            conexion_db.cerrar_mysql(conexion)


def ejecutar():
    """
    Ciclo principal: login -> menú según el rol -> al cerrar sesión, vuelve al login.
    Ctrl+C o Ctrl+Z/Ctrl+D salen del programa sin error.
    """
    print("\nIniciando SIGT-LAB (Sistema de Gestión y Trazabilidad Microbiológica)")

    if menus is None:
        print(f"No se pudo cargar un módulo necesario: {ERROR_IMPORT_MENUS}")
        print("Instale mysql-connector-python y pymongo, y vuelva a ejecutar el programa.")
        return

    while True:
        try:
            sesion = autenticar_usuario()

            if not sesion:
                print("\nPrograma finalizado.")
                return

            rol = sesion["rol"]
            if rol == "Administrador":
                menus.menu_admin(sesion)
            elif rol == "Bacteriologo":
                menus.menu_bacteriologo(sesion)
            else:
                print(f"Rol '{rol}' desconocido. Sesión cerrada.")

        except (KeyboardInterrupt, val.EntradaTerminada):
            print("\n\nInterrupción de usuario. Saliendo...")
            return
        except Exception as error:
            print(f"Error inesperado ({type(error).__name__}): {error}")


if __name__ == "__main__":
    ejecutar()
