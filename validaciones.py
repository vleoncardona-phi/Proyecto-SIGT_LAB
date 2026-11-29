"""
validaciones.py - Validación de entradas de SIGT-LAB.

Autores: Julián, Ana, Valeria, Emmanuel

Funciones de validación (cada una devuelve el valor limpio o lanza ValueError
con un mensaje claro para el usuario):
    validar_entero(valor, campo, minimo, maximo)
    validar_flotante(valor, campo, minimo, maximo, estricto)
    validar_texto(valor, campo, min_len, max_len)
    validar_fecha(valor, campo, formato)          -> formato AAAA-MM-DD
    validar_opcion(valor, opciones_validas, campo)

Función de entrada:
    pedir_dato_interactivo(mensaje, funcion_validacion, ...)
        Repite la pregunta hasta que el dato sea válido. Si la entrada se cierra
        (Ctrl+Z en Windows o Ctrl+D en Linux/Mac), lanza EntradaTerminada para que
        el programa salga limpio en vez de quedarse en un bucle.

Use help(validaciones) para ver esta descripción.
"""

import datetime
import math


class EntradaTerminada(Exception):
    """Se lanza cuando la entrada estándar se cierra (Ctrl+Z o Ctrl+D)."""


def validar_entero(valor, campo="Campo", minimo=0, maximo=120):
    """
    Convierte 'valor' a entero y verifica que esté en el rango [minimo, maximo].

    Lanza:
        ValueError si no es entero o está fuera del rango.
    """
    try:
        numero = int(str(valor).strip())
    except (ValueError, TypeError):
        raise ValueError(f"'{valor}' no es un número entero válido.")

    if not (minimo <= numero <= maximo):
        raise ValueError(f"El valor de {campo} debe estar entre {minimo} y {maximo}.")

    return numero


def validar_flotante(valor, campo="Campo", minimo=0.0, maximo=None, estricto=False):
    """
    Convierte 'valor' a float (CMI, temperatura, horas...) y verifica los límites.

    Rechaza nan, inf y -inf. Si estricto=True, el valor debe ser MAYOR que 'minimo'
    (por ejemplo, una CMI debe ser > 0). Si es False, puede ser igual a 'minimo'.

    Lanza:
        ValueError si no es un número finito, o si está fuera de los límites.
    """
    try:
        numero = float(str(valor).strip())
    except (ValueError, TypeError):
        raise ValueError(f"'{valor}' no es un número decimal válido.")

    if not math.isfinite(numero):
        raise ValueError(f"El campo {campo} debe ser un número finito (no se acepta inf, -inf ni nan).")

    if estricto:
        if numero <= minimo:
            raise ValueError(f"El campo {campo} debe ser mayor que {minimo}.")
    elif numero < minimo:
        raise ValueError(f"El campo {campo} debe ser mayor o igual a {minimo}.")

    if maximo is not None and numero > maximo:
        raise ValueError(f"El campo {campo} no puede ser mayor a {maximo}.")

    return numero


def validar_texto(valor, campo="Campo", min_len=1, max_len=255):
    """
    Limpia espacios y verifica que el texto no esté vacío ni supere max_len.

    Lanza:
        ValueError si es nulo, está vacío o es demasiado largo.
    """
    if valor is None:
        raise ValueError(f"El campo {campo} no puede ser nulo.")

    texto = str(valor).strip()
    if len(texto) < min_len:
        raise ValueError(f"El campo {campo} no puede estar vacío.")

    if len(texto) > max_len:
        raise ValueError(f"El campo {campo} supera los {max_len} caracteres permitidos.")

    return texto


def validar_fecha(valor, campo="Fecha", formato="%Y-%m-%d"):
    """
    Verifica que la fecha tenga el formato AAAA-MM-DD y sea una fecha real (rechaza 31/02).

    Lanza:
        ValueError si el formato no es correcto o la fecha no existe.
    """
    texto = str(valor).strip()
    try:
        fecha_dt = datetime.datetime.strptime(texto, formato)
        return fecha_dt.strftime(formato)
    except ValueError:
        raise ValueError(f"La fecha '{texto}' no es válida (formato requerido: AAAA-MM-DD, fecha real).")


def validar_opcion(valor, opciones_validas, campo="Opción"):
    """
    Verifica que el valor sea exactamente una de las opciones permitidas.

    Lanza:
        ValueError si el valor no está en la lista.
    """
    opcion_str = str(valor).strip()
    opciones_str = [str(op).strip() for op in opciones_validas]

    if opcion_str not in opciones_str:
        lista_fmt = ", ".join(opciones_str)
        raise ValueError(f"Opción '{opcion_str}' no válida. Opciones disponibles: [{lista_fmt}].")

    return opcion_str


def pedir_dato_interactivo(mensaje, funcion_validacion, *args, **kwargs):
    """
    Pide un dato por teclado hasta que pase la validación.

    - Error de validación (ValueError): muestra el motivo y vuelve a preguntar.
    - Entrada cerrada (EOFError: Ctrl+Z / Ctrl+D): lanza EntradaTerminada,
      que main.py captura para cerrar el programa sin quedarse en bucle.

    Retorna:
        El valor devuelto por funcion_validacion.
    Lanza:
        EntradaTerminada si la entrada se cierra.
    """
    while True:
        try:
            entrada = input(mensaje)
        except EOFError:
            print()
            raise EntradaTerminada("Entrada cerrada por el usuario.")

        try:
            return funcion_validacion(entrada, *args, **kwargs)
        except ValueError as err:
            print(f"Error de validación: {err} Intente de nuevo.\n")
