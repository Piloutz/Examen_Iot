import random
import time
from datetime import datetime
import matplotlib.pyplot as plt

# ---------- Configuración ----------
CONFIG_CULTIVOS = (
    ("vinas",  18.0, 28.0),
    ("paltos", 25.0, 38.0),
    ("tomate", 28.0, 42.0),
)

umbrales_minimos = {}
for nombre, minimo, maximo in CONFIG_CULTIVOS:
    umbrales_minimos[nombre] = minimo

umbrales_maximos = {}
for nombre, minimo, maximo in CONFIG_CULTIVOS:
    umbrales_maximos[nombre] = maximo

historial_mediciones = []
eventos_riego = []

humedades = {"vinas": 0.0, "paltos": 0.0, "tomate": 0.0}

estanque = {"vinas": 2000, "paltos": 2000, "tomate": 2000}

riego_activo = {"vinas": False, "paltos": False, "tomate": False}

CONSUMO_POR_RIEGO = 10
INCREMENTO_HUMEDAD = 5
ARCHIVO_LOG = "registro_riego.txt"

CAPACIDAD_MAX_ESTANQUE = 2000
UMBRAL_LLENADO = 0.20   # 20 %

# ---------- Lecturas ----------

def leer_agua(fruta):
    return estanque[fruta]


def leer_humedad(fruta):
    """Devuelve la humedad actual de una zona (con ruido de sensor)."""
    ruido = random.randint(-2, 2)
    return max(0.0, min(100.0, humedades[fruta] + ruido))


# ---------- Acciones ----------

def usar_agua(fruta):
    if estanque[fruta] >= CONSUMO_POR_RIEGO:
        estanque[fruta] -= CONSUMO_POR_RIEGO
        return True
    return False


def regar(fruta):
    """Riega si hay agua suficiente. Devuelve True si regó."""
    if usar_agua(fruta):
        humedades[fruta] = min(100.0, humedades[fruta] + INCREMENTO_HUMEDAD)
        return True
    return False


def entorno():
    """Evapotranspiración: la humedad baja sola con el tiempo."""
    for fruta in humedades:
        if humedades[fruta] > 4:
            humedades[fruta] -= random.randint(1, 5)
        elif humedades[fruta] > 0:
            humedades[fruta] -= 1
        if humedades[fruta] < 0:
            humedades[fruta] = 0.0


def humedad_baja(fruta, lectura):
    return lectura < umbrales_minimos[fruta]


def humedad_alta(fruta, lectura):
    return lectura > umbrales_maximos[fruta]

def llenado_automatico():
    for fruta in estanque:
        if estanque[fruta] < CAPACIDAD_MAX_ESTANQUE * UMBRAL_LLENADO:
            anterior = estanque[fruta]
            estanque[fruta] = CAPACIDAD_MAX_ESTANQUE
            escritura(f'[LLENADO AUTO] {fruta} rellenado de {anterior} L '
                      f'a {CAPACIDAD_MAX_ESTANQUE} L', ARCHIVO_LOG)
            print(f"[LLENADO] {fruta}: {anterior} L -> {CAPACIDAD_MAX_ESTANQUE} L")

# ---------- Gráficos ----------

def _dibujar_grafico(datos, titulo, nombre_pdf):
    if not datos:
        print(f"[GRÁFICO] Sin datos para '{titulo}'. Se omite.")
        return

    series = {}
    for fecha, fruta, humedad in datos:
        series.setdefault(fruta, []).append((fecha, humedad))

    fig, ax = plt.subplots(figsize=(10, 5))

    for fruta, valores in series.items():
        tiempos = [f for f, _ in valores]
        humedades_y = [v for _, v in valores]
        ax.plot(tiempos, humedades_y, marker="o", label=fruta)

    for fruta in series:
        ax.axhline(umbrales_minimos[fruta], linestyle="--", linewidth=0.8,
                   alpha=0.4, label=f"{fruta} min")
        ax.axhline(umbrales_maximos[fruta], linestyle=":", linewidth=0.8,
                   alpha=0.4, label=f"{fruta} max")

    ax.set_title(titulo)
    ax.set_xlabel("Hora de la medición")
    ax.set_ylabel("Humedad (%)")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=7, ncol=2)

    fig.autofmt_xdate()
    fig.tight_layout()

    try:
        fig.savefig(nombre_pdf, format="pdf")
        print(f"[GRÁFICO] Guardado en '{nombre_pdf}'")
    except OSError as e:
        print(f"[ERROR] No se pudo guardar '{nombre_pdf}': {e}")
    finally:
        plt.close(fig)


def generar_graficos(inicio_ultima_simulacion=0):
    if not historial_mediciones:
        print("[GRÁFICO] No hay mediciones aún. Ejecuta una simulación primero.")
        return

    _dibujar_grafico(
        historial_mediciones,
        "Evolución de la humedad - Histórico completo",
        "grafico_humedades_total.pdf"
    )
    datos_ultima = historial_mediciones[inicio_ultima_simulacion:]
    _dibujar_grafico(
        datos_ultima,
        "Evolución de la humedad - Última simulación",
        "grafico_humedades_ultima.pdf"
    )

