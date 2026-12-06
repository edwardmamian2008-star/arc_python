# ============================================================================
# calidad/gestion_autoevaluaciones.py  ->  APARTADO "AUTOEVALUACIONES"
# Ciclo de vida de cada autoevaluación:
#   programada --(Abrir)--> en_curso --(Cerrar)--> cerrada
#
# Flujo actual:
#   - Al crear el registro: la 1 nace ABIERTA (en_curso), la 2 nace PROGRAMADA.
#   - Al CERRAR la 1 (solo si está completa): se abre automáticamente la 2
#     y se pide el nombre de la 2.
#   - La opción "Abrir" queda solo como rescate para registros viejos.
# ============================================================================
import datetime
import config.conexion as conexion
from catalogos import listas
from utils import ui
import calidad.fechas as fechas
import calidad.ajustes as ajustes
import calidad.autoevaluaciones as autoevaluaciones
import calidad.selectores as selectores

connect = conexion.conectar()
database = connect[0]
cursor = connect[1]

# Cómo se muestra cada estado de la columna estado_autoevaluacion
ETIQUETAS_ESTADO = {
    "programada": "🕒 PROGRAMADA (sin abrir)",
    "en_curso": "🟢 EN CURSO",
    "cerrada": "🔒 CERRADA",
}


def menu(usuario):
    # Submenú de autoevaluaciones.
    while True:
        print("""
===== AUTOEVALUACIONES =====
  1 - Ver autoevaluaciones de un programa
  2 - Cerrar una autoevaluación
  3 - Cambiar el nombre de una autoevaluación
  4 - Ajustar fechas de autoevaluación
  5 - (Rescate) Abrir autoevaluación programada
  6 - Volver
""")
        opcion = input("Elige una opción: ").strip()

        if opcion == "1":
            ver_autoevaluaciones(usuario)
        elif opcion == "2":
            cerrar_autoevaluacion(usuario)
        elif opcion == "3":
            renombrar_autoevaluacion(usuario)
        elif opcion == "4":
            ajustes.ajustar_fecha_autoevaluacion(usuario)
        elif opcion == "5":
            # Solo para registros viejos que quedaron en "programada"
            abrir_autoevaluacion(usuario)
        elif opcion == "6":
            break
        else:
            print("Opción no válida")


def _datos(id_auto):
    # nombre, número, estado, fecha programada y registro de una autoevaluación
    cursor.execute(
        """SELECT nombre_autoevaluacion, numero_autoevaluacion, estado_autoevaluacion,
                  fecha_programada, id_registro_calificadoFK
           FROM autoevaluacion WHERE id_autoevaluacion = %s""",
        (id_auto,)
    )
    return cursor.fetchone()


def ver_autoevaluaciones(usuario):
    # Programa (del centro) -> sus registros -> autoevaluaciones con su avance.
    programas = listas.listar_programas(id_centro=usuario["id_centro"])
    id_programa = ui.elegir_opcion("Programas disponibles", programas)
    if id_programa is None:
        return

    cursor.execute(
        """SELECT id_registro_calificado, codigo_registro, fecha_inicio, fecha_fin
           FROM registro_calificado WHERE id_programaFK = %s ORDER BY fecha_inicio""",
        (id_programa,)
    )
    registros = cursor.fetchall()
    if not registros:
        print("Ese programa no tiene registro calificado.")
        ui.pausa()
        return

    for r in registros:
        # r[0]=id  r[1]=código  r[2]=inicio  r[3]=fin
        # Si es un registro viejo al que le falta alguna autoevaluación, se completa
        autoevaluaciones.asegurar_autoevaluaciones(r[0])
        print(f"\nRegistro {r[1]}  ({r[2]:%Y-%m-%d} → {r[3]:%Y-%m-%d})")
        cursor.execute(
            """SELECT id_autoevaluacion, nombre_autoevaluacion, numero_autoevaluacion,
                      estado_autoevaluacion, fecha_programada, fecha_autoevaluacion
               FROM autoevaluacion WHERE id_registro_calificadoFK = %s
               ORDER BY numero_autoevaluacion""",
            (r[0],)
        )
        for a in cursor.fetchall():
            # a[0]=id a[1]=nombre a[2]=número a[3]=estado a[4]=programada a[5]=abierta el
            total, completas, sin_doc, sin_cal = autoevaluaciones.avance_autoevaluacion(a[0])
            abierta = a[5] if a[5] else "—"
            print(f"  ▸ {autoevaluaciones.etiqueta(a[2], a[1])}   {ETIQUETAS_ESTADO.get(a[3], a[3])}")
            print(f"      Programada: {a[4]} | Abierta el: {abierta}")
            print(f"      Evidencias completas: {completas} de {total}"
                  f"  (sin documento: {sin_doc} | sin calificar: {sin_cal})")
    ui.pausa()


