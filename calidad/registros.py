# ============================================================================
# calidad/registros.py  ->  REGISTROS CALIFICADOS
# Agregar (con fechas automáticas), consultar y alertas de renovación.
# La fecha del registro NO se puede ajustar: la fija la resolución del Ministerio.
# ============================================================================
import datetime
from dateutil.relativedelta import relativedelta
import config.conexion as conexion
from utils import ui
from catalogos import listas
import calidad.fechas as fechas
import calidad.autoevaluaciones as autoevaluaciones
import calidad.selectores as selectores

connect = conexion.conectar()
database = connect[0]
cursor = connect[1]


def agregar_registro_calificado(usuario):
    # Crea un registro calificado para un programa.
    # AUTOMÁTICO: la fecha fin (inicio + 7 años) y las 2 autoevaluaciones
    # (a los 30 y 60 meses) se calculan solas. Solo se pide el inicio.
    # Solo los programas del centro del usuario
    programas = listas.listar_programas(id_centro=usuario["id_centro"])
    id_programa = ui.elegir_opcion("Programas disponibles", programas)
    if id_programa is None:
        return

    codigo = ui.pedir_texto("Código del registro (ej: RC-2026-001)")
    inicio = fechas.pedir_fecha("Fecha de inicio (la de la resolución) AAAA-MM-DD [hoy]")

    # Si el programa ya tiene registros, se pregunta si este es una RENOVACIÓN.
    # El registro nuevo queda enlazado al anterior y el anterior pasa a "renovado".
    id_anterior = None
    cursor.execute(
        "SELECT COUNT(*) FROM registro_calificado WHERE id_programaFK = %s",
        (id_programa,)
    )
    if cursor.fetchone()[0] > 0:
        resp = input("¿Este registro RENUEVA uno anterior de este programa? (si/no) [no]: ").strip().lower()
        if resp == "si":
            id_anterior = selectores.elegir_registro(id_programa)
            if id_anterior is None:
                print("Se cancela: no se eligió el registro que se renueva.")
                return

    # La columna es DATETIME: inicio -> 00:00:00 y fin -> 23:59:59 (último día).
    # El último día de vigencia es un día antes del aniversario (2026-01-15 -> 2033-01-14).
    fin = inicio + relativedelta(years=fechas.VIGENCIA_ANIOS) - datetime.timedelta(days=1)
    fecha_inicio = datetime.datetime.combine(inicio, datetime.time(0, 0, 0))
    fecha_fin = datetime.datetime.combine(fin, datetime.time(23, 59, 59))

    try:
        ui.barra_carga("Guardando registro")
        cursor.execute(
            """INSERT INTO registro_calificado
               (codigo_registro, fecha_inicio, fecha_fin, id_programaFK, id_registro_anteriorFK)
               VALUES (%s, %s, %s, %s, %s)""",
            (codigo, fecha_inicio, fecha_fin, id_programa, id_anterior)
        )
        id_registro = cursor.lastrowid
        # Las autoevaluaciones 1 y 2 quedan programadas automáticamente
        autoevaluaciones.programar_autoevaluaciones(id_registro, inicio)
        # Un solo commit: o se guarda todo (registro + autoevaluaciones) o nada
        database.commit()
    except Exception as e:
        # rollback = deshacer lo que se alcanzó a escribir (la conexión es compartida)
        database.rollback()
        # Por ejemplo: código de registro repetido (la columna es UNIQUE)
        print("Error al guardar:", e)
        return

    # La señal de renovación la calculó MySQL; se lee para mostrarla
    cursor.execute(
        "SELECT fecha_limite_renovacion FROM registro_calificado WHERE id_registro_calificado = %s",
        (id_registro,)
    )
    limite = cursor.fetchone()[0]
    print("\n✅ Registro calificado agregado correctamente")
    print(f"   Vigencia:                 {inicio} → {fin}")
    for n in fechas.NUMEROS_AUTOEVALUACION:
        print(f"   Autoevaluación {n} programada: {fechas.fecha_de_autoevaluacion(inicio, n)}")
    print(f"   Señal de renovación desde: {limite}")
    ui.pausa()


