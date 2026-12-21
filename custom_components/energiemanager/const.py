"""Konstanten für den Energiemanager."""
from __future__ import annotations

DOMAIN = "energiemanager"
PLATFORMS = ["sensor", "switch", "number", "select", "time"]

# --- Grundkonfiguration ---
CONF_E3DC_DEVICE = "e3dc_device"
CONF_SOC_SENSOR = "soc_sensor"
CONF_HOUSE_POWER_SENSOR = "house_power_sensor"
CONF_PV_POWER_SENSOR = "pv_power_sensor"
CONF_CAPACITY = "battery_capacity_kwh"
CONF_MAX_CHARGE_W = "battery_max_charge_w"
CONF_MAX_DISCHARGE_W = "battery_max_discharge_w"
CONF_SOLCAST_TODAY = "solcast_today"
CONF_SOLCAST_TOMORROW = "solcast_tomorrow"
CONF_WEATHER = "weather_entity"
CONF_OUTDOOR_TEMP = "outdoor_temp_sensor"

# --- Tarif ---
CONF_TARIFF_WINDOWS = "tariff_windows"
CONF_PRICE_NORMAL = "price_normal"
CONF_BASE_FEE = "base_fee"
CONF_TARIFF_START = "tariff_start"
CONF_GRID_IMPORT_SENSOR = "grid_import_sensor"
CONF_BATTERY_CHARGE_ENERGY_SENSOR = "battery_charge_energy_sensor"
CONF_BATTERY_DISCHARGE_SENSOR = "battery_discharge_sensor"
CONF_PV_ENERGY_SENSOR = "pv_energy_sensor"
CONF_HOUSE_ENERGY_SENSOR = "house_energy_sensor"

# --- Wallboxen ---
CONF_WALLBOXES = "wallboxes"
CONF_EV_SOC_SENSOR = "ev_soc_sensor"
CONF_EV_MAX_SOC_SENSOR = "ev_max_soc_sensor"
CONF_EV_NAME = "ev_name"
CONF_EV2_NAME = "ev2_name"
CONF_EV2_SOC_SENSOR = "ev2_soc_sensor"
CONF_EV2_MAX_SOC_SENSOR = "ev2_max_soc_sensor"
CONF_EV2_PLUG_SENSOR = "ev2_plug_sensor"

# --- Wärmepumpe ---
CONF_SG1 = "sg_ready_1_switch"
CONF_SG2 = "sg_ready_2_switch"
CONF_SG_SURPLUS_SENSOR = "sg_surplus_sensor"
CONF_HP_OFFSET = "hp_offset_number"
CONF_HP_MODEL = "hp_consumption_model"

# --- Defaults (aus Thomas' Setup) ---
DEFAULT_TARIFF = "02:00-06:00=low@0.1825; 12:00-16:00=low@0.1825; 18:00-21:00=high@0.3026"
DEFAULT_PRICE_NORMAL = 0.2525
DEFAULT_BASE_FEE = 21.04  # €/Monat
DEFAULT_TARIFF_START = "2026-09-01"
DEFAULT_GRID_IMPORT_SENSOR = "sensor.s10e_pro_consumption_from_grid_today"
DEFAULT_BATTERY_CHARGE_ENERGY_SENSOR = "sensor.s10e_pro_battery_charge_today"
DEFAULT_BATTERY_DISCHARGE_SENSOR = "sensor.s10e_pro_battery_discharge"
DEFAULT_PV_ENERGY_SENSOR = "sensor.s10e_pro_solar_production_today"
DEFAULT_HOUSE_ENERGY_SENSOR = "sensor.s10e_pro_house_consumption_today"
DEFAULT_CAPACITY = 32.6
DEFAULT_MAX_CHARGE_W = 12000
DEFAULT_MAX_DISCHARGE_W = 12000
DEFAULT_WALLBOXES = "garage, carport"
DEFAULT_EV_SOC_SENSOR = "sensor.el6_battery_state_of_charge"
DEFAULT_EV_MAX_SOC_SENSOR = "sensor.el6_maximum_state_of_charge"
DEFAULT_EV_NAME = "EL6"
DEFAULT_EV2_NAME = "Ioniq 6"
DEFAULT_EV2_SOC_SENSOR = "sensor.ioniq_6_23_ladestand_ev_batterie"
DEFAULT_EV2_MAX_SOC_SENSOR = "number.ioniq_6_23_ac_ladelimit"
DEFAULT_EV2_PLUG_SENSOR = "binary_sensor.ioniq_6_23_ev_ladekabel"
# Tagesverbrauch ≈ base + max(min_hp, a − b·T)
DEFAULT_HP_MODEL = "35, 70, 5.5, 6"

LEVEL_LOW = "low"
LEVEL_NORMAL = "normal"
LEVEL_HIGH = "high"

WALLBOX_MODES = ["aus", "netzladen", "niedrigtarif", "nur_pv", "ueberschuss_niedrigtarif"]
# In diesen Modi lädt die Wallbox mit PV-Überschuss (E3DC-Sonnenmodus)
WALLBOX_SURPLUS_MODES = ("nur_pv", "ueberschuss_niedrigtarif")
WALLBOX_STATES = ["ausgesteckt", "angeschlossen", "laedt"]
EV_TARGET_TYPES = ["ladestand", "energie"]
# Zielladung je Wallbox: key -> (min, max, step, unit)
EV_NUMBERS: dict[str, tuple[float, float, float, str]] = {
    "ev_soc": (10, 100, 5, "%"),
    "ev_kwh": (1, 150, 1, "kWh"),
}

