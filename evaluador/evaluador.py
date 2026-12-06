# ============================================================================
# evaluador/evaluador.py  ->  PANEL DEL EVALUADOR
# Es el menú que ven todos los usuarios que NO son de Calidad (instructores,
# aprendices, subdirectores, etc.). Desde aquí:
#   1) ven las evidencias que Calidad les asignó
#   2) califican cada evidencia con una NOTA de 0 a 5 (con decimales)
#   3) corrigen una nota ya puesta mientras la autoevaluación siga abierta (en_curso)
#
# Cómo se califica:
#   - El evaluador escribe una nota libre entre 0 y 5 (ej. 3.4 o 4,9).
#   - El sistema le dice a qué NIVEL corresponde según la escala de valoración
#     (Tabla 6): 3.4 -> Insatisfactoriamente, 4.9 -> Plenamente.
#   - Solo se pueden calificar evidencias que ya tienen documento (estado 'cargada').
#   - Los promedios (evidencia, condición, programa) los calculan las vistas
#     v_nota_* de la base de datos; aquí solo se guarda la nota de cada evaluador.
# ============================================================================
from decimal import Decimal, InvalidOperation
import config.conexion as conexion
from utils import ui
import calidad.autoevaluaciones as autoevaluaciones

# Conexión compartida (la misma para todo el programa)
connect = conexion.conectar()
database = connect[0]
cursor = connect[1]


def menu(usuario):
    # "usuario" es el diccionario que devolvió identificar() en el login
    id_usuario = usuario["id"]
    nombre = usuario["nombres"]

    # El menú se repite hasta que elija la opción 4 (Salir)
    while True:
        print(f"\n===== PANEL EVALUADOR: {nombre} =====")
        print("1 - Ver mis evidencias asignadas")
        print("2 - Calificar una evidencia")
        print("3 - Corregir una calificación")
        print("4 - Salir")

        opcion = input("Elige una opción: ").strip()

        if opcion == "1":
            ver_mis_evidencias(id_usuario)
        elif opcion == "2":
            calificar_evidencia(id_usuario)
        elif opcion == "3":
            corregir_calificacion(id_usuario)
        elif opcion == "4":
            # break sale del while y se vuelve al menú anterior
            break
        else:
            print("Opción no válida")


def nivel_de_nota(nota):
    # Devuelve el nombre del nivel que le corresponde a una nota, según la tabla
    # escala_valoracion: el nivel MÁS ALTO cuyo mínimo no supera la nota.
    # Ejemplo: 3.40 -> "Insatisfactoriamente", 4.90 -> "Plenamente".
    cursor.execute(
        """SELECT grado_cumplimiento FROM escala_valoracion
           WHERE nota_minima <= %s ORDER BY nota_minima DESC LIMIT 1""",
        (nota,)
    )
    fila = cursor.fetchone()
    return fila[0] if fila else "Sin nivel"


def mostrar_escala():
    # Muestra la escala de valoración (Tabla 6) para que el evaluador sepa en qué
    # rango cae cada nota. Viene de la vista v_escala_rangos.
    cursor.execute("""
        SELECT grado_cumplimiento, nota_minima, nota_maxima, porcentaje_minimo, porcentaje_maximo
        FROM v_escala_rangos ORDER BY nota_minima
    """)
    print("\n  ESCALA DE VALORACIÓN")
    for g in cursor.fetchall():
        # g[0]=nivel  g[1]=nota mínima  g[2]=nota máxima  g[3]=% mínimo  g[4]=% máximo
        print(f"    {g[0]:<22} {g[1]:.2f} a {g[2]:.2f}   ({g[3]:.0f}% a {g[4]:.0f}%)")


def pedir_nota():
    # Pide la nota hasta que sea válida: número entre 0 y 5, máximo 2 decimales.
    # Acepta coma o punto (4,5 o 4.5). Si solo presiona Enter se cancela (None).
    while True:
        texto = input("\nNota de 0 a 5 (ej. 4.3) [Enter = cancelar]: ").strip().replace(",", ".")
        if not texto:
            return None
        try:
            nota = Decimal(texto)
        except InvalidOperation:
            print("  Escribe un número (ej. 3.8).")
            continue
        # is_finite() descarta textos como "nan" o "inf" que Decimal sí acepta
        if not nota.is_finite():
            print("  Escribe un número (ej. 3.8).")
        elif nota < 0 or nota > 5:
            print("  La nota debe estar entre 0 y 5.")
        elif nota != nota.quantize(Decimal("0.01")):
            print("  Máximo 2 decimales (ej. 4.25).")
        else:
            return nota.quantize(Decimal("0.01"))


