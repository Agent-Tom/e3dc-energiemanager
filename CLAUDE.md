# CLAUDE.md – Energiemanager (E3DC)

Eigene Home-Assistant-Integration (`custom_components/energiemanager`), die die Integration **E3DC Maestro** ablösen soll. Besitzer: Thomas. Kommunikation auf **Deutsch**.

## Ziel

Steuerung von Hausakku, Wallboxen und Wärmepumpe nach Stromtarif, Wetter- und PV-Prognose:

1. Stromtarif mit mehreren Zeitfenstern (low / normal / high, je mit Preis)
2. Netzladung im Niedrigtarif auf Basis von Verbrauchshistorie, Temperaturprognose und PV-Prognose
3. Sommer: morgens Platz im Akku schaffen für die Mittags-PV
4. Wallboxsteuerung mit Modi: Aus, Sofort laden (Netz), Nur Niedrigtarif, Nur PV-Überschuss, PV-Überschuss + Niedrigtarif; dazu Zielladung (Ladestand oder kWh bis Uhrzeit)
5. Wärmepumpe im Niedrigtarif: SG-Ready „Einschaltempfehlung“ + Temperaturanhebung
6. Temperaturanhebung der Wärmepumpe: unter einer einstellbaren Außentemperatur, dazu Korrektur bei starker Änderung in den nächsten 24 h

## Stand

- **v0.1.0**, Code komplett, aber **noch nie in einer echten HA-Instanz gelaufen**.
- Geprüft: `planner.py` mit Unit-Tests (`tests/test_planner.py`), `py_compile` und `pyflakes` sauber.
- Startet standardmäßig im **Simulationsmodus** (rechnet und zeigt an, schaltet nichts).

## Architektur

| Datei | Inhalt |
|---|---|
| `planner.py` | Reine Rechenlogik ohne HA-Importe: Tarif-Parser, Fensterberechnung, Verbrauchs-/PV-Bilanz, Ladeziel, Ladeleistung, WP-Offset. Gut unit-testbar. |
| `coordinator.py` | `DataUpdateCoordinator` (30 s): lädt Recorder-Statistik (alle 6 h), Wettervorhersage (alle 30 min), plant und steuert Akku, Wallboxen, Wärmepumpe |
| `config_flow.py` | Einrichtung in 3 Schritten (Akku/Prognosen, Tarif, Wallboxen/WP) und Options-Menü |
| `sensor.py`, `switch.py`, `number.py`, `select.py` | Entitäten. Switch/Number/Select speichern Einstellungen per Restore im `coordinator.settings` |
| `const.py` | Konfigurationsschlüssel, Defaults, Einstellungs-Entitäten |

## Thomas' Installation (HA-Prod)

**Akku / PV (E3DC S10E Pro, über Integration `e3dc_rscp`)**
- SoC: `sensor.s10e_pro_state_of_charge`
- Hausverbrauch: `sensor.s10e_pro_house_consumption` (Einheit **kW**, **ohne** Wallboxen; der Tageszähler `sensor.s10e_pro_house_consumption_today` enthält sie)
- Kapazität laut Typ 32,6 kWh, nutzbar zwischen 0 und 100 % SoC aber nur etwa 25 kWh (gemessen am 12./13.11.2026: 99 → 0 % = 24,3 kWh Entladung, 0 → 80 % = 20,1 kWh Ladung). In den Optionen steht deshalb 25 kWh; mit dem Typwert lud der Akku zu schnell und das Ladeziel fiel zu niedrig aus. 12 kW AC, die Akkus können zusätzlich 12 kW DC aufnehmen.
- Dienste: `e3dc_rscp.set_power_mode` (power_mode "0"–"4", power_value W), `set_power_limits` (max_charge/max_discharge W), `clear_power_limits`, `manual_charge`, `set_wallbox_max_charge_current` – alle mit `device_id`
- PV: Hauptdach 28 Module NO (67°) + 38 Module SW (247°), je 375 W, 30° Neigung. Garagen-PV ca. 1,5 kWp, 20° Neigung. Verschattung nur im Winter.
- PV-Prognose: Solcast, `sensor.solcast_pv_forecast_prognose_heute` / `_morgen`, Attribut `detailedHourly` mit `period_start`, `pv_estimate`, `pv_estimate10`, `pv_estimate90` (stündlicher Mittelwert in kW)