# Einstellbare Werte (Number-Entitäten): key -> (default, min, max, step, unit)
SETTINGS_NUMBERS: dict[str, tuple[float, float, float, float, str | None]] = {
    "safety_factor": (1.5, 1.0, 3.0, 0.05, None),
    "buffer_pct": (10, 0, 50, 1, "%"),
    "min_target_soc": (25, 0, 100, 5, "%"),
    "max_target_soc": (95, 10, 100, 5, "%"),
    "grid_charge_max_w": (8500, 1000, 12000, 100, "W"),
    "grid_charge_min_w": (1500, 500, 6000, 100, "W"),
    "summer_ac_limit_w": (12000, 1000, 30000, 100, "W"),
    "summer_reserve_pct": (5, 0, 30, 1, "%"),
    "low_reserve_pct": (20, 0, 50, 5, "%"),
    "low_reserve_hours": (2, 0.5, 6, 0.5, "h"),
    "high_reserve_floor_pct": (5, 0, 30, 1, "%"),
    "summer_morning_start_h": (5, 0, 12, 1, "h"),
    "summer_morning_target_soc": (30, 0, 100, 5, "%"),
    "summer_discharge_w": (3000, 500, 12000, 100, "W"),
    "hp_boost_k": (2, 0, 5, 0.5, "K"),
    "hp_threshold_c": (5, -20, 20, 0.5, "°C"),
    "hp_threshold_k": (1, 0, 5, 0.5, "K"),
    "hp_trend_cold_c": (5, 1, 20, 0.5, "°C"),
    "hp_trend_cold_k": (1, 0, 5, 0.5, "K"),
    "hp_trend_warm_c": (5, 1, 20, 0.5, "°C"),
    "hp_trend_warm_k": (1, 0, 5, 0.5, "K"),
    "hp_manual_k": (0, -5, 5, 0.5, "K"),
    "ev_capacity_kwh": (90, 10, 200, 1, "kWh"),
    "ev2_capacity_kwh": (53, 10, 200, 1, "kWh"),
    "battery_loss_pct": (10, 0, 30, 1, "%"),
    "history_days": (14, 3, 60, 1, "d"),
}

# Schalter: key -> default
SETTINGS_SWITCHES: dict[str, bool] = {
    "control_active": True,
    "simulation": True,          # Erst nur rechnen und anzeigen, nichts schalten
    "grid_charging": True,
    "hold_in_low": True,         # Akku im Niedrigtarif nicht entladen
    "pv_p10": True,              # pessimistische Solcast-Prognose verwenden
    "summer_mode": False,        # Morgens Ladesperre, wenn mittags PV über der AC-Grenze erwartet wird
    "summer_active_discharge": False,
    "hp_control": True,          # Wärmepumpe insgesamt: SG-Ready und Temperaturanhebung
    "hp_sg_control": True,       # SG-Ready-Kontakte schalten; aus: nur noch die Temperaturanhebung
    "hp_sg_on_surplus": True,
    "hp_block_in_high": False,
}

UPDATE_INTERVAL_S = 30
# Wärmepumpe: Schwelle erst so weit darüber wieder verlassen, damit die Anhebung nicht pendelt
HP_THRESHOLD_HYSTERESIS_K = 0.5
# Vorhersagewert für den Trend: höchstens so weit neben „jetzt + 24 h“
HP_TREND_MAX_GAP_MIN = 90
# Durchschnittspreise aus der Recorder-Statistik so oft neu rechnen
PRICE_STATS_INTERVAL_MIN = 15
# Verlauf der Durchschnittspreise: so viele Tage, und Monate/Jahre ab diesem Jahresabstand
PRICE_HISTORY_DAYS = 31
PRICE_HISTORY_YEARS = 2
POWER_MODE_REFRESH_S = 20
WALLBOX_TOGGLE_COOLDOWN_S = 180
# Erst ab dieser erwarteten Abregelungsenergie greift der Sommer-Modus
SUMMER_MIN_CLIP_KWH = 0.5
# Ladegrenze in der Spitze: PV − AC-Grenze + Aufschlag, in Stufen gerundet
SUMMER_CHARGE_MARGIN_W = 500
SUMMER_CHARGE_STEP_W = 500
# In der Spitze frei laden, wenn der SoC so weit unter der Ladegrenze liegt
SUMMER_HYST_PCT = 3
# Reserve bis Niedrigtarif: eine laufende Pause endet erst so weit über der Reserve,
# damit PV-Schwankungen die dauerhaften Leistungsgrenzen nicht ständig umschalten
RESERVE_HYST_PCT = 3
# Verbrauch der letzten Stunden (5-Minuten-Statistik) so oft neu laden
RECENT_LOAD_INTERVAL_MIN = 5
# Zielladung: bis hierhin in den günstigen Zeiten, der Rest kurz vor der Zielzeit
EV_TOPUP_FROM_PCT = 90
# Wallbox-Energie → Fahrzeugakku
EV_EFFICIENCY = 0.9
# Oberhalb EV_TOPUP_FROM_PCT lädt das Auto langsamer
EV_TOPUP_POWER_FACTOR = 0.7
# So viel früher als die Zielzeit soll das Ziel rechnerisch erreicht sein
EV_FINISH_BUFFER_MIN = 15
# Wallboxen und Wärmepumpe brauchen eine Weile zum Herunterfahren; für sie endet
# der Niedrigtarif so viele Minuten früher, damit sie nicht in den Normaltarif laufen
LOW_END_LEAD_MIN = 3
# Falls Ladestrom oder Phasen der Wallbox nicht lesbar sind
EV_DEFAULT_POWER_KW = 11.0