def ver_mis_evidencias(id_usuario):
    # Lista TODAS las evidencias asignadas a este usuario, con su estado y su nota.
    # Une las tablas:
    #   asignacion_evidencia (a) -> la asignación, su estado y su nota
    #   evidencia (e)            -> código y nombre de la evidencia
    #   condicion (c)            -> a qué condición pertenece
    #   autoevaluacion (au)      -> a qué autoevaluación pertenece
    #   registro_calificado (rc) y programa (p) -> de qué programa es
    # La subconsulta del final busca el nivel de la nota (solo si ya la calificó).
    # ORDER BY CASE: primero las listas para calificar ('cargada'), luego las que
    # esperan documento ('pendiente') y al final las ya calificadas ('revisada').
    cursor.execute("""
        SELECT a.id_asignacion, e.codigo_evidencia, e.nombre_evidencia, a.estado,
               c.nombre_condicion, a.observaciones,
               p.nombre_programa, au.nombre_autoevaluacion, au.numero_autoevaluacion,
               a.nota,
               (SELECT es.grado_cumplimiento FROM escala_valoracion es
                WHERE es.nota_minima <= ROUND(a.nota, 2)
                ORDER BY es.nota_minima DESC LIMIT 1) AS nivel,
               a.observacion_evaluador
        FROM asignacion_evidencia a
        INNER JOIN evidencia e ON a.id_evidenciaFK = e.id_evidencia
        INNER JOIN condicion c ON e.id_condicionFK = c.id_condicion
        INNER JOIN autoevaluacion au ON a.id_autoevaluacionFK = au.id_autoevaluacion
        INNER JOIN registro_calificado rc ON au.id_registro_calificadoFK = rc.id_registro_calificado
        INNER JOIN programa p ON rc.id_programaFK = p.id_programa
        WHERE a.id_usuarioFK = %s
        ORDER BY CASE a.estado WHEN 'cargada' THEN 1 WHEN 'pendiente' THEN 2 ELSE 3 END,
                 c.numero_condicion, e.orden_evidencia
    """, (id_usuario,))

    asignaciones = cursor.fetchall()

    # Si la lista viene vacía, se avisa y se vuelve al menú
    if not asignaciones:
        print("\n❌ No tienes evidencias asignadas.")
        ui.pausa()
        return

    print("\n--- MIS EVIDENCIAS ASIGNADAS ---")
    for a in asignaciones:
        # Cada fila "a" es una tupla; los números son la posición en el SELECT:
        #   a[0]=id_asignacion  a[1]=código  a[2]=nombre evidencia  a[3]=estado
        #   a[4]=condición  a[5]=observaciones (de Calidad)  a[6]=programa
        #   a[7]=nombre autoevaluación  a[8]=número autoevaluación
        #   a[9]=nota  a[10]=nivel de la nota
        # Íconos: 🟢 cargada (lista para calificar), 🔴 pendiente (falta el
        # documento), ✅ revisada (ya calificada)
        icono = "🟢" if a[3] == "cargada" else "🔴" if a[3] == "pendiente" else "✅"
        print(f"  {icono} [{a[1]}] {a[2]}")
        print(f"     Programa: {a[6]} | {autoevaluaciones.etiqueta(a[8], a[7])}")
        print(f"     Condición: {a[4]} | Estado: {a[3].upper()}")
        if a[3] == "pendiente":
            print("     (Aún no hay documento subido; podrás calificarla cuando lo suban)")
        # Solo se muestra la nota si ya fue calificada (porcentaje = nota x 20)
        if a[9] is not None:
            print(f"     Mi calificación: {a[9]:.2f} → {a[10]} ({a[9] * 20:.0f}%)")
        # a[11]=lo que escribió el evaluador al calificar
        if a[11]:
            print(f"     Mi observación: {a[11]}")
        # Solo se muestra la observación de Calidad si tiene algo escrito
        if a[5]:
            print(f"     Observación de Calidad: {a[5]}")
    ui.pausa()


