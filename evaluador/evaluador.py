# ============================================================================
# evaluador/evaluador.py  ->  PANEL DEL EVALUADOR
# Es el menú que ven todos los usuarios que NO son de Calidad (instructores,
# aprendices, subdirectores, etc.). Desde aquí:
#   1) ven las evidencias que Calidad les asignó
#   2) califican cada evidencia con la escala de valoración
# ============================================================================
import config.conexion as conexion
from utils import ui

# Conexión propia de este archivo
connect = conexion.conectar()
database = connect[0]
cursor = connect[1]

def menu(usuario):
    # "usuario" es el diccionario que devolvió identificar() en el login
    id_usuario = usuario["id"]
    nombre = usuario["nombres"] 
    
    # El menú se repite hasta que elija la opción 3 (Salir)
    while True:
        print(f"\n===== PANEL EVALUADOR: {nombre} =====")
        print("1 - Ver mis evidencias asignadas")
        print("2 - Calificar una evidencia")
        print("3 - Salir")
        
        opcion = input("Elige una opción: ").strip()
        
        if opcion == "1":
            ver_mis_evidencias(id_usuario)
        elif opcion == "2":
            calificar_evidencia(id_usuario)
        elif opcion == "3":
            # break sale del while y se vuelve al menú anterior
            break
        else:
            print("Opción no válida")

def ver_mis_evidencias(id_usuario):
    # Lista las evidencias asignadas A ESTE usuario (WHERE a.id_usuarioFK = %s).
    # Une 3 tablas:
    #   asignacion_evidencia (a) -> la asignación y su estado
    #   evidencia (e)            -> código y nombre de la evidencia
    #   condicion (c)            -> a qué condición pertenece
    # ORDER BY estado DESC: ordena por estado de mayor a menor (el orden exacto
    # depende de cómo esté definida la columna en la BD) y luego por número de condición.
    cursor.execute("""
        SELECT a.id_asignacion, e.codigo_evidencia, e.nombre_evidencia, a.estado,
               c.nombre_condicion, a.observaciones
        FROM asignacion_evidencia a
        INNER JOIN evidencia e ON a.id_evidenciaFK = e.id_evidencia
        INNER JOIN condicion c ON e.id_condicionFK = c.id_condicion
        WHERE a.id_usuarioFK = %s
        ORDER BY a.estado DESC, c.numero_condicion
    """, (id_usuario,))
    
    asignaciones = cursor.fetchall()
    
    # Si la lista viene vacía, se avisa y se vuelve al menú
    if not asignaciones:
        print("\n❌ No tienes evidencias asignadas pendientes por revisar.")
        ui.pausa()
        return
        
    print("\n--- MIS EVIDENCIAS ASIGNADAS ---")
    for a in asignaciones:
        # Cada fila "a" es una tupla; los números son la posición de la columna en el SELECT:
        #   a[0]=id_asignacion  a[1]=código  a[2]=nombre evidencia
        #   a[3]=estado  a[4]=condición  a[5]=observaciones
        # Ícono según el estado: 🟢 cargada (ya hay archivo), 🔴 pendiente, ✅ revisada
        estado_icono = "🟢" if a[3] == "cargada" else "🔴" if a[3] == "pendiente" else "✅"
        print(f"  {estado_icono} [{a[1]}] {a[2]}")
        print(f"     Condición: {a[4]} | Estado: {a[3].upper()}")
        # Solo se muestra la observación si tiene algo escrito
        if a[5]:
            print(f"     Observación: {a[5]}")
    ui.pausa()

def calificar_evidencia(id_usuario):
    # --- Paso 1: traer las evidencias de este usuario que aún NO están revisadas ---
    cursor.execute("""
        SELECT a.id_asignacion, e.codigo_evidencia, e.nombre_evidencia, a.id_evidenciaFK
        FROM asignacion_evidencia a
        INNER JOIN evidencia e ON a.id_evidenciaFK = e.id_evidencia
        WHERE a.id_usuarioFK = %s AND a.estado != 'revisada'
    """, (id_usuario,))
    
    pendientes = cursor.fetchall()
    if not pendientes:
        print("\nNo tienes evidencias pendientes por calificar.")
        return
        
    # --- Paso 2: el usuario elige cuál calificar ---
    # Se arma la lista (id_asignacion, texto) que necesita elegir_opcion
    opciones = [(p[0], f"[{p[1]}] {p[2]}") for p in pendientes]
    id_asignacion = ui.elegir_opcion("¿Qué evidencia vas a calificar?", opciones)
    if id_asignacion is None:
        return
        
    # Se busca en "pendientes" el id de la EVIDENCIA que corresponde a la
    # asignación elegida (p[3]); se necesita para encontrar su condición.
    id_evidencia = None
    for p in pendientes:
        if p[0] == id_asignacion:
            id_evidencia = p[3]
            break
            
    # --- Paso 3: saber de qué condición es esa evidencia ---
    cursor.execute("SELECT id_condicionFK FROM evidencia WHERE id_evidencia = %s", (id_evidencia,))
    res = cursor.fetchone()
    if not res:
        print("Error: No se encontró la condición de esta evidencia.")
        return
    id_condicion = res[0]

    # --- Paso 4: traer las opciones de la escala de valoración ---
    # NOTA: este código supone que escala_valoracion tiene una columna
    # id_condicionFK (una escala distinta por condición). Si la tabla de escala
    # es la nueva (5 grados únicos, sin id_condicionFK), esta consulta daría error.
    cursor.execute("""
        SELECT id_escala_valoracion, grado_cumplimiento, porcentaje 
        FROM escala_valoracion WHERE id_condicionFK = %s
    """, (id_condicion,))
    
    escalas = cursor.fetchall()
    if not escalas:
        print("Error: No hay escala de valoración configurada para esta condición.")
        return
        
    # Texto de cada opción, ejemplo: "Plenamente (100%)"
    opciones_escala = [(e[0], f"{e[1]} ({e[2]}%)") for e in escalas]
    id_escala = ui.elegir_opcion("Califique esta evidencia", opciones_escala)
    if id_escala is None:
        return
        
    # La observación es opcional: si solo presiona Enter queda como texto vacío
    obs = input("Observación del evaluador (opcional): ").strip()
    
    # --- Paso 5: guardar la calificación ---
    # No se crea una fila nueva: se ACTUALIZA la asignación existente para
    # marcarla como 'revisada' y guardar la escala, la observación y la fecha.
    # NOW() = fecha y hora actual de MySQL.
    sql = """
        UPDATE asignacion_evidencia 
        SET estado = 'revisada', 
            id_escala_valoracionFK = %s, 
            observacion_evaluador = %s,
            fecha_calificacion = NOW()
        WHERE id_asignacion = %s
    """
    try:
        ui.barra_carga("Calificando")
        cursor.execute(sql, (id_escala, obs, id_asignacion))
        # commit() guarda de verdad el cambio en la base de datos
        database.commit()
        print("✅ Evidencia calificada y guardada.")
    except Exception as e:
        print("❌ Error al calificar:", e)