def abrir_autoevaluacion(usuario):
    # Rescate: programada -> en_curso.
    # En el flujo normal la 1 ya nace abierta y la 2 se abre al cerrar la 1.
    # Esta opción sirve solo para registros viejos que quedaron en "programada".
    id_registro, id_auto = selectores.elegir_hasta_autoevaluacion(usuario["id_centro"])
    if not id_auto:
        return

    nombre, numero, estado, programada, _ = _datos(id_auto)
    etiq = autoevaluaciones.etiqueta(numero, nombre)

    if estado == "en_curso":
        print(f"\n'{etiq}' ya está abierta (en curso).")
        ui.pausa()
        return
    if estado == "cerrada":
        print(f"\n'{etiq}' ya está cerrada; no se puede abrir.")
        ui.pausa()
        return

    # Regla de orden: la autoevaluación anterior del MISMO registro debe estar cerrada
    cursor.execute(
        """SELECT nombre_autoevaluacion, numero_autoevaluacion, estado_autoevaluacion
           FROM autoevaluacion
           WHERE id_registro_calificadoFK = %s AND numero_autoevaluacion < %s
           ORDER BY numero_autoevaluacion DESC LIMIT 1""",
        (id_registro, numero)
    )
    anterior = cursor.fetchone()
    if anterior and anterior[2] != "cerrada":
        print(f"\n❌ No se puede abrir '{etiq}'.")
        print(f"   Primero debe cerrarse '{autoevaluaciones.etiqueta(anterior[1], anterior[0])}'"
              " (completa: todas las evidencias con documento y calificadas).")
        ui.pausa()
        return

    # Aviso (no bloquea): se puede abrir antes de la fecha programada
    if programada and fechas.a_fecha(programada) > datetime.date.today():
        print(f"\n⚠️  '{etiq}' está programada para {programada} y todavía no llega esa fecha.")

    resp = input(f"¿Abrir '{etiq}' ahora? (si/no) [no]: ").strip().lower()
    if resp not in ("si", "sí", "s"):
        print("No se abrió la autoevaluación.")
        return

    try:
        ui.barra_carga("Abriendo autoevaluación", duracion=0.8)
        autoevaluaciones.activar_autoevaluacion(id_auto)
        database.commit()
        print(f"✅ '{etiq}' ahora está EN CURSO. Ya puedes subir y asignar evidencias.")
    except Exception as e:
        database.rollback()
        print("❌ Error al abrir:", e)
    ui.pausa()