**Tarif: Octopus Heat**
- low 02–06 und 12–16 Uhr (18,25 ct), high 18–21 Uhr (30,26 ct), sonst normal (25,25 ct); Grundpreis 21,04 €/Monat; seit 01.09.2026, Vertrag bis 14.02.2028
- Netzbezug-Zähler: `sensor.s10e_pro_consumption_from_grid_today` (kWh, total_increasing, täglicher Reset) – Grundlage der Ø-Strompreis-Sensoren

**Wallboxen (E3DC, über `e3dc_rscp`)** – Präfixe `garage` und `carport`
- `switch.<wb>_sun_mode`, `button.<wb>_toggle_charging`, `binary_sensor.<wb>_charging`, `binary_sensor.<wb>_plug`, `number.<wb>_max_charge_current`, `sensor.<wb>_phases`
- `sensor.<wb>_energy_all` (kWh) zählt die Energie seit dem Anstecken (steht vor dem Anstecken auf 0)
- Auto 1: NIO EL6, 100-kWh-Akku (etwa 90 kWh nutzbar); `sensor.el6_battery_state_of_charge`, Ladelimit im Auto `sensor.el6_maximum_state_of_charge`, kein Ladekabel-Sensor. Lädt an beiden Wallboxen.
- Auto 2: Hyundai Ioniq 6 (2023, 53 kWh) über HACS-Integration `kia_uvo` (Hyundai Bluelink EU, Anmeldung mit E-Mail/Passwort); `sensor.ioniq_6_23_ladestand_ev_batterie`, AC-Ladelimit `number.ioniq_6_23_ac_ladelimit`, Ladekabel `binary_sensor.ioniq_6_23_ev_ladekabel`. Die Bluelink-Daten kommen verzögert (Abfrageintervall); direkt nach dem Anstecken kann der Kabel-Sensor noch „aus“ melden.
- Fahrzeugerkennung je Wallbox: eine Wallbox belegt → Auto mit gestecktem Kabel, sonst das einzige mögliche; beide belegt → Vorgabe-Fahrzeug je Wallbox (Garage = EL6, Carport = Ioniq 6).

**Wärmepumpe Remko (über MQTT)**
- Kälter/Wärmer-Offset: `number.remko_mqtt_kalter_warmer`
- SG-Ready über zwei Shelly-Relais: `switch.sg_ready1` (Kontakt 1), `switch.sg_ready2` (Kontakt 2)
  - Status 0 normal = aus/aus, Status 1 Sperre = an/aus, Status 3 Empfehlung = aus/an
- E3DC meldet PV-Überschuss: `sensor.s10e_pro_sg_ready` = `released`
- Leistungsmesser an der WP vorhanden

**Sonstiges**
- Wetter: `weather.forecast_home` (met.no, stündlich ca. 48 h)
- Außentemperatur: `sensor.ws2900_v2_02_03_outdoor_temperature_2`

## Designentscheidungen (mit Thomas abgestimmt)

