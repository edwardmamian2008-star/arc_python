# ============================================================================
# calidad/gestion_autoevaluaciones.py  ->  APARTADO "AUTOEVALUACIONES"
# Ciclo de vida de cada autoevaluación:
#   (no existe) --(Crear)--> en_curso --(Cerrar)--> cerrada
#
# Flujo actual:
#   - Crear un registro calificado NO crea autoevaluaciones: se pueden hacer un
#     poco después. Se crean aquí, con "Crear autoevaluación".
#   - El número lo decide el sistema: la 1 primero; la 2 solo cuando la 1 está
#     cerrada (y completa). Máximo 2 por registro.
#   - Al crearla queda ABIERTA (en_curso): ya se pueden subir, asignar y calificar
#     evidencias.
#   - Al CERRAR la 1 (solo si está completa) se ofrece crear la 2 en ese momento
#     (o dejarla para después).
#   - Las fechas programadas (a los 30 y 60 meses) se calculan solas desde el
#     inicio del registro y se muestran para que se vea cuánto tiempo hay.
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
# ("programada" ya no se usa; solo puede aparecer en registros de una versión vieja)
ETIQUETAS_ESTADO = {
    "programada": "🕒 PROGRAMADA (versión anterior)",
    "en_curso": "🟢 EN CURSO",
    "cerrada": "🔒 CERRADA",
}


def menu(usuario):
    # Submenú de autoevaluaciones.
    while True:
        print("""
===== AUTOEVALUACIONES =====
  1 - Ver autoevaluaciones de un programa
  2 - Crear autoevaluación
  3 - Cerrar una autoevaluación
  4 - Cambiar el nombre de una autoevaluación
  5 - Ajustar fechas de autoevaluación
  6 - Volver
""")
        opcion = input("Elige una opción: ").strip()

        if opcion == "1":
            ver_autoevaluaciones(usuario)
        elif opcion == "2":
            crear_autoevaluacion(usuario)
        elif opcion == "3":
            cerrar_autoevaluacion(usuario)
        elif opcion == "4":
            renombrar_autoevaluacion(usuario)
        elif opcion == "5":
            ajustes.ajustar_fecha_autoevaluacion(usuario)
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


def _datos_registro(id_registro):
    # código, inicio, fin, inicio de la señal de renovación y estado del registro.
    # v_registro_estado calcula el estado de hoy (vigente / por_renovar / vencido / renovado)
    cursor.execute(
        """SELECT codigo_registro, fecha_inicio, fecha_fin, fecha_limite_renovacion, estado_registro
           FROM v_registro_estado WHERE id_registro_calificado = %s""",
        (id_registro,)
    )
    return cursor.fetchone()


def _mostrar_registro(id_registro, con_avance=False):
    # Imprime el registro con SUS FECHAS y cuánto tiempo queda, y debajo sus dos
    # autoevaluaciones: las creadas (con su estado) y las que están SIN CREAR (con
    # la fecha para la que están programadas). Así se ve cuánto tiempo hay y nadie
    # se confía. con_avance=True agrega el avance de evidencias de cada una.
    codigo, inicio, fin, limite, estado = _datos_registro(id_registro)
    inicio_f = fechas.a_fecha(inicio)

    print(f"\nRegistro {codigo}  —  {estado.upper()}")
    print(f"   Vigencia:            {inicio_f} → {fechas.a_fecha(fin)}   ({fechas.texto_plazo(fin)})")
    print(f"   Señal de renovación: desde {fechas.a_fecha(limite)}   ({fechas.texto_plazo(limite)})")

    cursor.execute(
        """SELECT id_autoevaluacion, nombre_autoevaluacion, numero_autoevaluacion,
                  estado_autoevaluacion, fecha_programada, fecha_autoevaluacion
           FROM autoevaluacion WHERE id_registro_calificadoFK = %s""",
        (id_registro,)
    )
    # Se guardan por número para recorrer siempre la 1 y la 2, existan o no
    creadas = {a[2]: a for a in cursor.fetchall()}

    for n in fechas.NUMEROS_AUTOEVALUACION:
        a = creadas.get(n)
        if a is None:
            prog = fechas.fecha_de_autoevaluacion(inicio_f, n)
            print(f"   ▸ Autoevaluación {n}: 🆕 SIN CREAR — programada para {prog}   ({fechas.texto_plazo(prog)})")
            continue
        # a[0]=id a[1]=nombre a[2]=número a[3]=estado a[4]=programada a[5]=abierta el
        abierta = a[5] if a[5] else "—"
        print(f"   ▸ {autoevaluaciones.etiqueta(a[2], a[1])}   {ETIQUETAS_ESTADO.get(a[3], a[3])}")
        print(f"        Programada: {a[4]} | Abierta el: {abierta}")
        if con_avance:
            total, completas, sin_doc, sin_cal = autoevaluaciones.avance_autoevaluacion(a[0])
            print(f"        Evidencias completas: {completas} de {total}"
                  f"  (sin documento: {sin_doc} | sin calificar: {sin_cal})")
    return estado, inicio_f