def calificar_evidencia(id_usuario):
    # --- Paso 1: traer las evidencias de este usuario LISTAS para calificar ---
    # Solo las que están 'cargada': ya tienen documento y todavía no se califican.
    cursor.execute("""
        SELECT a.id_asignacion, e.id_evidencia, e.codigo_evidencia, e.nombre_evidencia,
               p.nombre_programa, au.nombre_autoevaluacion, au.numero_autoevaluacion,
               a.id_autoevaluacionFK
        FROM asignacion_evidencia a
        INNER JOIN evidencia e ON a.id_evidenciaFK = e.id_evidencia
        INNER JOIN condicion c ON e.id_condicionFK = c.id_condicion
        INNER JOIN autoevaluacion au ON a.id_autoevaluacionFK = au.id_autoevaluacion
        INNER JOIN registro_calificado rc ON au.id_registro_calificadoFK = rc.id_registro_calificado
        INNER JOIN programa p ON rc.id_programaFK = p.id_programa
        WHERE a.id_usuarioFK = %s AND a.estado = 'cargada'
          AND au.estado_autoevaluacion = 'en_curso'
        ORDER BY c.numero_condicion, e.orden_evidencia
    """, (id_usuario,))

    listas = cursor.fetchall()

    if not listas:
        # Se distingue si es porque no tiene nada o porque aún faltan documentos
        cursor.execute(
            "SELECT COUNT(*) FROM asignacion_evidencia WHERE id_usuarioFK = %s AND estado = 'pendiente'",
            (id_usuario,)
        )
        esperando = cursor.fetchone()[0]
        if esperando:
            print(f"\nNo tienes evidencias listas para calificar. "
                  f"({esperando} están esperando que Calidad suba el documento)")
        else:
            print("\nNo tienes evidencias pendientes por calificar.")
        ui.pausa()
        return

    # --- Paso 2: el usuario elige cuál calificar ---
    # r[0]=id_asignacion r[1]=id_evidencia r[2]=código r[3]=nombre r[4]=programa
    # r[5]=nombre auto r[6]=número auto r[7]=id_autoevaluacion
    opciones = [
        (r[0], f"[{r[2]}] {r[3]}  — {r[4]} | {autoevaluaciones.etiqueta(r[6], r[5])}")
        for r in listas
    ]
    id_asignacion = ui.elegir_opcion("¿Qué evidencia vas a calificar?", opciones)
    if id_asignacion is None:
        return

    # Datos de la evidencia elegida (se busca en "listas" por su id de asignación)
    elegida = next(r for r in listas if r[0] == id_asignacion)
    id_evidencia, codigo, nombre_evid, id_auto = elegida[1], elegida[2], elegida[3], elegida[7]

    # --- Paso 3: mostrar lo que se va a calificar ---
    # Descripción de la evidencia y los documentos que subió Calidad
    cursor.execute("SELECT descripcion_evidencia FROM evidencia WHERE id_evidencia = %s", (id_evidencia,))
    descripcion = cursor.fetchone()[0]
    cursor.execute(
        """SELECT nombre_documental, fecha_documental FROM evidencia_documental
           WHERE id_evidenciaFK = %s AND id_autoevaluacionFK = %s ORDER BY fecha_documental""",
        (id_evidencia, id_auto)
    )
    documentos = cursor.fetchall()

    print(f"\n=== [{codigo}] {nombre_evid} ===")
    print(descripcion)
    print("\nDocumentos subidos:")
    for d in documentos:
        print(f"  📄 {d[0]}  ({d[1]})")

    # --- Paso 4: pedir la nota y mostrar a qué nivel corresponde ---
    mostrar_escala()
    nota = pedir_nota()
    if nota is None:
        print("No se calificó la evidencia.")
        return

    nivel = nivel_de_nota(nota)
    print(f"\n  Nota {nota:.2f}  →  {nivel}  ({nota * 20:.0f}%)")

    # La observación es opcional: si solo presiona Enter queda como texto vacío
    obs = input("Observación del evaluador (opcional): ").strip()

    resp = input(f"¿Guardar la nota {nota:.2f} ({nivel}) para [{codigo}]? (si/no) [no]: ").strip().lower()
    if resp not in ("si", "sí", "s"):
        print("No se guardó la calificación.")
        return

    # --- Paso 5: guardar la calificación ---
    # No se crea una fila nueva: se ACTUALIZA la asignación existente para marcarla
    # como 'revisada' y guardar la nota, la observación y la fecha.
    # NOW() = fecha y hora actual de MySQL.
    # "AND estado = 'cargada'" evita calificar dos veces la misma asignación, y
    # "AND id_usuarioFK" asegura que solo califique el dueño de la asignación.
    sql = """
        UPDATE asignacion_evidencia
        SET estado = 'revisada',
            nota = %s,
            observacion_evaluador = %s,
            fecha_calificacion = NOW()
        WHERE id_asignacion = %s AND id_usuarioFK = %s AND estado = 'cargada'
          AND id_autoevaluacionFK IN (SELECT id_autoevaluacion FROM autoevaluacion
                                      WHERE estado_autoevaluacion = 'en_curso')
    """
    try:
        ui.barra_carga("Calificando")
        cursor.execute(sql, (nota, obs, id_asignacion, id_usuario))
        if cursor.rowcount == 0:
            # Nada se modificó: ya no estaba 'cargada' (por ejemplo, Calidad la borró)
            database.rollback()
            print("❌ No se pudo calificar: la evidencia ya no está disponible.")
        else:
            # commit() guarda de verdad el cambio en la base de datos
            database.commit()
            print(f"✅ Evidencia calificada: {nota:.2f} → {nivel}")
    except Exception as e:
        # rollback = deshacer lo que se alcanzó a escribir
        database.rollback()
        print("❌ Error al calificar:", e)
    ui.pausa()