- **Ladeziel je Niedrigtarif-Fenster** = Bedarf bis zum Beginn des nächsten Niedrigtarif-Fensters. Nachtfenster deckt 06–12 Uhr, Mittagsfenster deckt 16–02 Uhr.
- **Bedarf** = stündliches Verbrauchsprofil (Mittel der letzten 14 Tage aus der Recorder-Statistik) × Temperaturfaktor × **Sicherheitsfaktor 1,5** − PV (**Solcast P10**, pessimistisch), dann + **10 % Puffer**, begrenzt auf **25–95 %**, auf 5 % gerundet.
- **Temperaturfaktor** = Modell(T-Prognose im Deckungszeitraum) / Modell(T-Mittel Historie), begrenzt 0,5–2,0. Modell: Tagesverbrauch ≈ `35 + max(6; 70 − 5,5·T)` kWh, angepasst an Thomas' Stundenwerte beider Heizperioden (10/2025–12/2026): je Deckungszeitraum die Hochrechnung gegen den gemessenen Verbrauch, rund 7 % Mehrverbrauch je Grad kälter. Für die Hochrechnung zählt nur das Verhältnis. Die Vortagstemperatur als Trägheitsglied und andere Historienlängen als 14 Tage brachten im Rücktest keinen Gewinn.
- **Kein Just-in-Time.** Laden beginnt ab Fensterstart, aber mit **begrenzter Leistung**, sodass das Ziel ca. 15 min vor Fensterende erreicht wird. Das schont den Akku (steht nicht lange voll) und verhindert, dass er sich im günstigen Fenster erst leer fährt. Leistung 1500–8500 W, mittags nie unter dem aktuellen PV-Überschuss.
- **PV im Fenster** wird nicht aus dem Netz geladen: Netzladung nur bis Ziel − PV-Überschuss (PV-Prognose minus Verbrauchsprofil) von jetzt bis Fensterende, laufend neu gerechnet. Deckt die PV das Ziel, lädt der Akku im Fenster nur aus PV (an sonnigen Tagen im Mittagsfenster der Normalfall).
- Nach Erreichen des Ziels im Niedrigtarif: **Entladung gesperrt** bis Fensterende.
- **Reserve bis Niedrigtarif** (`low_reserve_pct`, Standard 20 %, 0 = aus): Unter der Reserve pausiert die Entladung (`max_discharge` 0), bis der Rest rechnerisch genau bis zum Beginn des nächsten Niedrigtarif-Fensters reicht; dann wird durchentladen (Wunsch von Thomas: Akku soll nicht stundenlang leer stehen). Hochgerechnet wird mit der mittleren Entladeleistung des Akkus der letzten Stunden (`sensor.s10e_pro_battery_discharge`, `low_reserve_hours`, Standard 2 h, 5-Minuten-Statistik, alle 5 min neu), ausdrücklich nicht mit dem 14-Tage-Profil (Wunsch von Thomas). Abschnitte, in denen der Akku gesperrt oder leer war, zählen mit Haus minus PV; je Abschnitt gilt der größere Wert. Die Wallboxen stecken im Hausverbrauch (kW-Sensor) nicht drin und werden deshalb nicht abgezogen; speist der Akku eine Wallbox mit, zählt seine Entladeleistung. So läuft die Rechnung auch während der Pause weiter. Im Hochtarif wird nicht pausiert, solange der Akku bei derselben Entladeleistung zum Ende des Hochtarifs (angrenzende Hochtarif-Fenster zusammen) noch mindestens `high_reserve_floor_pct` (Standard 5 %) hätte; die Pause beginnt dann erst danach (Wunsch von Thomas). Reicht es nicht, pausiert er sofort. Hysterese 3 % auf beide Schwellen, nach der Freigabe kein zweites Pausieren vor demselben Fenster.
- **Vorlauf am Fensterende** (`LOW_END_LEAD_MIN` = 3): Für Wallboxen (Modi, Zielladung) und Wärmepumpe (SG-Ready, Boost) endet der Niedrigtarif 3 Minuten früher, weil sie zum Herunterfahren Zeit brauchen (Wunsch von Thomas). Geht das Fenster nahtlos in ein weiteres Niedrigtarif-Fenster über, gilt kein Vorlauf; die Zielladung lädt durch, wenn auch der Block nach dem Fenster geplant ist. Akku, Preis und Tarifstufen-Sensor nutzen die echte Fenstergrenze.
- Der Plan wird beim Eintritt ins Fenster **eingefroren**, außerhalb wird er als Vorschau laufend neu berechnet.
- WP-Grundoffset aus der Prognose für 07:00 am Folgetag: unter 0 °C +2 K, unter 5 °C +1 K, sonst 0. Im Niedrigtarif zusätzlich +2 K.
- **Wärmepumpen-Anhebung** (`number.remko_mqtt_kalter_warmer`): Summe aus vier Teilen, alle als Number-Entitäten einstellbar. (1) Schwelle: gemessene Außentemperatur unter X °C → +Y K, verlassen erst bei X + 0,5 °C. (2) Trend: Vorhersage in 24 h gegen jetzt gemessen; um A °C kälter → +B K, um C °C wärmer → −D K (Wunsch von Thomas: vorausschauend, weil das Haus träge ist). (3) Im Niedrigtarif + Boost. (4) Pauschale Anpassung in 0,5-K-Schritten (−5…+5), gilt immer. Ergebnis auf Raster und Bereich der WP gebracht (0,5 K, −10…+10). Fehlt der Messwert, gilt der Vorhersagewert für jetzt.
- **Schalter der Wärmepumpe**: „Wärmepumpen-Steuerung“ (`hp_control`) gilt für SG-Ready und Temperaturanhebung zusammen, „SG-Ready-Steuerung“ (`hp_sg_control`) nur für die beiden Kontakte (Wunsch von Thomas: SG-Ready getrennt abschaltbar). Ist sie aus, läuft die Anhebung weiter und die Kontakte bleiben unberührt; beim Abschalten werden sie einmal auf Normalbetrieb gestellt, damit keine Empfehlung oder Sperre stehen bleibt. Das Attribut `sg_ready_status` ist dann leer.
- **Zielladung** (Wallbox): gilt täglich, solange der Schalter an ist. Hauptmenge in den günstigsten 15-Minuten-Blöcken vor der Zielzeit, bei gleichem Preis in den spätesten, in jedem Zyklus neu gerechnet. Bei Zielen über 90 % in den günstigen Zeiten nur bis 90 %, der Rest direkt vor der Zielzeit (Wunsch von Thomas: Auto steht nicht lange auf 100 %). Rechnung mit Ladestrom × Phasen × 230 V, 90 % Wirkungsgrad, oberhalb 90 % 70 % der Leistung, 15 min Puffer. Das Ziel wird auf das Ladelimit im Auto begrenzt, sonst würde der Taster endlos umschalten. Der Ladestand aus der NIO-API kommt nur gelegentlich; dazwischen wird er mit `energy_all` fortgeschrieben. **Ohne Zielzeit** (Schalter „Zielladung mit Uhrzeit“ aus, Wunsch von Thomas): lädt in jedem Niedrigtarif-Fenster mit voller Leistung, bis das Ziel erreicht ist, unabhängig vom Modus (außer „Sofort laden“); keine getrennte Restladung über 90 %. PV-Überschuss lädt in den Überschuss-Modi zusätzlich bis zum Ziel.
- **Ø Strompreis** (Tag/Monat/Jahr, ab Tarifbeginn) = (Arbeitskosten + Verlustaufschlag) / Netzbezug. Verlustaufschlag: 10 % (einstellbar) auf den Netzstrom, der in den Hausakku fließt; der Anteil je Abschnitt = Akkuladung − max(0, PV − Hausverbrauch), begrenzt auf den Netzbezug. `sensor.s10e_pro_energy_charged_from_grid` taugt dafür nicht (bleibt bei Netzladung über Modus 4 auf 0). Der Tageszähler des Hausverbrauchs (`…_house_consumption_today`) enthält die Wallboxen (Bilanz geht auf), anders als der kW-Sensor. Die Arbeitskosten im Attribut sind die tatsächlich bezahlten, ohne Aufschlag.
- **Sommer-Modus** richtet sich nach der Abregelung: Aus Solcast **P50** wird die Energie berechnet, die heute noch über der AC-Grenze (12 kW, einstellbar) anfällt und nur der Akku aufnehmen kann (je Stunde höchstens die DC-Ladeleistung). Ab „Sommer: Morgen ab“ lädt der Akku frei bis zur **Ladegrenze** = 100 % − Überschuss/Kapazität − Reserve (5 %). Danach begrenzt `max_charge` die Ladeleistung auf **PV-Leistung − AC-Grenze + 500 W**, auf 500-W-Stufen aufgerundet: vor der Spitze ist das 0 (Ladesperre), in der Spitze genau der Teil, der sonst abgeregelt würde. Ohne diese Begrenzung lüde der E3DC in der Spitze den gesamten Überschuss und wäre voll, bevor die Leistung über der AC-Grenze anfällt. Die Begrenzung bleibt vor der Spitze stehen (kein Takten); in der Spitze fällt sie weg, sobald der SoC mehr als 3 % unter der mitlaufenden Ladegrenze liegt, und endet mit der letzten Prognosestunde über der Grenze. Optional aktive Entladung bis Ladegrenze + Hausverbrauch bis zur Spitze (Profil minus PV-Prognose), nie unter „Sommer: Entladen bis“. Unter 0,5 kWh erwarteter Abregelung passiert nichts. Im Niedrigtarif hat die Netzladung Vorrang; die Halte-Logik (Entladesperre) bekommt die Ladebegrenzung mit dazu.

