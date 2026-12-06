# ============================================================================
# calidad/ajustes.py  ->  AJUSTAR LA FECHA DE UNA AUTOEVALUACIÓN
# Solo la fecha PROGRAMADA de la autoevaluación 1 o 2, y solo de programas del
# centro del usuario. La fecha del registro calificado NO se toca (la fija el
# Ministerio). Queda guardada la fecha original y el motivo.
# ============================================================================
import datetime
from dateutil.relativedelta import relativedelta
import config.conexion as conexion
from utils import ui
import calidad.fechas as fechas
import calidad.autoevaluaciones as autoevaluaciones
import calidad.selectores as selectores

connect = conexion.conectar()
database = connect[0]
cursor = connect[1]


def ajustar_fecha_autoevaluacion(usuario):
    # Solo programas del centro de quien está logueado
    id_registro, id_auto = selectores.elegir_hasta_autoevaluacion(usuario["id_centro"])
    if not id_auto:
        return

    # Se trae también el número para poder mostrar "Autoevaluación N: nombre"
    cursor.execute(
        """SELECT a.nombre_autoevaluacion, a.numero_autoevaluacion, a.fecha_programada,
                  a.estado_autoevaluacion, r.fecha_fin
           FROM autoevaluacion a
           INNER JOIN registro_calificado r ON a.id_registro_calificadoFK = r.id_registro_calificado
           WHERE a.id_autoevaluacion = %s""",
        (id_auto,)
    )
    nombre, numero, actual, estado, fin_registro = cursor.fetchone()
    nombre = autoevaluaciones.etiqueta(numero, nombre)
    fin = fechas.a_fecha(fin_registro)
    if estado == "cerrada":
        print("Esa autoevaluación ya está cerrada; no se puede ajustar.")
        return

    print(f"\n{nombre}: programada para {actual}. El registro vence el {fin}.")
    # Se acepta una fecha (AAAA-MM-DD) o una cantidad de meses a agregar (ej: 6)
    while True:
        texto = input("Nueva fecha AAAA-MM-DD, o meses a agregar (ej: 6): ").strip()
        if texto.isdigit():
            nueva = fechas.a_fecha(actual) + relativedelta(months=int(texto))
        else:
            try:
                nueva = datetime.datetime.strptime(texto, "%Y-%m-%d").date()
            except ValueError:
                print("Escribe una fecha AAAA-MM-DD o un número de meses.")
                continue
        break

    if nueva > fin:
        print(f"❌ La nueva fecha ({nueva}) no puede ser después del fin del registro ({fin}).")
        return

    # El motivo es obligatorio
    motivo = ""
    while not motivo:
        motivo = input("Motivo del ajuste (obligatorio): ").strip()

    try:
        ui.barra_carga("Guardando ajuste")
        # La primera vez que se ajusta se conserva la fecha original
        cursor.execute(
            """UPDATE autoevaluacion
               SET fecha_programada_original = COALESCE(fecha_programada_original, fecha_programada),
                   fecha_programada = %s,
                   motivo_ajuste = %s
               WHERE id_autoevaluacion = %s""",
            (nueva, motivo, id_auto)
        )
        database.commit()
        print(f"✅ {nombre} ahora está programada para {nueva}.")
    except Exception as e:
        database.rollback()
        print("❌ Error al ajustar:", e)