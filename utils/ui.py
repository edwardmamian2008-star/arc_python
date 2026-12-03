"""Utilidades de consola: barra de carga, validaciones y selector de opciones."""
import re
import sys
import time


def barra_carga(mensaje="Cargando", duracion=1.5, ancho=28):
    for i in range(ancho + 1):
        barra = "█" * i + "░" * (ancho - i)
        porcentaje = int(i / ancho * 100)
        sys.stdout.write(f"\r  {mensaje} [{barra}] {porcentaje:3d}%")
        sys.stdout.flush()
        time.sleep(duracion / ancho)
    print()


def pedir_texto(etiqueta, solo_numeros=False):
    while True:
        valor = input(f"{etiqueta}: ").strip()
        if not valor:
            print("  Este campo es obligatorio.")
        elif solo_numeros and not valor.isdigit():
            print("  Solo se permiten números.")
        else:
            return valor


def pedir_email(etiqueta="Ingresa tu email"):
    patron = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    while True:
        valor = input(f"{etiqueta}: ").strip().lower()
        if patron.match(valor):
            return valor
        print("  Correo no válido (ejemplo: nombre@correo.com).")


def pedir_clave(etiqueta="Digita tu contraseña", confirmar=False):
    while True:
        clave = input(f"{etiqueta}: ")
        if confirmar:
            repetida = input("Confirma tu contraseña: ")
        else:
            repetida = clave
        if not clave:
            print("  La contraseña no puede estar vacía.")
        elif clave != repetida:
            print("  Las contraseñas no coinciden.")
        else:
            return clave


def elegir_opcion(titulo, opciones):
    """opciones: lista de tuplas (id, texto). Devuelve el id de la BD."""
    if not opciones:
        print(f"\n{titulo}")
        print("  (No hay opciones disponibles)")
        return None

    print(f"\n{titulo}")
    for posicion, (_, texto) in enumerate(opciones, start=1):
        print(f"  {posicion}. {texto}")

    while True:
        eleccion = input("Elige una opción (número): ").strip()
        if eleccion.isdigit() and 1 <= int(eleccion) <= len(opciones):
            return opciones[int(eleccion) - 1][0]
        print("  Opción no válida.")


def pausa():
    input("\nPresiona Enter para continuar...")