## Erfahrungen mit Maestro (warum die Ablösung)

- Maestro rechnete den Bedarf viel zu knapp (z. B. 4,1 kWh für 06–12 Uhr), der Akku war vormittags leer.
- Just-in-Time führte dazu, dass sich der Akku im Niedrigtarif zuerst entlud.
- Die Netzladung hat im Minutentakt an/aus getaktet.

## Offene Punkte / zuerst prüfen

1. **Power-Mode 4** von `e3dc_rscp.set_power_mode` – im Quellcode geprüft (hacs-e3dc `master`, Stand 25.10.2026):
   - Modus 4 ist `SetPowerMode.CHARGE_GRID` = Netzladen (0 Normal, 1 Leerlauf, 2 Entladen, 3 Laden). Gesendet wird `EMS_REQ_SET_POWER` mit Modus und Wert. Der zurückgelesene Ist-Modus (`PowerMode`) nutzt eine **andere** Nummerierung (0 Leerlauf, 1 Entladen, 2 Laden).
   - hacs-e3dc hält Modi ≠ 0 **selbst** per Timer alle 10 s (`coordinator.async_set_power_mode`). Das Gerät fällt ohne Neusenden nach ca. 10–30 s auf Normalbetrieb zurück. Unser Nachsetzen alle 20 s (`POWER_MODE_REFRESH_S`) ist damit unnötig, schadet aber nicht (kein zweiter Timer). Sinnvoll höchstens als Wächter mit längerem Intervall: Nach Neustart von HA oder Reload von `e3dc_rscp` ist deren Timer weg.
   - Modus „0“ stoppt nur den Timer und sendet nichts. Das Gerät kehrt erst nach seinem Timeout zum Normalbetrieb zurück.
   - `power_value` muss bei den Modi 2–4 > 0 sein. Eine Obergrenze prüft hacs-e3dc nicht, das muss bei uns liegen (tut `charge_power_w` mit `max_w`).
   - Noch am Gerät beobachten: hacs-e3dc-Issue #303 (Modus 4 fiel nach Minuten mit `RSCP_ERR_ALREADY_IN_USE` zurück). Ist-Modus im Sensor gegen den Sollwert prüfen.