def mostrar_registros_programa(id_programa):
    # Imprime los registros calificados de un programa con su estado de hoy y sus
    # autoevaluaciones (programada, real y si fue ajustada). Devuelve cuántos hay.
    # La usan Calidad de centro (consultar) y Dirección General (detalle de programa).
    # v_registro_estado ya trae el estado (vigente / por_renovar / vencido / renovado)
    cursor.execute(
        """SELECT id_registro_calificado, codigo_registro, fecha_inicio, fecha_fin,
                  fecha_limite_renovacion, dias_para_vencer, estado_registro
           FROM v_registro_estado
           WHERE id_programaFK = %s
           ORDER BY fecha_inicio""",
        (id_programa,)
    )
    registros = cursor.fetchall()
    if not registros:
        print("Ese programa no tiene registro calificado")
        return 0

    print(f"\nRegistros del programa {id_programa}:")
    for r in registros:
        # r[0]=id  r[1]=código  r[2]=inicio  r[3]=fin  r[4]=límite renovación
        # r[5]=días para vencer  r[6]=estado
        print(f"  ID: {r[0]} | {r[1]} | ESTADO: {r[6].upper()}")
        print(f"      Vigencia: {r[2]:%Y-%m-%d} → {r[3]:%Y-%m-%d}  (faltan {r[5]} días)")
        print(f"      Señal de renovación desde: {r[4]}")

        cursor.execute(
            """SELECT numero_autoevaluacion, fecha_programada, fecha_autoevaluacion,
                      estado_autoevaluacion, fecha_programada_original, motivo_ajuste
               FROM autoevaluacion
               WHERE id_registro_calificadoFK = %s
               ORDER BY numero_autoevaluacion""",
            (r[0],)
        )
        for a in cursor.fetchall():
            # a[0]=número a[1]=programada a[2]=real a[3]=estado a[4]=original a[5]=motivo
            real = a[2] if a[2] else "sin iniciar"
            print(f"      Autoevaluación {a[0]}: programada {a[1]} | real: {real} | {a[3]}")
            if a[4] and a[4] != a[1]:
                print(f"         ↳ AJUSTADA (original {a[4]}). Motivo: {a[5]}")
        print("  -------------------------")
    return len(registros)


def consultar_registro_calificado(usuario):
    # Calidad: elige un programa de SU centro y ve sus registros
    # Solo los programas del centro del usuario
    programas = listas.listar_programas(id_centro=usuario["id_centro"])
    id_programa = ui.elegir_opcion("Programas disponibles", programas)
    if id_programa is None:
        return
    mostrar_registros_programa(id_programa)
    ui.pausa()


def mostrar_alertas_renovacion(usuario):
    # Muestra los registros del CENTRO del usuario que ya están "por renovar"
    # (faltan 367 días o menos) o "vencidos". Devuelve cuántos mostró.
    cursor.execute(
        """SELECT v.codigo_registro, p.nombre_programa, v.fecha_fin,
                  v.dias_para_vencer, v.estado_registro
           FROM v_registro_estado v
           INNER JOIN programa p ON v.id_programaFK = p.id_programa
           WHERE p.id_centro_formacionFK = %s
             AND v.estado_registro IN ('por_renovar', 'vencido')
           ORDER BY v.fecha_fin""",
        (usuario["id_centro"],)
    )
    alertas = cursor.fetchall()
    if not alertas:
        return 0

    print("\n⚠️  ALERTAS DE RENOVACIÓN DE TU CENTRO")
    for a in alertas:
        # a[0]=código  a[1]=programa  a[2]=fin  a[3]=días para vencer  a[4]=estado
        if a[4] == "vencido":
            print(f"  🔴 VENCIDO  [{a[0]}] {a[1]} (venció el {a[2]:%Y-%m-%d})")
        else:
            print(f"  🟠 POR RENOVAR  [{a[0]}] {a[1]} (vence el {a[2]:%Y-%m-%d}, faltan {a[3]} días)")
    return len(alertas)