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
#     "Completa" = todas las evidencias con documento y con TODOS sus roles calificados.
#     No hay excepciones: si falta un rol por calificar, no se puede cerrar.
#     (o dejarla para después).
#   - Las fechas programadas (a los 30 y 60 meses) se calculan solas desde el
#     inicio del registro y se muestran para que se vea cuánto tiempo hay.
#   - "Ver notas" muestra la nota por condición y la nota del programa (vistas v_nota_*),
#     con cuántos roles calificaron cada evidencia.
# ============================================================================
import datetime
import config.conexion as conexion
from catalogos import listas
from utils import ui
import calidad.fechas as fechas
import calidad.ajustes as ajustes
import calidad.autoevaluaciones as autoevaluaciones
import calidad.selectores as selectores
import calidad.reparto as reparto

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
    # Se mantiene "Crear autoevaluación" (sugerencia del equipo de desarrollo).
    while True:
        print("""
===== AUTOEVALUACIONES =====
  1 - Ver autoevaluaciones de un programa
  2 - Ver notas de una autoevaluación
  3 - Crear autoevaluación
  4 - Cerrar una autoevaluación
  5 - Cambiar el nombre de una autoevaluación
  6 - Ajustar fechas de autoevaluación
  7 - Ver reparto de evaluadores
  8 - Volver
""")
        opcion = input("Elige una opción: ").strip()

        if opcion == "1":
            ver_autoevaluaciones(usuario)
        elif opcion == "2":
            ver_notas_autoevaluacion(usuario)
        elif opcion == "3":
            crear_autoevaluacion(usuario)
        elif opcion == "4":
            cerrar_autoevaluacion(usuario)
        elif opcion == "5":
            renombrar_autoevaluacion(usuario)
        elif opcion == "6":
            ajustes.ajustar_fecha_autoevaluacion(usuario)
        elif opcion == "7":
            ver_reparto(usuario)
        elif opcion == "8":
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
            print(f"        {_resumen_nota(a[0])}")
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


def _resumen_nota(id_auto):
    # Una línea con la nota del programa en esta autoevaluación (vista v_nota_autoevaluacion).
    # La nota de cada evidencia solo existe cuando TODOS sus roles ya calificaron.
    # La del programa pesa cada condición sobre el 100% total, por eso se marca PARCIAL
    # hasta que todas las evidencias estén completas.
    cursor.execute(
        """SELECT nota_programa, porcentaje, grado_cumplimiento,
                  evidencias_calificadas, evidencias_total, ponderacion_calificada
           FROM v_nota_autoevaluacion WHERE id_autoevaluacion = %s""",
        (id_auto,)
    )
    f = cursor.fetchone()
    if not f or f[0] is None:
        return "Nota del programa: sin evidencias completas todavía (faltan roles por calificar)"
    if f[3] >= f[4]:
        estado = "COMPLETA"
    else:
        estado = (f"PARCIAL: {int(f[3])} de {int(f[4])} evidencias completas, "
                  f"condiciones con nota = {f[5]:.0f}% del 100%")
    return f"Nota del programa: {f[0]:.2f} / 5  ({f[1]:.0f}%) — {f[2]}  [{estado}]"


def ver_notas_autoevaluacion(usuario):
    # Notas de una autoevaluación: por condición y la del programa. Después se puede
    # abrir el detalle de una condición para ver cada evidencia y cuántos roles la calificaron.
    # Todo sale de las vistas v_nota_* (se recalculan solas cuando alguien califica).
    id_registro, id_auto = selectores.elegir_hasta_autoevaluacion(usuario["id_centro"])
    if not id_auto:
        return
    nombre, numero, estado, _, _ = _datos(id_auto)

    # Una fila por condición, con o sin notas todavía (LEFT JOIN)
    cursor.execute(
        """SELECT c.id_condicion, c.numero_condicion, c.nombre_condicion, c.ponderacion_condicion,
                  COALESCE(nc.evidencias_calificadas, 0),
                  (SELECT COUNT(*) FROM evidencia e WHERE e.id_condicionFK = c.id_condicion),
                  nc.nota_condicion, nc.grado_cumplimiento
           FROM condicion c
           LEFT JOIN v_nota_condicion nc
                  ON nc.id_condicion = c.id_condicion AND nc.id_autoevaluacionFK = %s
           ORDER BY c.numero_condicion""",
        (id_auto,)
    )
    condiciones = cursor.fetchall()

    print(f"\n===== NOTAS: {autoevaluaciones.etiqueta(numero, nombre)}  ({ETIQUETAS_ESTADO.get(estado, estado)}) =====")
    for c in condiciones:
        # c[0]=id c[1]=número c[2]=nombre c[3]=ponderación c[4]=evidencias calificadas
        # c[5]=evidencias total c[6]=nota c[7]=nivel
        if c[6] is None:
            nota = "sin nota (ninguna evidencia con todos sus roles)"
        else:
            nota = f"{c[6]:.2f}  {c[7]}"
            if c[4] < c[5]:
                nota += "  (parcial)"
        print(f"  ({c[1]}) {c[2]}  [{c[3]:.0f}%]")
        print(f"        evidencias calificadas {c[4]}/{c[5]}  →  {nota}")
    print(f"\n  {_resumen_nota(id_auto)}")

    # Detalle opcional de una condición
    while True:
        texto = input("\nNúmero de condición para ver su detalle (Enter = salir): ").strip()
        if not texto:
            break
        elegida = next((c for c in condiciones if str(c[1]) == texto), None)
        if elegida is None:
            print("  Escribe el número de una condición de la lista (1 al 9).")
            continue
        _detalle_condicion(id_auto, elegida)
    return


