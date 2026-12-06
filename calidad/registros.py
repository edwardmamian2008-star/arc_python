# ============================================================================
# calidad/registros.py  ->  REGISTROS CALIFICADOS
# Agregar (con fechas automáticas), consultar y alertas de renovación.
# Las autoevaluaciones se crean aparte (gestion_autoevaluaciones.py).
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
    # AUTOMÁTICO: la fecha fin (inicio + 7 años) se calcula sola. Solo se pide el inicio.
    # Las autoevaluaciones YA NO se crean aquí: se crean después, cuando corresponda,
    # en Autoevaluaciones -> Crear autoevaluación (aquí solo se muestra para cuándo
    # están programadas, a los 30 y 60 meses).
    # Solo los programas del centro del usuario.
    programas = listas.listar_programas(id_centro=usuario["id_centro"])
    id_programa = ui.elegir_opcion("Programas disponibles", programas)
    if id_programa is None:
        return

    codigo = ui.pedir_texto("Código del registro (ej: RC-2026-001)")
    inicio = fechas.pedir_fecha("Fecha de inicio (la de la resolución) AAAA-MM-DD [hoy]")

    # Ya NO se pregunta si es renovación al crear el registro.
    # La renovación se maneja después, cuando el registro esté cerca de vencer.
    id_anterior = None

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
    print(f"   Vigencia:                  {inicio} → {fin}   ({fechas.texto_plazo(fin)})")
    print(f"   Señal de renovación desde: {fechas.a_fecha(limite)}   ({fechas.texto_plazo(limite)})")
    for n in fechas.NUMEROS_AUTOEVALUACION:
        prog = fechas.fecha_de_autoevaluacion(inicio, n)
        print(f"   Autoevaluación {n}: programada para {prog}   ({fechas.texto_plazo(prog)})")
    print("   Las autoevaluaciones se crean después en: Autoevaluaciones → Crear autoevaluación")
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
        print("Ese programa no tiene registros calificados.")
        return 0

    for r in registros:
        # r[0]=id  r[1]=código  r[2]=inicio  r[3]=fin  r[4]=limite  r[5]=días  r[6]=estado
        print(f"\n  [{r[0]}] {r[1]}  |  {r[6].upper()}")
        print(f"      Vigencia: {r[2]:%Y-%m-%d} → {r[3]:%Y-%m-%d}")
        print(f"      Límite renovación: {r[4]}  (faltan {r[5]} días para vencer)")

        # Autoevaluaciones ya creadas de este registro, por número
        cursor.execute(
            """SELECT numero_autoevaluacion, fecha_programada, fecha_autoevaluacion,
                      estado_autoevaluacion, fecha_programada_original, motivo_ajuste,
                      nombre_autoevaluacion
               FROM autoevaluacion
               WHERE id_registro_calificadoFK = %s
               ORDER BY numero_autoevaluacion""",
            (r[0],)
        )
        creadas = {a[0]: a for a in cursor.fetchall()}
        for n in fechas.NUMEROS_AUTOEVALUACION:
            a = creadas.get(n)
            if a is None:
                # Todavía no se creó: se muestra para cuándo está programada
                prog = fechas.fecha_de_autoevaluacion(fechas.a_fecha(r[2]), n)
                print(f"      Autoevaluación {n}: SIN CREAR | programada {prog}  ({fechas.texto_plazo(prog)})")
                continue
            # a[0]=número  a[1]=programada  a[2]=real  a[3]=estado
            # a[4]=original  a[5]=motivo  a[6]=nombre
            real = a[2] if a[2] else "—"
            ajuste = ""
            if a[4] and a[1] != a[4]:
                ajuste = f" (ajustada desde {a[4]}"
                if a[5]:
                    ajuste += f": {a[5]}"
                ajuste += ")"
            print(f"      {autoevaluaciones.etiqueta(a[0], a[6])}: "
                  f"programada {a[1]} | real: {real} | {a[3]}{ajuste}")
    return len(registros)


def consultar_registro_calificado(usuario):
    # El usuario elige un programa de su centro y ve todos sus registros + autoevaluaciones.
    programas = listas.listar_programas(id_centro=usuario["id_centro"])
    id_programa = ui.elegir_opcion("Programas disponibles", programas)
    if id_programa is None:
        return
    mostrar_registros_programa(id_programa)
    ui.pausa()


def mostrar_alertas_renovacion(usuario):
    # Muestra los registros del centro que están por renovar o ya vencidos.
    # Devuelve cuántas alertas hay (sirve para saber si imprimir "no hay alertas").
    cursor.execute(
        """SELECT v.codigo_registro, v.fecha_fin, v.fecha_limite_renovacion,
                  v.dias_para_vencer, v.estado_registro, p.nombre_programa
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

    print("\n===== ALERTAS DE RENOVACIÓN =====")
    for a in alertas:
        # a[0]=código  a[1]=fin  a[2]=limite  a[3]=días  a[4]=estado  a[5]=programa
        print(f"  [{a[4].upper()}] {a[0]} — {a[5]}")
        print(f"      Vence: {a[1]:%Y-%m-%d}  |  Límite renovación: {a[2]}  |  Faltan {a[3]} días")
    return len(alertas)