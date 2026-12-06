# ============================================================================
# calidad/fechas.py  ->  REGLAS Y AYUDAS DE FECHAS (no usa la base de datos)
#   - el registro calificado dura 7 años
#   - 2 autoevaluaciones, cada una de 2,5 años (30 meses): a los 30 y 60 meses
#   - la señal de renovación (367 días antes del fin) la calcula MySQL sola
# ============================================================================
import datetime
from dateutil.relativedelta import relativedelta

VIGENCIA_ANIOS = 7
MESES_POR_AUTOEVALUACION = 30
NUMEROS_AUTOEVALUACION = (1, 2)


def pedir_fecha(mensaje, obligatoria=False):
    # Pide una fecha y repite hasta que sea válida (AAAA-MM-DD).
    # Si se deja vacía: usa hoy, salvo que sea obligatoria (entonces la vuelve a pedir).
    while True:
        texto = input(mensaje + ": ").strip()
        if not texto and not obligatoria:
            return datetime.date.today()
        try:
            return datetime.datetime.strptime(texto, "%Y-%m-%d").date()
        except ValueError:
            print("Fecha no válida. Usa el formato AAAA-MM-DD (ej: 2026-01-15).")


def a_fecha(valor):
    # La base devuelve DATETIME (fecha + hora); aquí se deja solo la fecha.
    return valor.date() if isinstance(valor, datetime.datetime) else valor


def fecha_de_autoevaluacion(inicio, numero):
    # Autoevaluación 1 -> inicio + 30 meses; autoevaluación 2 -> inicio + 60 meses
    return inicio + relativedelta(months=MESES_POR_AUTOEVALUACION * numero)


def texto_plazo(fecha, hoy=None):
    # Cuánto falta (o cuánto pasó) hasta una fecha, en texto:
    #   "faltan 911 días, ≈ 2 años y 6 meses"   /   "pasaron 40 días, ≈ 1 mes"   /   "es hoy"
    # Sirve para que la persona vea de un vistazo cuánto tiempo tiene y no se confíe.
    hoy = hoy or datetime.date.today()
    fecha = a_fecha(fecha)
    dias = (fecha - hoy).days
    if dias == 0:
        return "es hoy"
    # relativedelta calcula años/meses/días entre dos fechas (siempre de la menor a la mayor)
    menor, mayor = (hoy, fecha) if dias > 0 else (fecha, hoy)
    d = relativedelta(mayor, menor)
    partes = []
    if d.years:
        partes.append(f"{d.years} año" + ("s" if d.years != 1 else ""))
    if d.months:
        partes.append(f"{d.months} mes" + ("es" if d.months != 1 else ""))
    # Si falta menos de un mes, la aproximación se da en días
    aprox = " y ".join(partes) if partes else f"{abs(dias)} día" + ("s" if abs(dias) != 1 else "")
    if dias > 0:
        return f"faltan {dias} días, ≈ {aprox}"
    return f"pasaron {abs(dias)} días, ≈ {aprox}"