def _detalle_condicion(id_auto, condicion):
    # Cada evidencia de la condición: cuántos roles ya calificaron (barrita) y su nota.
    # La nota de la evidencia aparece SOLO cuando calificaron todos los roles esperados.
    cursor.execute(
        """SELECT e.codigo_evidencia, e.nombre_evidencia,
                  ne.roles_que_calificaron,
                  COALESCE(ne.roles_esperados,
                           (SELECT COUNT(*) FROM evidencia_rol er WHERE er.id_evidenciaFK = e.id_evidencia)),
                  ne.nota_evidencia, ne.grado_cumplimiento
           FROM evidencia e
           LEFT JOIN v_nota_evidencia ne
                  ON ne.id_evidenciaFK = e.id_evidencia AND ne.id_autoevaluacionFK = %s
           WHERE e.id_condicionFK = %s
           ORDER BY e.orden_evidencia""",
        (id_auto, condicion[0])
    )
    print(f"\n--- Condición ({condicion[1]}) {condicion[2]} ---")
    for e in cursor.fetchall():
        # e[0]=código e[1]=nombre e[2]=roles que calificaron e[3]=roles esperados e[4]=nota e[5]=nivel
        calificaron = int(e[2] or 0)
        esperados = int(e[3] or 0)
        barra = ui.barra_progreso(calificaron, esperados, ancho=8)
        if e[4] is not None:
            resultado = f"{e[4]:.2f}  {e[5]}"
        else:
            resultado = f"sin nota todavía (faltan {max(esperados - calificaron, 0)} rol(es))"
        print(f"  [{e[0]}] {e[1]}")
        print(f"        roles que calificaron {barra}  →  {resultado}")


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


def _mostrar_faltantes(faltantes, limite=12):
    # Lista qué le falta a cada evidencia incompleta (máximo "limite" para no llenar la pantalla)
    print("\n   Lo que falta:")
    for codigo, nombre, tiene_doc, notas, roles in faltantes[:limite]:
        print(f"   ▸ [{codigo}] {nombre}")
        if not tiene_doc:
            print("        - sin documento")
        for rol, motivo in roles:
            print(f"        - {rol}: {motivo}")
    if len(faltantes) > limite:
        print(f"   ... y {len(faltantes) - limite} evidencia(s) más.")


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

    # Solo se cierra si TODAS las evidencias tienen documento y TODOS sus roles calificaron.
    # No hay excepciones: si falta algo, se muestra qué es y no se cierra.
    total, completas, sin_doc, sin_cal = autoevaluaciones.avance_autoevaluacion(id_auto)
    if completas < total:
        faltantes = autoevaluaciones.evidencias_incompletas(id_auto)
        print(f"\n❌ No se puede cerrar '{etiq}': está incompleta.")
        print(f"   Evidencias completas: {completas} de {total}")
        print(f"   Sin documento: {sin_doc} | Con roles sin calificar (o sin asignar): {sin_cal}")
        _mostrar_faltantes(faltantes)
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


def ver_reparto(usuario):
    # Muestra cómo va el reparto automático de una autoevaluación:
    # por rol (personas registradas, evidencias cubiertas, evidencias sin nadie)
    # y por persona (cuántas le tocaron y cuántas ya calificó).
    # No quita ni cambia la lógica de crear/cerrar autoevaluaciones.
    id_registro, id_auto = selectores.elegir_hasta_autoevaluacion(usuario["id_centro"])
    if not id_auto:
        return

    # Por si la autoevaluación se creó antes del fix de columnas: completa roles y asignaciones
    try:
        nuevas = reparto.sincronizar_asignaciones(id_auto)
        database.commit()
        if nuevas:
            print(f"\n(Se completaron {nuevas} asignaciones que faltaban.)")
    except Exception as e:
        database.rollback()
        print(f"⚠️  No se pudo sincronizar el reparto: {e}")

    print("\n===== REPARTO POR ROL =====")
    print(f"{'Rol':<40} {'Personas':>8} {'Evidencias':>10} {'Cubiertas':>10} {'Sin nadie':>10}")
    print("-" * 80)
    filas = reparto.resumen_reparto(id_auto)
    if not filas:
        print("  (sin reglas de roles en esta autoevaluación)")
    else:
        for nombre, personas, evid, ok, nadie in filas:
            print(f"{nombre:<40} {personas:>8} {evid:>10} {ok:>10} {nadie:>10}")

    print("\n===== CARGA POR EVALUADOR =====")
    carga = reparto.carga_evaluadores(id_auto)
    if not carga:
        print("  (nadie tiene asignaciones todavía)")
    else:
        print(f"{'Nombre':<30} {'Rol':<35} {'Asignadas':>9} {'Calificadas':>11}")
        print("-" * 90)
        for nombres, apellidos, rol, asig, cal in carga:
            print(f"{(nombres + ' ' + (apellidos or '')):<30} {rol:<35} {asig:>9} {cal:>11}")

    ui.pausa()
