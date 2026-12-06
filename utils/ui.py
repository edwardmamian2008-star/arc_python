"""Utilidades de consola: barra de carga, validaciones y selector de opciones."""
# ============================================================================
# utils/ui.py  ->  FUNCIONES REUTILIZABLES PARA LA CONSOLA
# Agrupa lo que se repite en todo el programa: pedir datos validados,
# mostrar una barra de carga y dejar elegir una opción de una lista.
# Así los demás archivos no repiten ese código.
# ============================================================================
import re    # expresiones regulares (para validar el formato del email)
import sys   # para escribir en pantalla sin salto de línea (barra de carga)
import time  # para hacer pausas pequeñas (efecto de la barra)


def barra_carga(mensaje="Cargando", duracion=1.5, ancho=28):
    # Dibuja una barra que se va llenando, solo por efecto visual.
    #   mensaje  -> texto que aparece antes de la barra
    #   duracion -> segundos que tarda en llenarse
    #   ancho    -> cuántos caracteres tiene la barra
    for i in range(ancho + 1):
        # "█" por cada paso avanzado y "░" por los que faltan
        barra = "█" * i + "░" * (ancho - i)
        porcentaje = int(i / ancho * 100)
        # \r vuelve al inicio de la línea para REESCRIBIRLA en cada vuelta
        # (por eso la barra parece animada en vez de imprimir muchas líneas)
        sys.stdout.write(f"\r  {mensaje} [{barra}] {porcentaje:3d}%")
        sys.stdout.flush()  # fuerza a mostrar el texto inmediatamente
        # Espera una fracción del tiempo total en cada paso
        time.sleep(duracion / ancho)
    print()  # salto de línea final para que lo siguiente no quede pegado a la barra


def pedir_texto(etiqueta, solo_numeros=False):
    # Pide un dato por teclado y NO deja continuar si está vacío.
    # Si solo_numeros=True, además exige que sean solo dígitos (ej: documento).
    while True:
        valor = input(f"{etiqueta}: ").strip()
        if not valor:
            print("  Este campo es obligatorio.")
        elif solo_numeros and not valor.isdigit():
            print("  Solo se permiten números.")
        else:
            # Dato válido: se devuelve y el while termina
            return valor


def pedir_email(etiqueta="Ingresa tu email"):
    # Patrón de correo: algo + @ + algo + . + algo
    #   [^@\s]+  -> uno o más caracteres que no sean @ ni espacio
    # Valida solo la FORMA del correo, no que el correo exista de verdad.
    patron = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    while True:
        # lower() guarda el correo siempre en minúsculas para evitar duplicados
        valor = input(f"{etiqueta}: ").strip().lower()
        if patron.match(valor):
            return valor
        print("  Correo no válido (ejemplo: nombre@correo.com).")


def pedir_clave(etiqueta="Digita tu contraseña", confirmar=False):
    # Pide la contraseña. Con confirmar=True la pide dos veces (para registro).
    # NOTA: usa input(), así que la clave SE VE al escribirla en la consola.
    while True:
        clave = input(f"{etiqueta}: ")
        if confirmar:
            repetida = input("Confirma tu contraseña: ")
        else:
            # Sin confirmación, se compara consigo misma (siempre igual)
            repetida = clave
        if not clave:
            print("  La contraseña no puede estar vacía.")
        elif clave != repetida:
            print("  Las contraseñas no coinciden.")
        else:
            return clave


def elegir_opcion(titulo, opciones):
    """opciones: lista de tuplas (id, texto). Devuelve el id de la BD."""
    # Muestra una lista numerada (1, 2, 3...) y devuelve el ID real de la base
    # de datos de lo que el usuario eligió. Se usa para regionales, centros,
    # roles, programas, evidencias, etc.

    # Si la lista viene vacía, se avisa y se devuelve None (quien la llama debe revisarlo)
    if not opciones:
        print(f"\n{titulo}")
        print("  (No hay opciones disponibles)")
        return None

    print(f"\n{titulo}")
    # enumerate numera desde 1; "_" ignora el id porque aquí solo se muestra el texto
    for posicion, (_, texto) in enumerate(opciones, start=1):
        print(f"  {posicion}. {texto}")

    while True:
        eleccion = input("Elige una opción (número): ").strip()
        # Debe ser un número y estar dentro del rango de la lista
        if eleccion.isdigit() and 1 <= int(eleccion) <= len(opciones):
            # El usuario ve 1,2,3 pero aquí se devuelve el id de la BD:
            # posición-1 porque las listas en Python empiezan en 0,
            # y [0] porque cada tupla es (id, texto)
            return opciones[int(eleccion) - 1][0]
        print("  Opción no válida.")


def pausa():
    # Detiene el programa hasta que el usuario presione Enter
    # (para que alcance a leer lo que salió en pantalla)
    input("\nPresiona Enter para continuar...")


def barra_progreso(actual, total, ancho=20):
    # Devuelve (NO imprime) un texto con una barra de avance, por ejemplo:
    #   [███████████████░░░░░] 3/4 (75%)
    # Se redondea hacia abajo a propósito: la barra solo se ve llena cuando de
    # verdad está completa (así 40/41 nunca parece terminado).
    if total <= 0:
        proporcion = 0
    else:
        proporcion = min(actual / total, 1)
    llenos = int(proporcion * ancho)
    barra = "█" * llenos + "░" * (ancho - llenos)
    return f"[{barra}] {actual}/{total} ({int(proporcion * 100)}%)"


def mostrar_progreso(titulo, actual, total, ancho=20):
    # Imprime "titulo: [barra] actual/total" y, si ya está todo, agrega "COMPLETO".
    texto = f"  {titulo}: {barra_progreso(actual, total, ancho)}"
    if total > 0 and actual >= total:
        texto += "  ✅ COMPLETO"
    print(texto)