def corregir_calificacion(id_usuario):
    # Cambia la nota de una evidencia que YA calificaste. Solo mientras la autoevaluación
    # siga abierta (en_curso): una autoevaluación cerrada ya no admite cambios.
    # La asignación sigue 'revisada'; solo se actualiza la nota, la observación y la fecha.
    cursor.execute("""
        SELECT a.id_asignacion, e.codigo_evidencia, e.nombre_evidencia, p.nombre_programa,
               au.nombre_autoevaluacion, au.numero_autoevaluacion, a.nota, a.observacion_evaluador
        FROM asignacion_evidencia a
        INNER JOIN evidencia e ON a.id_evidenciaFK = e.id_evidencia
        INNER JOIN condicion c ON e.id_condicionFK = c.id_condicion
        INNER JOIN autoevaluacion au ON a.id_autoevaluacionFK = au.id_autoevaluacion
        INNER JOIN registro_calificado rc ON au.id_registro_calificadoFK = rc.id_registro_calificado
        INNER JOIN programa p ON rc.id_programaFK = p.id_programa
        WHERE a.id_usuarioFK = %s AND a.estado = 'revisada'
          AND au.estado_autoevaluacion = 'en_curso'
        ORDER BY c.numero_condicion, e.orden_evidencia
    """, (id_usuario,))
    calificadas = cursor.fetchall()

    if not calificadas:
        print("\nNo tienes calificaciones que se puedan corregir "
              "(solo se corrigen las de autoevaluaciones abiertas).")
        ui.pausa()
        return

    # r[0]=id_asignacion r[1]=código r[2]=nombre r[3]=programa r[4]=nombre auto
    # r[5]=número auto r[6]=nota actual r[7]=observación actual
    opciones = [
        (r[0], f"[{r[1]}] {r[2]}  — {r[3]} | {autoevaluaciones.etiqueta(r[5], r[4])} | nota {r[6]:.2f}")
        for r in calificadas
    ]
    id_asignacion = ui.elegir_opcion("¿Cuál calificación vas a corregir?", opciones)
    if id_asignacion is None:
        return
    elegida = next(r for r in calificadas if r[0] == id_asignacion)
    codigo, nota_actual, obs_actual = elegida[1], elegida[6], elegida[7] or ""

    print(f"\n=== [{codigo}] {elegida[2]} ===")
    print(f"Calificación actual: {nota_actual:.2f} → {nivel_de_nota(nota_actual)}")
    if obs_actual:
        print(f"Observación actual: {obs_actual}")

    mostrar_escala()
    nota = pedir_nota()
    if nota is None:
        print("No se cambió la calificación.")
        return
    if nota == nota_actual:
        print("Esa es la misma nota que ya tenías; no hay nada que corregir.")
        ui.pausa()
        return

    nivel = nivel_de_nota(nota)
    print(f"\n  Nota {nota_actual:.2f}  →  {nota:.2f}  ({nivel}, {nota * 20:.0f}%)")
    obs = input("Observación (Enter = dejar la anterior): ").strip() or obs_actual

    resp = input(f"¿Cambiar la nota de [{codigo}] a {nota:.2f}? (si/no) [no]: ").strip().lower()
    if resp not in ("si", "sí", "s"):
        print("No se cambió la calificación.")
        return

    try:
        # Solo el dueño, solo si sigue 'revisada' y la autoevaluación sigue abierta
        cursor.execute(
            """UPDATE asignacion_evidencia
               SET nota = %s, observacion_evaluador = %s, fecha_calificacion = NOW()
               WHERE id_asignacion = %s AND id_usuarioFK = %s AND estado = 'revisada'
                 AND id_autoevaluacionFK IN (SELECT id_autoevaluacion FROM autoevaluacion
                                             WHERE estado_autoevaluacion = 'en_curso')""",
            (nota, obs, id_asignacion, id_usuario)
        )
        if cursor.rowcount == 0:
            database.rollback()
            print("❌ No se pudo corregir: la calificación ya no está disponible "
                  "(Calidad la reabrió o la autoevaluación se cerró).")
        else:
            database.commit()
            print(f"✅ Calificación corregida: {nota:.2f} → {nivel}")
    except Exception as e:
        database.rollback()
        print("❌ Error al corregir:", e)
    ui.pausa()
