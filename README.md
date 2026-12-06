# proyecto_arc
Autoevaluación de Registro Calificado - SENA

Consola Python + MySQL (base `proyecto_arc`).


## Funciones
- Registro con tipo de documento, filtro Regional → Centro, rol
- Login con barra de carga y 3 intentos
- Menú Calidad (registro calificado, autoevaluación, evidencias)
- Menú Evaluador / revisión


para que pueda colocar la nota 
def menu(usuario):
    id_usuario = usuario["id"]
    nombre = usuario["nombres"] 
    
    while True:
        print(f"\n===== PANEL EVALUADOR: {nombre} =====")
        print("1 - Ver mis evidencias asignadas")
        print("2 - Calificar una evidencia (con escala)")
        print("3 - Calificar con nota manual (MODO PRUEBA)") # <-- NUEVA
        print("4 - Salir") # <-- Cambia el 3 por el 4
        # ... (el resto del menú igual)
        
        opcion = input("Elige una opción: ").strip()
        
        if opcion == "1":
            ver_mis_evidencias(id_usuario)
        elif opcion == "2":
            calificar_evidencia(id_usuario)
        elif opcion == "3": # <-- NUEVA
            calificar_manual(id_usuario)
        elif opcion == "4":
            break
        else:
            print("Opción no válida")
             -menu(usuario) en evaluador.py se agrega .,


#getpass.getpass    para ocultar la clave while is 
## esta documentado el codigo  


## queda pendiente lo de paln de mejoramiento , solucionarlo el jueves

## queda pendiente configurar todos los apartados de aseguramiento general ., 
calidad general va poder ver todos los registros calificados , de las regionales...

Aseguramiento de la Calidad (por centro): crea y consulta registros calificados, sube evidencias, las asigna a evaluadores, gestiona las asignaciones y recibe alertas de renovación.
Aseguramiento de la Calidad – Dirección General: menú nacional aparte (en construcción, ver Próximos pasos).
Evaluador: ve las evidencias que le asignaron y las califica con la escala de valoración.

sql actualizado, haz un commit aparte para cada uno, así el historial queda claro


## 🏢 Módulo de Aseguramiento - Dirección General (Nacional)

El rol de Dirección General tiene una visión global del país y es el encargado de administrar el catálogo nacional de programas de formación. A diferencia del Aseguramiento de Centro, este rol **no crea registros calificados ni autoevaluaciones**, sino que se enfoca en la gestión macro.

### 1. Listado Nacional de Programas
- Permite visualizar todos los programas de formación ofertados en el país.
- Incluye **buscador** por nombre o código de programa.
- Incluye **filtros** para seleccionar por Regional y por Centro de Formación.
- **Paginación:** La lista se divide en páginas para no saturar la consola.
- Muestra el estado del registro calificado de cada programa (vigente, por renovar, vencido o sin registro).

### 2. Alertas Nacionales de Renovación
- Muestra un consolidado agrupado por Regional de todos los registros calificados que están próximos a vencer (faltando 367 días o menos) o que ya están vencidos.
- Sirve como un panel de control para saber qué centros necesitan priorizar sus procesos de renovación.

### 3. Carga Masiva de Programas desde Excel (Upsert)
La Dirección General puede actualizar el catálogo nacional subiendo un archivo `.xlsx`.
- **Generación de Plantilla:** El sistema genera un formato Excel con listas desplegables (Centros, Áreas, Niveles de formación) para evitar errores de digitación.
- **Validación previa:** Antes de guardar, el sistema lee el archivo y muestra un informe: cuántos programas son nuevos, cuántos se van a actualizar y si hay filas con errores (por ejemplo, un centro que no existe).
- **Lógica Upsert:** 
  - Si el código del programa y el centro **no existen**, se **INSERTA** (nuevo).
  - Si ya existen, se **ACTUALIZA** el nombre o el área (no se duplica).
- **Historial de Cargas:** Cada vez que se sube un Excel, se guarda un registro en la tabla `carga_programa` indicando quién lo subió, el nombre del archivo, la fecha y cuántos programas se insertaron o actualizaron.


mirar la base de datos con relacion muchos a muchos , con las tablas de conducion , evidencias, y si es posible una tabla de mas que mire el evaluador por rol.,
ademas se pienza automatizar el proeso , se eligen los roles en las evidencias , y cuando se registra el usuario con su rol , se coloca autamticamente el usuario al rol , por ende revisar bd 

estos roles pueden estar en varios registros 
intructores 
egrasados 
aprendices 

cordinar califica su propio registro , depende veces (roles)

los demas roles son para uno


tener la escala de valoracion mela


falta lo de autoevaluacion , crearla ., 


plan de mejoramiento si la nota esta por debajo de 4 , en evidencia , o condicion , 

revisar si se aumentan los 2 roles que aparcen en el exel nuevos 