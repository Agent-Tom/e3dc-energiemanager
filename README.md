# Energiemanager (E3DC) für Home Assistant

Eigene Integration zur Steuerung von E3DC-Hausakku, E3DC-Wallboxen und einer SG-Ready-Wärmepumpe nach Stromtarif, Wetter- und PV-Prognose.

## Funktionen

- **Stromtarif mit mehreren Zeitfenstern** (Stufen `low`, `normal`, `high`, je mit Preis)
- **Netzladung im Niedrigtarif**: Ziel-SoC aus stündlichem Verbrauchsprofil (Recorder-Statistik), Temperaturkorrektur nach Wärmepumpen-Modell und Solcast-Prognose für den Zeitraum bis zum nächsten Niedrigtarif-Fenster. Was die PV bis Fensterende über den Hausverbrauch hinaus liefert, wird nicht aus dem Netz geladen. Die Ladeleistung wird so gewählt, dass das Ziel erst kurz vor Fensterende erreicht wird.
- **Akku im Niedrigtarif halten**: Entladung gesperrt, das Haus läuft günstig aus dem Netz.
- **Reserve bis Niedrigtarif**: Unter der Reserve (Standard 20 %) pausiert die Entladung und setzt erst wieder ein, wenn der Rest bei der Entladeleistung der letzten 2 Stunden (einstellbar) genau bis zum nächsten Niedrigtarif reicht. Während der Pause zählt die Leistung, die der Akku liefern müsste (Haus ohne Wallboxen minus PV). So steht der Akku nicht stundenlang leer. Im Hochtarif entlädt er weiter bis zu dessen Ende, solange dann noch mindestens 5 % (einstellbar) übrig bleiben.
- **Sommer-Modus**: Sagt die PV-Prognose für heute Leistung über der AC-Grenze voraus, lädt der Akku morgens nur bis zu einer Ladegrenze und bleibt dann bis zur Spitze gesperrt (optional aktive Entladung, unter Berücksichtigung des Hausverbrauchs bis dahin). In der Spitze nimmt der Akku nur die PV-Leistung über der AC-Grenze auf, der Rest wird eingespeist. So ist mittags genau so viel Platz frei, wie sonst abgeregelt würde. Der Sensor „Sommer: PV über AC-Grenze“ zeigt die erwartete Energie, Beginn und Ende der Spitze, die Ladegrenze und die aktuelle Ladebegrenzung.
- **Wallboxen** (E3DC RSCP) mit je einem Modus: Aus, Sofort laden, Nur Niedrigtarif, Nur PV-Überschuss, PV-Überschuss + Niedrigtarif. Ein Status-Sensor je Wallbox zeigt Ausgesteckt, Angeschlossen oder Lädt. Für Wallboxen und Wärmepumpe endet der Niedrigtarif 3 Minuten früher, damit sie vor dem Tarifwechsel heruntergefahren sind.
- **Zielladung** je Wallbox: Ladestand des Autos in % oder Energiemenge in kWh bis zu einer Uhrzeit, jeden Tag, solange sie eingeschaltet ist. Geladen wird in den günstigsten Viertelstunden vor der Zielzeit, davon in den spätesten, sodass das Ziel erst kurz vor der Zielzeit erreicht ist. Über 90 % lädt das Auto in den günstigen Zeiten nur bis 90 %, der Rest folgt direkt vor der Zielzeit. Bis zu zwei Autos mit eigenem Ladestand-, Ladelimit- und Ladekabel-Sensor und eigener Akkukapazität: Steckt nur eine Wallbox, hängt dort das Auto, dessen Kabel steckt (ohne Kabel-Sensor das einzige, das in Frage kommt); sind beide belegt, gilt je Wallbox ein Vorgabe-Fahrzeug. Die Zielladung ersetzt die Netzladung des Modus; „Sofort laden“ hat Vorrang, PV-Überschuss lädt in den Überschuss-Modi zusätzlich (beim Ladestand-Ziel nur bis 90 %).
- **Ø Strompreis** heute, im Monat und im Jahr: Netzbezug aus der Recorder-Statistik (volle Stunden, laufende Stunde in 5-Minuten-Schritten), je Abschnitt mit dem Tarifpreis bewertet, frühestens ab Tarifbeginn. Netzstrom, der über den Hausakku geht, bekommt einen Aufschlag für die Wandlungsverluste (Standard 10 %); den Anteil liefert je Abschnitt die Bilanz Akkuladung − PV-Überschuss, höchstens der Netzbezug. Attribute mit kWh, davon über den Akku, Arbeitskosten, Verlustaufschlag, anteiligem Grundpreis und Ø inklusive Grundpreis. Das Attribut `verlauf` (Liste aus `ts` in ms, `kwh`, `ct`) liefert die Werte der letzten 31 Tage, der Monate und der Jahre für Balkendiagramme, z. B. mit apexcharts-card und `data_generator`.
- **Wärmepumpe**: SG-Ready „Einschaltempfehlung“ im Niedrigtarif und bei PV-Überschuss, optional Sperre im Hochtarif. Die SG-Ready-Kontakte haben einen eigenen Schalter („SG-Ready-Steuerung“); ist er aus, bleibt nur die Temperaturanhebung. Kälter/Wärmer-Anhebung aus vier einstellbaren Teilen: unter einer Außentemperatur-Schwelle (z. B. unter 5 °C +1 K), Korrektur nach der Vorhersage für die nächsten 24 h (z. B. 5 °C kälter +1 K, 5 °C wärmer −1 K) Boost im Niedrigtarif und eine pauschale Anpassung in 0,5-K-Schritten.