def cerrar_autoevaluacion(usuario):
    # en_curso -> cerrada, solo si está completa.
    # Si se cierra la 1, se abre automáticamente la 2 y se pide su nombre.
    id_registro, id_auto = selectores.elegir_hasta_autoevaluacion(usuario["id_centro"])
    if not id_auto:
        return

    nombre, numero, estado, _, _ = _datos(id_auto)
    etiq = autoevaluaciones.etiqueta(numero, nombre)

    if estado == "programada":
        print(f"\n'{etiq}' todavía no está abierta.")
        ui.pausa()
        return
    if estado == "cerrada":
        print(f"\n'{etiq}' ya está cerrada.")
        ui.pausa()
        return

    # Solo se cierra si TODAS las evidencias tienen documento y calificación
    total, completas, sin_doc, sin_cal = autoevaluaciones.avance_autoevaluacion(id_auto)
    if completas < total:
        print(f"\n❌ No se puede cerrar '{etiq}': está incompleta.")
        print(f"   Evidencias completas: {completas} de {total}")
        print(f"   Sin documento: {sin_doc} | Sin calificar (o sin asignar): {sin_cal}")
        ui.pausa()
        return

    resp = input(f"'{etiq}' está completa. ¿Cerrarla? (si/no) [no]: ").strip().lower()
    if resp not in ("si", "sí", "s"):
        print("No se cerró la autoevaluación.")
        return

    try:
        ui.barra_carga("Cerrando autoevaluación", duracion=0.8)
        autoevaluaciones.cerrar_autoevaluacion(id_auto)
        database.commit()
        print(f"✅ '{etiq}' quedó CERRADA.")
    except Exception as e:
        database.rollback()
        print("❌ Error al cerrar:", e)
        ui.pausa()
        return

    # Si hay una siguiente autoevaluación (la 2), se abre automáticamente
    cursor.execute(
        """SELECT id_autoevaluacion, nombre_autoevaluacion, numero_autoevaluacion,
                  fecha_programada, estado_autoevaluacion
           FROM autoevaluacion
           WHERE id_registro_calificadoFK = %s AND numero_autoevaluacion > %s
           ORDER BY numero_autoevaluacion LIMIT 1""",
        (id_registro, numero)
    )
    sig = cursor.fetchone()

    if sig:
        id_sig, nombre_sig, num_sig, fecha_sig, estado_sig = sig
        etiq_sig = autoevaluaciones.etiqueta(num_sig, nombre_sig)

        if estado_sig == "programada":
            # Abrir la siguiente automáticamente
            try:
                autoevaluaciones.activar_autoevaluacion(id_sig)
                database.commit()
                print(f"\n✅ '{etiq_sig}' se abrió automáticamente (en curso).")
                print(f"   Fecha programada: {fecha_sig}")
            except Exception as e:
                database.rollback()
                print(f"❌ Error al abrir la siguiente: {e}")
                ui.pausa()
                return

            # Pedir el nombre de la 2 ahora
            print(f"\nNombre de la {autoevaluaciones.nombre_por_defecto(num_sig)} (Enter = sin nombre):")
            nuevo_nombre = autoevaluaciones.pedir_nombre(
                "  Nombre", autoevaluaciones.nombre_por_defecto(num_sig)
            )
            try:
                cursor.execute(
                    "UPDATE autoevaluacion SET nombre_autoevaluacion = %s WHERE id_autoevaluacion = %s",
                    (nuevo_nombre, id_sig)
                )
                database.commit()
                print(f"✅ Ahora se muestra como: {autoevaluaciones.etiqueta(num_sig, nuevo_nombre)}")
            except Exception as e:
                database.rollback()
                print("❌ Error al guardar el nombre:", e)
        else:
            print(f"\nSiguiente: '{etiq_sig}' (ya estaba {estado_sig}).")

    ui.pausa()


def renombrar_autoevaluacion(usuario):
    # Cambia el nombre. Se muestra como "Autoevaluación N: nombre".
    id_registro, id_auto = selectores.elegir_hasta_autoevaluacion(usuario["id_centro"])
    if not id_auto:
        return

    nombre, numero, _, _, _ = _datos(id_auto)
    print(f"\nActualmente: {autoevaluaciones.etiqueta(numero, nombre)}")
    # Con Enter se quita el nombre y queda solo "Autoevaluación N"
    nuevo = autoevaluaciones.pedir_nombre(
        "Nuevo nombre (Enter = quitar el nombre)", autoevaluaciones.nombre_por_defecto(numero)
    )

    try:
        cursor.execute(
            "UPDATE autoevaluacion SET nombre_autoevaluacion = %s WHERE id_autoevaluacion = %s",
            (nuevo, id_auto)
        )
        database.commit()
        print(f"✅ Ahora se muestra como: {autoevaluaciones.etiqueta(numero, nuevo)}")
    except Exception as e:
        database.rollback()
        print("❌ Error al cambiar el nombre:", e)
    ui.pausa()