2. **`set_power_limits` / `clear_power_limits`** – im Quellcode geprüft:
   - `max_discharge: 0` wird unverändert gesendet (nur Obergrenze wird gekappt); der Maintainer bestätigt in Issue #175, dass das die Entladung sperrt. Rückgabe „nicht optimal“ (1) erzeugt nur eine Warnung im Log.
   - Die Limits sind die **dauerhaften** Leistungseinstellungen des Geräts (Portal: „Manuell“), kein Keep-alive. Stürzt HA während der Entladesperre ab, bleibt sie stehen. Beim Start setzt unser Coordinator sie zurück (erster Befehl ohne Vorgänger → `clear_power_limits`).
   - `clear_power_limits` sendet nur `EMS_POWER_LIMITS_USED = false`. Die Firmware stellt dann **alle** Werte auf Werkseinstellung zurück, auch die Entlade-Startschwelle (Issue #403). Eigene, im E3DC-Portal gesetzte Leistungswerte gehen bei jedem Aufheben der Sperre verloren. **Mit Thomas klären**, ob er dort eigene Werte nutzt; falls ja, statt `clear_power_limits` mit `set_power_limits` und seinen Werten zurückstellen.
   - Ob ein gesetztes `max_charge` das Netzladen mit Modus 4 deckelt, ist nirgends belegt – am Gerät testen.
3. **Wallbox-Taster** `toggle_charging`: Zuverlässigkeit, Verzögerung bis `binary_sensor.<wb>_charging` nachzieht (Cooldown aktuell 180 s).
4. Recorder-Statistik: Format von `start` in `statistics_during_period` (float vs. datetime) – im Code beides abgefangen, verifizieren.
5. Sommer-Modus noch nie an einem Tag mit Abregelung beobachtet (Sensor „Sommer: PV über AC-Grenze“, Attribut `ladeleistung_max_w`). Am Gerät prüfen:
   - Hält der E3DC die AC-Leistung bei begrenztem `max_charge` tatsächlich bei 12 kW, oder regelt er trotzdem ab? `sensor.s10e_pro_solar_production` ist die DC-Leistung des Generators; Wandlerverluste sind nicht eingerechnet (der Aufschlag von 500 W deckt sie mit ab).
   - In der Spitze schreibt der Coordinator `set_power_limits` bei jeder 500-W-Stufe neu – das sind dauerhafte Geräteeinstellungen. Wird das zu häufig, Stufe vergrößern oder eine Mindestzeit zwischen zwei Änderungen einbauen. Alternative ohne dauerhafte Einstellung wäre Power-Mode 3 (Laden mit Wert); dessen Verhalten bei zu wenig PV ist aber nicht belegt.
   - Eine Einspeisebegrenzung des Netzbetreibers ist nicht berücksichtigt (dann „Sommer: AC-Grenze“ entsprechend senken; der Hausverbrauch zählt dann nicht mehr zur Grenze).
6. Options-Flow: optionale Felder lassen sich nicht wieder leeren (Werte werden gemergt).
7. Tests: Integrationstest mit `pytest-homeassistant-custom-component` (Unit-Tests für `planner.py` liegen in `tests/test_planner.py`).

## Livegang

Seit 03.11.2026 produktiv (Simulationsmodus aus). Seit 05.11.2026 sind E3DC Maestro (Integration, Cockpit, Dashboard, HACS-Dateien) und die abgelösten Automationen für Netzlade-Ziel, SG-Ready, WP-Solltemperatur und Maestro-Entladung gelöscht; ein Zurückfallen auf den alten Stand ist nicht mehr vorgesehen. Der Energiemanager ist die einzige Steuerung für Akku, Wallboxen und Wärmepumpe.

Thomas nutzt keine eigenen Leistungswerte im E3DC-Portal; `clear_power_limits` (Werkseinstellung) ist damit in Ordnung. `number.remko_mqtt_kalter_warmer` steht nach einem HA-Neustart einige Minuten auf „unknown“; so lange schreibt der Energiemanager die Anhebung nicht.

## Arbeitsweise

- Änderungen klein halten. Nach jeder Änderung die `planner.py`-Tests laufen lassen:
  `python -m unittest discover -s tests -v` (nur Standardbibliothek, läuft auch unter pytest).
  Die Tests laden `planner.py` direkt aus der Datei, weil das Paket-`__init__` Home Assistant importiert.
- Versionsnummer in `manifest.json` erhöhen und passendes GitHub-Release anlegen, damit HACS das Update anbietet.
- Wenn der HA-MCP-Server verbunden ist: Entitäten, Logs und den Sensor „Akku-Entscheidung“ in der echten Installation prüfen, bevor der Simulationsmodus ausgeschaltet wird. Steuernde Aktionen in HA nur nach Rückfrage bei Thomas.