## Voraussetzungen

- Integration **E3DC Remote Storage Control Protocol** (`e3dc_rscp`)
- **Solcast PV Forecast** (Sensoren mit Attribut `detailedHourly`)
- Eine Wetter-Entität mit stündlicher Vorhersage
- Recorder mit Langzeitstatistik für den Hausverbrauchssensor

## Installation über HACS

1. HACS → ⋮ → Benutzerdefinierte Repositories → URL dieses Repos, Typ „Integration“
2. „Energiemanager (E3DC)“ herunterladen, Home Assistant neu starten
3. Einstellungen → Geräte & Dienste → Integration hinzufügen → Energiemanager

## Tarif-Format

```
02:00-06:00=low@0.1825; 12:00-16:00=low@0.1825; 18:00-21:00=high@0.3026
```

Zeiten außerhalb der Fenster gelten als `normal` mit dem Normalpreis. Dazu kommen Grundpreis (€/Monat) und „Tarif gilt ab“ für die Preisstatistik.

## Erste Inbetriebnahme – wichtig

Der **Simulationsmodus ist nach der Installation eingeschaltet**. Die Integration rechnet dann alles und zeigt ihre Entscheidungen im Sensor „Akku-Entscheidung“ an, schaltet aber nichts. Erst wenn die Entscheidungen ein paar Tage plausibel aussehen, den Simulationsmodus ausschalten.

Vorher alle anderen Steuerungen abschalten, die dieselben Geräte bedienen, sonst arbeiten sie gegeneinander, zum Beispiel:

- E3DC Maestro: „Regelung aktiv“ aus
- Automationen für Netzlade-Ziel, SG-Ready und Wärmepumpen-Solltemperatur

## Wichtige Entitäten

| Entität | Bedeutung |
|---|---|
| Sensor „Netzlade-Ziel“ | Ziel-SoC des laufenden oder nächsten Niedrigtarif-Fensters, Attribute mit der Rechnung |
| Sensor „Akku-Entscheidung“ | Was gerade mit dem Akku passiert und warum |
| Sensor „Netzladeleistung“ | Aktuelle Netzladeleistung |
| Sensor „Strompreis“ und „Strompreis (ct/kWh)“ | Aktueller Tarifpreis in EUR/kWh (für das Energie-Dashboard) und in ct/kWh (zur Anzeige) |
| Select „Wallbox … Modus“ | Lademodus je Wallbox |
| Sensor „Wallbox … Status“ | Ausgesteckt, angeschlossen oder lädt; Attribute mit Modus und Zielladung |
| Schalter „Wallbox … Zielladung“ und „Wallbox … Zielladung mit Uhrzeit“ (aus = ohne Zielzeit, lädt im Niedrigtarif bis zum Ziel), Zeit „Wallbox … fertig um“, Select „Wallbox … Zielart“, Zahlen „Ziel-Ladestand“ und „Ziel-Energie“ | Zielladung je Wallbox |
| Schalter „Simulationsmodus“ | Nur rechnen, nichts schalten |

## Hinweise zur E3DC-Ansteuerung

- Netzladung: `e3dc_rscp.set_power_mode` mit Modus 4 (Netzladen), wird alle 20 s erneuert.
- Entladesperre und Ladesperre: `e3dc_rscp.set_power_limits`, aufgehoben mit `clear_power_limits`.
- Beim Entladen der Integration oder beim Ausschalten von „Regelung aktiv“ wird der Akku wieder dem E3DC überlassen (Modus 0, Grenzen gelöscht).

## Wärmepumpen-Modell

Tagesverbrauch ≈ `base + max(min, a − b·T)`, Standard `35, 70, 5.5, 6`. Der Temperaturfaktor ist `Modell(T Prognose) / Modell(T Historie)`, begrenzt auf 0,5–2,0. Für die Hochrechnung zählt nur dieses Verhältnis, also wie stark der Verbrauch je Grad steigt.