# ---------- Persistencia ----------

def escritura(texto, nombre_archivo):
    try:
        with open(nombre_archivo, 'a', encoding='utf-8') as archivo:
            archivo.write(texto + '\n')
    except OSError as e:
        print(f'[ERROR] No se pudo escribir en {nombre_archivo}: {e}')


def registrar_evento(fruta, rego, humedad):
    hoy = datetime.now().strftime('%d/%m/%Y')
    ahora = datetime.now().strftime('%H:%M:%S')

    if rego:
        texto = (f'[{hoy} {ahora}] RIEGO OK - zona={fruta} '
                 f'humedad={humedad:.1f}% barril={estanque[fruta]} L')
        escritura(texto, ARCHIVO_LOG)
    else:
        texto = (f'[{hoy} {ahora}] RIEGO FALLIDO - zona={fruta} '
                 f'humedad={humedad:.1f}% barril={estanque[fruta]} L (sin agua)')
        escritura(texto, ARCHIVO_LOG)


# ---------- Impresión ----------

def print_humedades():
    print("\n--- Estado actual ---")
    for fruta in humedades:
        estado = "ON " if riego_activo[fruta] else "OFF"
        print(f'{fruta:>7}: humedad {humedades[fruta]:5.1f}%  |  '
              f'barril {estanque[fruta]:>4} L  |  '
              f'rango [{umbrales_minimos[fruta]}-{umbrales_maximos[fruta]}]  |  '
              f'válvula {estado}')
    print()

# ---------- Simulación ----------
def simulacion(pasos=20):
    print('Comenzando la simulación...')
    print_humedades()

    inicio = len(historial_mediciones)   # ← marca de inicio de esta simulación

    for paso in range(pasos):
        llenado_automatico()
        entorno()
        print(f"\n>>> Paso {paso + 1}")
        for fruta in humedades:
            lectura = leer_humedad(fruta)
            historial_mediciones.append((datetime.now(), fruta, lectura))

            if not riego_activo[fruta] and humedad_baja(fruta, lectura):
                riego_activo[fruta] = True
                print(f"[VÁLVULA] {fruta}: ABIERTA (lectura={lectura:.1f}% < {umbrales_minimos[fruta]})")
            elif riego_activo[fruta] and humedad_alta(fruta, lectura):
                riego_activo[fruta] = False
                print(f"[VÁLVULA] {fruta}: CERRADA (lectura={lectura:.1f}% > {umbrales_maximos[fruta]})")

            if riego_activo[fruta]:
                rego = regar(fruta)
                registrar_evento(fruta, rego, lectura)
                eventos_riego.append({
                    "fruta": fruta,
                    "rego": rego,
                    "humedad": lectura,
                    "valvula": "ON"
                })
        print_humedades()
        time.sleep(0.5)

    # Generar los dos PDFs al final
    generar_graficos(inicio)
    print("Simulación finalizada.")

# ---------- Cambiar parámetros ----------

def cambiar_parametros():
    print("Zonas disponibles:", ", ".join(humedades.keys()))
    fruta = input("Zona a modificar: ").strip().lower()
    if fruta not in humedades:
        print("Zona inválida.")
        return
    try:
        nuevo_min = float(input("Nuevo umbral mínimo (%): "))
        nuevo_max = float(input("Nuevo umbral máximo (%): "))
        if not (0 <= nuevo_min <= 100) or not (0 <= nuevo_max <= 100):
            print("Los umbrales deben estar entre 0 % y 100 %.")
            return
        if nuevo_min >= nuevo_max:
            print("El mínimo debe ser menor que el máximo.")
            return
        umbrales_minimos[fruta] = nuevo_min
        umbrales_maximos[fruta] = nuevo_max
        print(f"Umbrales de '{fruta}' actualizados: "
              f"[{nuevo_min}-{nuevo_max}]")
    except ValueError:
        print("Debe ingresar números.")


# Programa principal

def menu():
    for fruta in humedades:
        humedades[fruta] = float(random.randint(20, 50))

    while True:
        print("\n===== Servicio de monitoreo y regado =====")
        print("1. Simulación")
        print("2. Ver niveles de agua y humedad")
        print("3. Cambiar parámetros")
        print("4. Finalizar")
        try:
            eleccion = int(input("¿Qué desea hacer? "))
        except ValueError:
            print("Por favor ingrese un número válido.")
            continue

        if eleccion == 1:
            simulacion()
        elif eleccion == 2:
            print_humedades()
        elif eleccion == 3:
            cambiar_parametros()
        elif eleccion == 4:
            print("Adiós.")
            break
        else:
            print("Por favor ingrese un número válido.")


if __name__ == "__main__":
    menu()