def ver_autoevaluaciones(usuario):
    # Programa (del centro) -> sus registros -> autoevaluaciones con su avance.
    programas = listas.listar_programas(id_centro=usuario["id_centro"])
    id_programa = ui.elegir_opcion("Programas disponibles", programas)
    if id_programa is None:
        return

    cursor.execute(
        """SELECT id_registro_calificado FROM registro_calificado
           WHERE id_programaFK = %s ORDER BY fecha_inicio""",
        (id_programa,)
    )
    registros = [fila[0] for fila in cursor.fetchall()]
    if not registros:
        print("Ese programa no tiene registro calificado.")
        ui.pausa()
        return

    for id_registro in registros:
        _mostrar_registro(id_registro, con_avance=True)
    ui.pausa()


def _crear_para_registro(id_registro, ya_confirmado=False):
    # Crea la siguiente autoevaluación de un registro (la 1, o la 2 si la 1 ya está
    # cerrada). La usan "Crear autoevaluación" y "Cerrar" (cuando ofrece crear la 2).
    # ya_confirmado=True salta la pregunta final (porque ya se preguntó antes).
    # Devuelve True si se creó.
    codigo, inicio, fin, limite, estado = _datos_registro(id_registro)

    # Un registro vencido o ya renovado no admite autoevaluaciones nuevas
    if estado == "vencido":
        print(f"\n❌ El registro {codigo} está VENCIDO; no se pueden crear autoevaluaciones.")
        return False
    if estado == "renovado":
        print(f"\n❌ El registro {codigo} ya fue RENOVADO; las autoevaluaciones se crean en el registro nuevo.")
        return False

    # Se muestra el registro con sus fechas para que se vea cuánto tiempo queda
    estado, inicio_f = _mostrar_registro(id_registro)

    # El sistema decide qué número toca (o explica por qué no se puede)
    numero, motivo = autoevaluaciones.proximo_numero(id_registro)
    if numero is None:
        print(f"\n❌ {motivo}")
        return False

    # Avisos (no bloquean): se puede crear antes o después de la fecha programada
    prog = fechas.fecha_de_autoevaluacion(inicio_f, numero)
    hoy = datetime.date.today()
    if hoy > prog:
        print(f"\n⚠️  La fecha programada de la Autoevaluación {numero} ({prog}) ya pasó hace "
              f"{(hoy - prog).days} días. Se puede crear igual, pero conviene hacerlo cuanto antes.")
    elif hoy < prog:
        print(f"\nℹ️  Todavía faltan {(prog - hoy).days} días para la fecha programada "
              f"de la Autoevaluación {numero} ({prog}). Se puede crear antes si lo necesitan.")
    if estado == "por_renovar":
        print("⚠️  Este registro ya está en periodo de renovación: mira arriba cuántos días le quedan.")

    print(f"\nSe va a crear: Autoevaluación {numero}")
    nombre = autoevaluaciones.pedir_nombre(
        f"Nombre de la Autoevaluación {numero} (Enter = sin nombre)",
        autoevaluaciones.nombre_por_defecto(numero)
    )

    if not ya_confirmado:
        resp = input(f"¿Crear '{autoevaluaciones.etiqueta(numero, nombre)}' ahora? (si/no) [no]: ").strip().lower()
        if resp not in ("si", "sí", "s"):
            print("No se creó la autoevaluación.")
            return False

    try:
        ui.barra_carga("Creando autoevaluación", duracion=0.8)
        autoevaluaciones.crear_autoevaluacion(id_registro, numero, nombre)
        database.commit()
        print(f"✅ '{autoevaluaciones.etiqueta(numero, nombre)}' quedó EN CURSO desde hoy. "
              "Ya puedes subir y asignar evidencias.")
        return True
    except Exception as e:
        database.rollback()
        print("❌ Error al crear:", e)
        return False


def crear_autoevaluacion(usuario):
    # Programa (del centro) -> Registro -> se crea la que toca.
    id_registro = selectores.elegir_hasta_registro(usuario["id_centro"])
    if id_registro is None:
        return
    _crear_para_registro(id_registro)
    ui.pausa()


def cerrar_autoevaluacion(usuario):
    # en_curso -> cerrada, solo si está completa.
    # Después se ofrece crear la siguiente (la 2) ahí mismo, o dejarla para después.
    id_registro, id_auto = selectores.elegir_hasta_autoevaluacion(usuario["id_centro"])
    if not id_auto:
        return

    nombre, numero, estado, _, _ = _datos(id_auto)
    etiq = autoevaluaciones.etiqueta(numero, nombre)

    if estado == "programada":
        print(f"\n'{etiq}' no está abierta (quedó 'programada' de una versión anterior).")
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

    # ¿Toca crear otra? (la 2 después de cerrar la 1). Ya no se abre sola: se pregunta.
    siguiente, _ = autoevaluaciones.proximo_numero(id_registro)
    if siguiente is None:
        print("\nLas 2 autoevaluaciones de este registro ya están cerradas.")
    else:
        inicio = fechas.a_fecha(_datos_registro(id_registro)[1])
        prog = fechas.fecha_de_autoevaluacion(inicio, siguiente)
        print(f"\nLa Autoevaluación {siguiente} todavía no está creada: "
              f"programada para {prog}   ({fechas.texto_plazo(prog)})")
        resp = input(f"¿Crear ahora la Autoevaluación {siguiente}? (si/no) [no]: ").strip().lower()
        if resp in ("si", "sí", "s"):
            _crear_para_registro(id_registro, ya_confirmado=True)
        else:
            print("Puedes crearla después en: Autoevaluaciones → Crear autoevaluación.")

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