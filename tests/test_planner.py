"""Unit-Tests für planner.py (reine Rechenlogik, ohne Home Assistant).

Ausführen im Repo-Wurzelordner:

    python -m unittest discover -s tests -v

Läuft auch unter pytest. Keine Abhängigkeiten außer der Standardbibliothek.
"""
from __future__ import annotations

from datetime import datetime, time, timedelta, timezone
import importlib.util
from pathlib import Path
import sys
import unittest

# planner.py direkt laden: Das Paket-__init__ importiert Home Assistant.
_PFAD = Path(__file__).resolve().parents[1] / "custom_components" / "energiemanager" / "planner.py"
_spec = importlib.util.spec_from_file_location("energiemanager_planner", _PFAD)
planner = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = planner
_spec.loader.exec_module(planner)

# Fenster wie DEFAULT_TARIFF in const.py (Octopus Heat), Preise gerundet
OCTOPUS = "02:00-06:00=low@0.18; 12:00-16:00=low@0.18; 18:00-21:00=high@0.35"
MODELL = (35.0, 70.0, 5.5, 6.0)
KAPAZITAET = 32.6


def dt(h: int, m: int = 0, tag: int = 2) -> datetime:
    """Zeitpunkt am 2.11.2026, mit tag=3 am Folgetag."""
    return datetime(2026, 11, tag, h, m)


class TestParseTariff(unittest.TestCase):
    def test_octopus(self):
        w = planner.parse_tariff(OCTOPUS)
        self.assertEqual(len(w), 3)
        self.assertEqual(w[0], planner.TariffWindow(time(2), time(6), "low", 0.18))
        self.assertEqual(w[1], planner.TariffWindow(time(12), time(16), "low", 0.18))
        self.assertEqual(w[2], planner.TariffWindow(time(18), time(21), "high", 0.35))

    def test_zeilenumbruch_komma_und_grossschreibung(self):
        w = planner.parse_tariff("02:00-06:00=LOW@0,18\n18:00 - 21:00 = high")
        self.assertEqual(w[0].level, "low")
        self.assertAlmostEqual(w[0].price, 0.18)
        self.assertEqual(w[1], planner.TariffWindow(time(18), time(21), "high", None))

    def test_ohne_stufe_ist_low(self):
        w = planner.parse_tariff("02:00-06:00")
        self.assertEqual(w, [planner.TariffWindow(time(2), time(6), "low", None)])

    def test_24_uhr_ist_mitternacht(self):
        w = planner.parse_tariff("22:00-24:00=high")
        self.assertEqual(w[0].end, time(0))
        self.assertEqual(w[0].duration, timedelta(hours=2))

    def test_leere_eintraege_werden_uebersprungen(self):
        self.assertEqual(len(planner.parse_tariff(" ; ;02:00-06:00=low; ")), 1)
        self.assertEqual(planner.parse_tariff(""), [])

    def test_unbekannte_stufe(self):
        with self.assertRaises(ValueError):
            planner.parse_tariff("02:00-06:00=billig@0.1")

    def test_kaputte_zeit(self):
        with self.assertRaises(ValueError):
            planner.parse_tariff("02-06=low")


class TestTariffWindowDuration(unittest.TestCase):
    def test_am_selben_tag(self):
        self.assertEqual(planner.TariffWindow(time(2), time(6), "low").duration, timedelta(hours=4))

    def test_ueber_mitternacht(self):
        self.assertEqual(planner.TariffWindow(time(22), time(2), "low").duration, timedelta(hours=4))

    def test_gleicher_start_und_ende_ist_ganzer_tag(self):
        self.assertEqual(planner.TariffWindow(time(0), time(0), "low").duration, timedelta(hours=24))


class TestFenster(unittest.TestCase):
    def setUp(self):
        self.w = planner.parse_tariff(OCTOPUS)

    def test_current_level(self):
        erwartet = {
            dt(1): "normal",
            dt(2): "low",
            dt(5, 59): "low",
            dt(6): "normal",  # Fensterende ist exklusiv
            dt(12): "low",
            dt(16): "normal",
            dt(18): "high",
            dt(20, 59): "high",
            dt(21): "normal",
        }
        for zeit, stufe in erwartet.items():
            with self.subTest(zeit=zeit):
                self.assertEqual(planner.current_level(self.w, zeit), stufe)

    def test_device_level_endet_frueher(self):
        vorlauf = timedelta(minutes=3)
        erwartet = {
            dt(1, 59): "normal",
            dt(2): "low",  # Beginn unverändert
            dt(5, 56): "low",
            dt(5, 57): "normal",
            dt(5, 59): "normal",
            dt(6): "normal",
            dt(19): "high",
            dt(20, 59): "high",  # Hochtarif endet nicht früher
        }
        for zeit, stufe in erwartet.items():
            with self.subTest(zeit=zeit):
                self.assertEqual(planner.device_level(self.w, zeit, vorlauf), stufe)
        self.assertEqual(planner.device_level(self.w, dt(5, 59), timedelta(0)), "low")

    def test_device_level_angrenzende_fenster(self):
        vorlauf = timedelta(minutes=3)
        w = planner.parse_tariff("02:00-06:00=low; 06:00-07:00=low; 07:00-08:00=high")
        self.assertEqual(planner.device_level(w, dt(5, 58), vorlauf), "low")
        self.assertEqual(planner.device_level(w, dt(6, 58), vorlauf), "high")
        self.assertFalse(planner.low_ending(w, dt(5, 58), vorlauf))
        self.assertTrue(planner.low_ending(w, dt(6, 58), vorlauf))

    def test_current_price(self):
        self.assertEqual(planner.current_price(self.w, dt(3), 0.27), 0.18)
        self.assertEqual(planner.current_price(self.w, dt(19), 0.27), 0.35)
        self.assertEqual(planner.current_price(self.w, dt(10), 0.27), 0.27)

    def test_fenster_ohne_preis_nimmt_normalpreis(self):
        w = planner.parse_tariff("02:00-06:00=low")
        self.assertEqual(planner.current_price(w, dt(3), 0.27), 0.27)

    def test_fenster_ueber_mitternacht(self):
        w = planner.parse_tariff("22:00-02:00=low@0.1")
        frueh = planner.current_window(w, dt(1))
        self.assertEqual((frueh.start, frueh.end), (dt(22, tag=1), dt(2)))
        spaet = planner.current_window(w, dt(23))
        self.assertEqual((spaet.start, spaet.end), (dt(22), dt(2, tag=3)))
        self.assertIsNone(planner.current_window(w, dt(2)))

    def test_occurrences_sortiert_und_vollstaendig(self):
        occ = planner.occurrences(self.w, dt(10))
        self.assertEqual(len(occ), 3 * 5)  # 1 Tag zurück, heute, 3 Tage voraus
        self.assertEqual(occ, sorted(occ, key=lambda o: o.start))
        self.assertEqual(occ[0].start, dt(2, tag=1))

    def test_relevant_low_window(self):
        erwartet = {
            dt(1): dt(2),
            dt(3): dt(2),  # laufendes Fenster
            dt(6): dt(12),  # Fenster gerade zu Ende
            dt(7): dt(12),
            dt(15, 59): dt(12),
            dt(17): dt(2, tag=3),
        }
        for zeit, start in erwartet.items():
            with self.subTest(zeit=zeit):
                self.assertEqual(planner.relevant_low_window(self.w, zeit).start, start)

    def test_next_low_after(self):
        self.assertEqual(planner.next_low_after(self.w, dt(6)).start, dt(12))
        self.assertEqual(planner.next_low_after(self.w, dt(16)).start, dt(2, tag=3))
        # Start genau zum Zeitpunkt zählt mit
        self.assertEqual(planner.next_low_after(self.w, dt(2)).start, dt(2))

    def test_ohne_niedrigtarif(self):
        w = planner.parse_tariff("18:00-21:00=high@0.35")
        self.assertIsNone(planner.relevant_low_window(w, dt(10)))
        self.assertIsNone(planner.next_low_after(w, dt(10)))

    def test_key_ist_startzeit(self):
        self.assertEqual(planner.relevant_low_window(self.w, dt(7)).key, "2026-11-02T12:00:00")

    def test_zeitzonenbehaftete_zeiten(self):
        tz = timezone(timedelta(hours=1))
        jetzt = datetime(2026, 11, 2, 3, 0, tzinfo=tz)
        o = planner.current_window(self.w, jetzt)
        self.assertEqual(o.end, datetime(2026, 11, 2, 6, 0, tzinfo=tz))


class TestBilanz(unittest.TestCase):
    PROFIL = [float(h) for h in range(24)]  # Stunde h verbraucht h kW

    def test_hourly_sum_volle_stunden(self):
        self.assertAlmostEqual(planner.hourly_sum(self.PROFIL, dt(6), dt(9)), 6 + 7 + 8)

    def test_hourly_sum_anteilig(self):
        self.assertAlmostEqual(planner.hourly_sum(self.PROFIL, dt(6, 30), dt(8, 15)), 0.5 * 6 + 7 + 0.25 * 8)

    def test_hourly_sum_ueber_mitternacht(self):
        self.assertAlmostEqual(planner.hourly_sum(self.PROFIL, dt(23), dt(1, tag=3)), 23 + 0)

    def test_hourly_sum_leerer_zeitraum(self):
        self.assertEqual(planner.hourly_sum(self.PROFIL, dt(9), dt(9)), 0.0)
        self.assertEqual(planner.hourly_sum(self.PROFIL, dt(9), dt(8)), 0.0)

    def test_pv_sum(self):
        fc = [(dt(10), 2.0), (dt(11), 4.0)]
        self.assertAlmostEqual(planner.pv_sum(fc, dt(10), dt(12)), 6.0)
        self.assertAlmostEqual(planner.pv_sum(fc, dt(10, 30), dt(11, 30)), 1.0 + 2.0)
        self.assertEqual(planner.pv_sum(fc, dt(12), dt(16)), 0.0)
        self.assertEqual(planner.pv_sum([], dt(0), dt(23)), 0.0)

    def test_mean_temp(self):
        fc = [(dt(h), float(h)) for h in range(24)]
        self.assertAlmostEqual(planner.mean_temp(fc, dt(6), dt(9)), 7.0)  # Ende exklusiv
        self.assertIsNone(planner.mean_temp(fc, dt(6, 10), dt(6, 50)))
        self.assertIsNone(planner.mean_temp([], dt(0), dt(23)))


class TestTemperatur(unittest.TestCase):
    def test_hp_daily_model(self):
        self.assertAlmostEqual(planner.hp_daily_model(10, MODELL), 35 + 70 - 55)
        self.assertAlmostEqual(planner.hp_daily_model(0, MODELL), 35 + 70)
        self.assertAlmostEqual(planner.hp_daily_model(20, MODELL), 35 + 6)  # Mindestverbrauch WP

    def test_temp_correction(self):
        self.assertAlmostEqual(planner.temp_correction(5, 10, MODELL), 77.5 / 50)
        self.assertAlmostEqual(planner.temp_correction(10, 10, MODELL), 1.0)

    def test_temp_correction_begrenzt(self):
        self.assertEqual(planner.temp_correction(-10, 10, MODELL), 2.0)  # 160/50 = 3,2
        self.assertEqual(planner.temp_correction(25, -5, MODELL), 0.5)  # 41/132,5 = 0,31
        # Knapp unter der Obergrenze bleibt der Faktor unverändert
        self.assertAlmostEqual(planner.temp_correction(1, 10, MODELL), 99.5 / 50)

    def test_temp_correction_ohne_daten(self):
        self.assertEqual(planner.temp_correction(None, 10, MODELL), 1.0)
        self.assertEqual(planner.temp_correction(5, None, MODELL), 1.0)


class TestBuildPlan(unittest.TestCase):
    def plan(self, jetzt, profil_kw=1.0, **kw):
        windows = planner.parse_tariff(OCTOPUS)
        args = dict(
            window=planner.relevant_low_window(windows, jetzt),
            windows=windows,
            profile_kw=[profil_kw] * 24,
            pv_forecast=[],
            temp_forecast=[],
            t_history=None,
            hp_model=MODELL,
            capacity_kwh=KAPAZITAET,
            safety=1.5,
            buffer_pct=10,
            min_soc=25,
            max_soc=95,
        )
        args.update(kw)
        return planner.build_plan(**args)

    def test_mittagsfenster_deckt_16_bis_02(self):
        p = self.plan(dt(12))
        self.assertEqual((p.window_start, p.window_end), (dt(12), dt(16)))
        self.assertEqual((p.cover_start, p.cover_end), (dt(16), dt(2, tag=3)))
        self.assertEqual(p.window_key, dt(12).isoformat())
        self.assertEqual(p.consumption_kwh, 10.0)
        self.assertEqual(p.temp_factor, 1.0)
        self.assertEqual(p.need_kwh, 15.0)  # 10 kWh × 1,5
        # 15 / 32,6 = 46,0 % + 10 Puffer = 56,0 -> auf 5 gerundet 55
        self.assertEqual(p.target_soc, 55)

    def test_nachtfenster_deckt_06_bis_12_abzueglich_pv(self):
        pv = [(dt(9), 2.0), (dt(10), 2.0), (dt(11), 2.0), (dt(12), 5.0)]  # 12 Uhr liegt außerhalb
        p = self.plan(dt(1), profil_kw=2.0, pv_forecast=pv)
        self.assertEqual((p.cover_start, p.cover_end), (dt(6), dt(12)))
        self.assertEqual(p.pv_kwh, 6.0)
        self.assertEqual(p.need_kwh, 12.0)  # 12 kWh × 1,5 − 6
        # 12 / 32,6 = 36,8 % + 10 = 46,8 -> 45
        self.assertEqual(p.target_soc, 45)

    def test_puffer_sind_prozentpunkte_soc(self):
        ohne = self.plan(dt(12), buffer_pct=0)
        mit = self.plan(dt(12), buffer_pct=10)
        self.assertEqual(mit.target_soc - ohne.target_soc, 10)

    def test_pv_ueber_bedarf_ergibt_mindestziel(self):
        pv = [(dt(6) + timedelta(hours=i), 9.0) for i in range(6)]
        p = self.plan(dt(1), pv_forecast=pv)
        self.assertEqual(p.need_kwh, 0.0)
        self.assertEqual(p.target_soc, 25)

    def test_obergrenze(self):
        p = self.plan(dt(12), profil_kw=5.0)
        self.assertEqual(p.target_soc, 95)

    def test_temperaturfaktor(self):
        temp = [(dt(16) + timedelta(hours=i), 5.0) for i in range(10)]
        temp.append((dt(14), 30.0))  # außerhalb des Deckungszeitraums
        p = self.plan(dt(12), temp_forecast=temp, t_history=10.0)
        self.assertEqual(p.t_forecast, 5.0)
        self.assertEqual(p.t_history, 10.0)
        self.assertEqual(p.temp_factor, round(77.5 / 50, 3))
        self.assertAlmostEqual(p.consumption_kwh, round(10 * 77.5 / 50, 2))
        # 15,5 × 1,5 = 23,25 kWh -> 71,3 % + 10 = 81,3 -> 80
        self.assertEqual(p.target_soc, 80)

    def test_reason(self):
        p = self.plan(dt(12))
        self.assertIn("16:00–02:00", p.reason)
        self.assertIn("Ziel 55 %", p.reason)

    def test_ohne_folgefenster_zwoelf_stunden(self):
        windows = planner.parse_tariff("02:00-06:00=low")
        fenster = planner.WindowOccurrence(dt(2), dt(6), "low", None)
        p = self.plan(dt(1), window=fenster, windows=[w for w in windows if w.level != "low"])
        self.assertEqual(p.cover_end, dt(18))


class TestChargePower(unittest.TestCase):
    def leistung(self, **kw):
        args = dict(
            soc=50, target_soc=80, capacity_kwh=KAPAZITAET, now=dt(2), window_end=dt(6), min_w=1500, max_w=8500
        )
        args.update(kw)
        return planner.charge_power_w(**args)

    def test_ziel_kurz_vor_fensterende(self):
        # 30 % von 32,6 kWh / 0,95 = 10,29 kWh in 3:45 h = 2745 W -> 2800
        self.assertEqual(self.leistung(), 2800)

    def test_wirkungsgrad(self):
        # 9,78 kWh in 3,75 h = 2608 W -> 2700
        self.assertEqual(self.leistung(efficiency=1.0), 2700)

    def test_ziel_erreicht(self):
        self.assertEqual(self.leistung(soc=80), 0)
        self.assertEqual(self.leistung(soc=85), 0)

    def test_mindestleistung(self):
        self.assertEqual(self.leistung(soc=79), 1500)

    def test_hoechstleistung(self):
        self.assertEqual(self.leistung(soc=0, target_soc=95, now=dt(5)), 8500)

    def test_in_den_letzten_15_minuten_volle_leistung(self):
        self.assertEqual(self.leistung(soc=79, now=dt(5, 50)), 8500)
        self.assertEqual(self.leistung(soc=79, now=dt(7)), 8500)

    def test_nie_unter_pv_ueberschuss(self):
        self.assertEqual(self.leistung(pv_surplus_w=4000), 4000)
        self.assertEqual(self.leistung(pv_surplus_w=4050), 4100)
        self.assertEqual(self.leistung(pv_surplus_w=20000), 8500)

    def test_zeitzonenbehaftete_zeiten(self):
        tz = timezone(timedelta(hours=1))
        p = self.leistung(now=dt(2).replace(tzinfo=tz), window_end=dt(6).replace(tzinfo=tz))
        self.assertEqual(p, 2800)


class TestPvImFenster(unittest.TestCase):
    # Mittagsfenster 12–16 Uhr, Haus 1 kW, sonniger Tag
    PROGNOSE = [(dt(h), kw) for h, kw in [(12, 9.0), (13, 8.0), (14, 6.0), (15, 0.5)]]

    def test_surplus(self):
        profil = [1.0] * 24
        self.assertAlmostEqual(planner.surplus(profil, self.PROGNOSE, dt(12), dt(16)), 8 + 7 + 5)
        self.assertAlmostEqual(planner.surplus(profil, self.PROGNOSE, dt(13, 30), dt(16)), 3.5 + 5)
        self.assertAlmostEqual(planner.surplus(profil, [], dt(12), dt(16)), 0.0)

    def test_surplus_und_deficit_ergaenzen_sich(self):
        profil = [1.0] * 24
        pv = planner.pv_sum(self.PROGNOSE, dt(12), dt(16))
        haus = planner.hourly_sum(profil, dt(12), dt(16))
        bilanz = planner.surplus(profil, self.PROGNOSE, dt(12), dt(16)) - planner.deficit(
            profil, self.PROGNOSE, dt(12), dt(16)
        )
        self.assertAlmostEqual(bilanz, pv - haus)

    def test_grid_charge_target(self):
        # 16,3 kWh PV-Überschuss = 50 % von 32,6 kWh
        self.assertAlmostEqual(planner.grid_charge_target(55, 16.3, KAPAZITAET), 5.0)
        self.assertEqual(planner.grid_charge_target(55, 0.0, KAPAZITAET), 55)
        # PV deckt mehr als das Ziel: gar nicht aus dem Netz laden
        self.assertEqual(planner.grid_charge_target(55, 40.0, KAPAZITAET), 0.0)


class TestSommer(unittest.TestCase):
    # Sonniger Tag: Spitze von 11 bis 15 Uhr über der AC-Grenze von 12 kW
    PROGNOSE = [
        (dt(h), kw)
        for h, kw in [(9, 8.0), (10, 11.0), (11, 14.0), (12, 17.0), (13, 18.0), (14, 15.0), (15, 12.0)]
    ]

    def test_clipping(self):
        kwh, ab, bis = planner.clipping(self.PROGNOSE, dt(5), dt(0, tag=3), 12.0, 12.0)
        self.assertAlmostEqual(kwh, 2 + 5 + 6 + 3)  # 15 Uhr liegt genau auf der Grenze
        self.assertEqual((ab, bis), (dt(11), dt(15)))

    def test_clipping_nur_im_zeitraum(self):
        kwh, ab, bis = planner.clipping(self.PROGNOSE, dt(12, 30), dt(0, tag=3), 12.0, 12.0)
        self.assertAlmostEqual(kwh, 0.5 * 5 + 6 + 3)
        self.assertEqual(ab, dt(12, 30))  # laufende Spitze beginnt jetzt
        self.assertEqual(bis, dt(15))
        self.assertEqual(planner.clipping(self.PROGNOSE, dt(5), dt(11), 12.0, 12.0), (0.0, None, None))
        _, _, bis = planner.clipping(self.PROGNOSE, dt(5), dt(13, 20), 12.0, 12.0)
        self.assertEqual(bis, dt(13, 20))

    def test_clipping_begrenzt_auf_dc_ladeleistung(self):
        kwh, _, _ = planner.clipping([(dt(12), 30.0)], dt(5), dt(0, tag=3), 12.0, 12.0)
        self.assertAlmostEqual(kwh, 12.0)

    def test_kein_clipping_an_trueben_tagen(self):
        fc = [(dt(h), 6.0) for h in range(9, 17)]
        self.assertEqual(planner.clipping(fc, dt(5), dt(0, tag=3), 12.0, 12.0), (0.0, None, None))

    def test_unsortierte_prognose(self):
        _, ab, bis = planner.clipping(list(reversed(self.PROGNOSE)), dt(5), dt(0, tag=3), 12.0, 12.0)
        self.assertEqual((ab, bis), (dt(11), dt(15)))

    def test_summer_soc_ceiling(self):
        # 16,3 kWh = 50 % von 32,6 kWh, dazu 5 % Reserve
        self.assertAlmostEqual(planner.summer_soc_ceiling(16.3, KAPAZITAET, 5), 45.0)
        self.assertEqual(planner.summer_soc_ceiling(0.0, KAPAZITAET, 0), 100.0)
        self.assertEqual(planner.summer_soc_ceiling(40.0, KAPAZITAET, 5), 0.0)


    def test_deficit(self):
        # Haus 1 kW konstant, PV ab 9 Uhr: 8 kW, davor nichts
        profil = [1.0] * 24
        self.assertAlmostEqual(planner.deficit(profil, self.PROGNOSE, dt(5), dt(11)), 4.0)
        self.assertAlmostEqual(planner.deficit(profil, self.PROGNOSE, dt(5, 30), dt(9)), 3.5)
        self.assertAlmostEqual(planner.deficit(profil, self.PROGNOSE, dt(9), dt(11)), 0.0)
        self.assertAlmostEqual(planner.deficit(profil, [(dt(7), 0.4)], dt(7), dt(8)), 0.6)

    def test_reserve_resume(self):
        # 4 kW Verbrauch: 5 kWh reichen 1:15 h, also ab 00:45 bis zum Fenster um 02:00
        start = dt(2, tag=3)
        self.assertEqual(planner.reserve_resume(5.0, 4.0, dt(18), start), dt(0, 45, tag=3))
        # Reicht die Energie schon jetzt bis zum Fenster, gleich weiter entladen
        self.assertEqual(planner.reserve_resume(40.0, 4.0, dt(18), start), dt(18))
        self.assertEqual(planner.reserve_resume(5.0, 4.0, dt(1, 30, tag=3), start), dt(1, 30, tag=3))
        # Leerer Akku: Pause bis zum Fenster; kein Verbrauch: nichts zu pausieren
        self.assertEqual(planner.reserve_resume(0.0, 4.0, dt(18), start), start)
        self.assertEqual(planner.reserve_resume(5.0, 0.0, dt(18), start), dt(18))

    def test_high_end(self):
        w = planner.parse_tariff(OCTOPUS)
        self.assertEqual(planner.high_end(w, dt(19, 30)), dt(21))
        self.assertIsNone(planner.high_end(w, dt(21)))
        self.assertIsNone(planner.high_end(w, dt(3)))
        # Aneinander anschließende Hochtarif-Fenster zählen zusammen
        w2 = planner.parse_tariff("17:00-18:00=high; 18:00-21:00=high; 02:00-06:00=low")
        self.assertEqual(planner.high_end(w2, dt(17, 15)), dt(21))

    def test_soc_after(self):
        # 2 kW über 1,5 h aus 25 kWh: 3 kWh = 12 %
        self.assertAlmostEqual(planner.soc_after(18.0, 25.0, 2.0, dt(19, 30), dt(21)), 6.0)
        self.assertAlmostEqual(planner.soc_after(18.0, 25.0, 2.0, dt(21), dt(19)), 18.0)

    def test_battery_demand(self):
        # Abschnitt 1: Akku entlädt 3 kW. 2: gesperrt, Haus 2 kW (ohne Wallboxen) → 2 kW.
        # 3: gesperrt, PV deckt das Haus → 0. Mittel (3 + 2 + 0) / 3
        entladung = {1: 3.0, 2: 0.0, 3: 0.0}
        haus = {1: 3.0, 2: 2.0, 3: 2.0}
        pv = {3: 5.0}
        self.assertAlmostEqual(planner.battery_demand_kw(entladung, haus, pv), 5 / 3)
        # Akku speist die Wallbox mit: die Entladeleistung liegt über dem Hausverbrauch und zählt
        self.assertAlmostEqual(planner.battery_demand_kw({1: 8.0}, {1: 2.0}, {}), 8.0)
        # Nur Entladeleistung bekannt
        self.assertAlmostEqual(planner.battery_demand_kw({1: 4.0, 2: 2.0}, {}, {}), 3.0)
        self.assertIsNone(planner.battery_demand_kw({}, {}, {}))

    def test_peak_charge_limit(self):
        # PV 14,2 kW bei 12 kW AC: 2,2 kW + 0,5 kW Aufschlag, auf 500 W aufgerundet
        self.assertEqual(planner.peak_charge_limit_w(14.2, 12.0, 12000, 500, 500), 3000)
        self.assertEqual(planner.peak_charge_limit_w(14.0, 12.0, 12000, 500, 500), 2500)
        self.assertEqual(planner.peak_charge_limit_w(11.8, 12.0, 12000, 500, 500), 500)
        # Unter der Grenze: Ladesperre
        self.assertEqual(planner.peak_charge_limit_w(11.5, 12.0, 12000, 500, 500), 0)
        self.assertEqual(planner.peak_charge_limit_w(3.0, 12.0, 12000, 500, 500), 0)
        # Nie über die Ladeleistung des Akkus
        self.assertEqual(planner.peak_charge_limit_w(30.0, 12.0, 12000, 500, 500), 12000)

class TestWpOffset(unittest.TestCase):
    EIN = dict(
        threshold_c=5, threshold_k=1, cold_c=5, cold_k=1, warm_c=5, warm_k=1,
        boost_k=2, low=False, was_below=False, hysteresis=0.5,
    )

    def wp(self, jetzt, in24, **kw):
        return planner.hp_offset(jetzt, in24, **{**self.EIN, **kw})

    def test_schwelle(self):
        erwartet = {-3: 1.0, 4.9: 1.0, 5: 0.0, 12: 0.0}
        for temp, k in erwartet.items():
            with self.subTest(temp=temp):
                self.assertEqual(self.wp(temp, temp).total, k)

    def test_schwelle_hysterese(self):
        # Einmal drunter, bleibt die Anhebung bis Schwelle + 0,5
        self.assertEqual(self.wp(5.3, 5.3, was_below=True).total, 1.0)
        self.assertTrue(self.wp(5.3, 5.3, was_below=True).below)
        self.assertEqual(self.wp(5.5, 5.5, was_below=True).total, 0.0)
        self.assertEqual(self.wp(5.3, 5.3, was_below=False).total, 0.0)

    def test_trend(self):
        self.assertEqual(self.wp(10, 5).trend_k, 1.0)      # genau 5 °C kälter
        self.assertEqual(self.wp(10, 6).trend_k, 0.0)
        self.assertEqual(self.wp(10, 15).trend_k, -1.0)    # 5 °C wärmer
        self.assertEqual(self.wp(10, 14.5).trend_k, 0.0)
        self.assertEqual(self.wp(10, 3).delta, -7)
        # Schwelle und Trend addieren sich, Wärmer kann unter null gehen
        self.assertEqual(self.wp(4, -2).total, 2.0)
        self.assertEqual(self.wp(8, 14).total, -1.0)

    def test_trend_eigene_werte(self):
        r = self.wp(10, 7, cold_c=3, cold_k=1.5, warm_c=2, warm_k=0.5)
        self.assertEqual(r.trend_k, 1.5)
        self.assertEqual(self.wp(10, 12, cold_c=3, warm_c=2, warm_k=0.5).trend_k, -0.5)

    def test_pauschal(self):
        r = self.wp(3, 3, manual_k=0.5)
        self.assertEqual((r.total, r.manual_k), (1.5, 0.5))
        self.assertEqual(self.wp(12, 12, manual_k=-1.5).total, -1.5)
        self.assertEqual(self.wp(12, 12).manual_k, 0.0)

    def test_niedrigtarif(self):
        r = self.wp(3, 3, low=True)
        self.assertEqual((r.total, r.threshold_k, r.boost_k), (3.0, 1.0, 2.0))

    def test_ohne_daten(self):
        self.assertEqual(self.wp(None, None).total, 0.0)
        self.assertEqual(self.wp(None, None, was_below=True).total, 1.0)
        self.assertIsNone(self.wp(3, None).delta)
        self.assertEqual(self.wp(3, None).total, 1.0)

    def test_forecast_at(self):
        fc = [(dt(h), float(h)) for h in range(0, 24, 3)]
        gap = timedelta(minutes=90)
        self.assertEqual(planner.forecast_at(fc, dt(7), gap), 6.0)
        self.assertEqual(planner.forecast_at(fc, dt(8), gap), 9.0)
        self.assertIsNone(planner.forecast_at(fc, dt(23, tag=3), gap))
        self.assertIsNone(planner.forecast_at([], dt(8), gap))

    def test_parse_model(self):
        self.assertEqual(planner.parse_model("35, 70, 5.5, 6"), MODELL)
        with self.assertRaises(ValueError):
            planner.parse_model("35, 70, 5.5")
        with self.assertRaises(ValueError):
            planner.parse_model("35, 70, x, 6")


class TestSgReady(unittest.TestCase):
    def test_niedrigtarif_empfehlung(self):
        for ueberschuss in (False, True):
            for sperre in (False, True):
                with self.subTest(ueberschuss=ueberschuss, sperre=sperre):
                    self.assertEqual(planner.sg_ready_state(planner.LOW, ueberschuss, sperre), 3)

    def test_pv_ueberschuss(self):
        self.assertEqual(planner.sg_ready_state(planner.NORMAL, True, False), 3)
        self.assertEqual(planner.sg_ready_state(planner.NORMAL, False, False), 0)
        # Im Hochtarif keine Empfehlung, auch nicht bei Überschuss
        self.assertEqual(planner.sg_ready_state(planner.HIGH, True, False), 0)

    def test_sperre_im_hochtarif(self):
        self.assertEqual(planner.sg_ready_state(planner.HIGH, False, True), 1)
        self.assertEqual(planner.sg_ready_state(planner.HIGH, True, True), 1)
        self.assertEqual(planner.sg_ready_state(planner.HIGH, False, False), 0)
        self.assertEqual(planner.sg_ready_state(planner.NORMAL, False, True), 0)


class TestZielladung(unittest.TestCase):
    def setUp(self):
        self.w = planner.parse_tariff(OCTOPUS)

    def plan(self, now, bulk, top=0.0, power=11.0, top_power=11.0, puffer=15):
        return planner.ev_plan(
            now, dt(5, 30, 3), bulk, top, power, top_power, self.w, 0.27, timedelta(minutes=puffer)
        )

    def test_next_deadline(self):
        self.assertEqual(planner.next_deadline(dt(22), time(5, 30)), dt(5, 30, 3))
        self.assertEqual(planner.next_deadline(dt(4, tag=3), time(5, 30)), dt(5, 30, 3))
        self.assertEqual(planner.next_deadline(dt(5, 30, 3), time(5, 30)), dt(5, 30, 4))

    def test_ohne_zielzeit(self):
        p = planner.ev_plan_open(10.0, True, None)
        self.assertTrue(p.charge_now)
        p = planner.ev_plan_open(10.0, False, dt(2, tag=3))
        self.assertFalse(p.charge_now)
        self.assertEqual(p.start, dt(2, tag=3))
        self.assertEqual(p.reason, "wartet auf Niedrigtarif")
        p = planner.ev_plan_open(0.0, True, None)
        self.assertFalse(p.charge_now)
        self.assertEqual(p.reason, "Ziel erreicht")

    def test_spaet_im_niedrigtarif(self):
        p = self.plan(dt(22), 11)
        self.assertFalse(p.charge_now)
        self.assertEqual(p.start, dt(4, 15, 3))
        self.assertIsNone(p.top_start)

    def test_laeuft_wenn_block_erreicht(self):
        self.assertTrue(self.plan(dt(4, 15, 3), 11).charge_now)
        self.assertFalse(self.plan(dt(4, 0, 3), 11).charge_now)

    def test_guenstig_vor_spaet(self):
        # Mittags-Niedrigtarif liegt früher, der Nacht-Niedrigtarif gewinnt
        self.assertEqual(self.plan(dt(11), 11).start, dt(4, 15, 3))
        # Mehr als das Nachtfenster: der Rest in den späten Mittagsstunden
        p = self.plan(dt(11), 11 * 4.25)
        self.assertEqual(p.start, dt(15, 0))

    def test_restladung_vor_zielzeit(self):
        # 90 → 100 %: 7 kWh bei 7 kW = 1 h vor 05:30, Hauptladung 2 h davor
        p = self.plan(dt(1, tag=3), 20, top=7, power=10, top_power=7, puffer=0)
        self.assertFalse(p.charge_now)
        self.assertEqual(p.top_start, dt(4, 30, 3))
        self.assertEqual(p.start, dt(2, 30, 3))
        self.assertTrue(self.plan(dt(4, 30, 3), 0, top=7, top_power=7, puffer=0).charge_now)

    def test_zeit_knapp(self):
        p = self.plan(dt(4, tag=3), 30)
        self.assertTrue(p.charge_now)
        # Der angebrochene Block zählt nur anteilig
        self.assertTrue(self.plan(dt(4, 20, 3), 11).charge_now)

    def test_endet_vor_niedrigtarif_ende(self):
        # Zielzeit 08:00, 1 h Ladung: nach dem Nachtfenster die spätesten Normalblöcke
        def plan(now, bulk, vorlauf=3):
            return planner.ev_plan(
                now, dt(8, 0, 3), bulk, 0.0, 11.0, 11.0, self.w, 0.27, timedelta(0), timedelta(minutes=vorlauf)
            )

        self.assertTrue(plan(dt(5, 56, 3), 11).charge_now)
        p = plan(dt(5, 58, 3), 11)
        self.assertFalse(p.charge_now)
        self.assertEqual(p.reason, "Niedrigtarif endet gleich")
        self.assertEqual(p.start, dt(7, 0, 3))
        self.assertTrue(plan(dt(5, 58, 3), 11, vorlauf=0).charge_now)
        # Ist auch der Block nach dem Fenster geplant, lädt sie durch
        self.assertTrue(plan(dt(5, 58, 3), 21).charge_now)

    def test_ziel_erreicht(self):
        p = self.plan(dt(22), 0)
        self.assertFalse(p.charge_now)
        self.assertEqual(p.reason, "Ziel erreicht")



class TestAutoZuordnung(unittest.TestCase):
    VORGABE = {"garage": "EL6", "carport": "Ioniq"}

    def test_eine_wallbox_ioniq_kabel_steckt(self):
        z = planner.assign_cars(["garage"], {"EL6": None, "Ioniq": True}, self.VORGABE)
        self.assertEqual(z, {"garage": "Ioniq"})

    def test_eine_wallbox_ioniq_kabel_steckt_nicht(self):
        z = planner.assign_cars(["carport"], {"EL6": None, "Ioniq": False}, self.VORGABE)
        self.assertEqual(z, {"carport": "EL6"})

    def test_eine_wallbox_ioniq_unbekannt(self):
        z = planner.assign_cars(["carport"], {"EL6": None, "Ioniq": None}, self.VORGABE)
        self.assertEqual(z, {"carport": "Ioniq"})

    def test_zwei_wallboxen_nach_vorgabe(self):
        z = planner.assign_cars(["garage", "carport"], {"EL6": None, "Ioniq": True}, self.VORGABE)
        self.assertEqual(z, {"garage": "EL6", "carport": "Ioniq"})

    def test_zwei_wallboxen_ioniq_nicht_dran(self):
        z = planner.assign_cars(["garage", "carport"], {"EL6": None, "Ioniq": False}, self.VORGABE)
        self.assertEqual(z, {"garage": "EL6", "carport": None})

    def test_jedes_auto_nur_einmal(self):
        z = planner.assign_cars(["garage", "carport"], {"EL6": None}, {"garage": "EL6", "carport": "EL6"})
        self.assertEqual(z, {"garage": "EL6", "carport": None})

    def test_keine_wallbox(self):
        self.assertEqual(planner.assign_cars([], {"EL6": None}, self.VORGABE), {})


class TestPreisStatistik(unittest.TestCase):
    def setUp(self):
        self.w = planner.parse_tariff(OCTOPUS)

    def test_gewichtet_nach_bezug(self):
        rows = [(dt(3), 10.0, 0.0), (dt(10), 5.0, 0.0), (dt(19), 5.0, 0.0)]
        p = planner.price_stats(rows, dt(0), dt(0, tag=3), self.w, 0.27, 0.0)
        self.assertAlmostEqual(p.kwh, 20.0)
        self.assertAlmostEqual(p.cost, 10 * 0.18 + 5 * 0.27 + 5 * 0.35)
        self.assertAlmostEqual(p.avg, p.cost / 20)

    def test_nur_ab_start_und_ohne_negative(self):
        rows = [(dt(1), 10.0, 0.0), (dt(3), 4.0, 0.0), (dt(4), -1.0, 0.0)]
        p = planner.price_stats(rows, dt(2), dt(6), self.w, 0.27, 0.0)
        self.assertAlmostEqual(p.kwh, 4.0)

    def test_grundpreis_anteilig(self):
        p = planner.price_stats([(dt(3), 10.0, 0.0)], dt(0), dt(0, tag=3), self.w, 0.27, 30.4375)
        self.assertAlmostEqual(p.base_fee, 1.0)
        self.assertAlmostEqual(p.avg_total, (1.8 + 1.0) / 10)

    def test_verlustaufschlag_nur_auf_akkuanteil(self):
        # 10 kWh im Niedrigtarif, davon 6 kWh in den Akku: 10 % Aufschlag auf 6 kWh
        p = planner.price_stats([(dt(3), 10.0, 6.0)], dt(0), dt(6), self.w, 0.27, 0.0, 10)
        self.assertAlmostEqual(p.cost, 1.8)
        self.assertAlmostEqual(p.battery_kwh, 6.0)
        self.assertAlmostEqual(p.loss_cost, 6 * 0.18 * 0.1)
        self.assertAlmostEqual(p.avg, (1.8 + 0.108) / 10)
        # Der Akkuanteil kann den Netzbezug nicht übersteigen
        p = planner.price_stats([(dt(3), 2.0, 5.0)], dt(0), dt(6), self.w, 0.27, 0.0, 10)
        self.assertAlmostEqual(p.battery_kwh, 2.0)

    def test_grid_to_battery(self):
        # Kein PV: alles, was der Akku lädt, kommt aus dem Netz
        self.assertAlmostEqual(planner.grid_to_battery(5.0, 3.0, 0.0, 2.0), 3.0)
        # PV-Überschuss lädt zuerst
        self.assertAlmostEqual(planner.grid_to_battery(1.0, 3.0, 4.0, 2.0), 1.0)
        self.assertAlmostEqual(planner.grid_to_battery(0.5, 1.0, 4.0, 2.0), 0.0)
        # Höchstens der Netzbezug
        self.assertAlmostEqual(planner.grid_to_battery(2.0, 6.0, 0.0, 1.0), 2.0)

    def test_price_history(self):
        rows = [
            (dt(3), 10.0, 0.0),
            (dt(19), 5.0, 0.0),
            (dt(3, tag=3), 4.0, 4.0),
            (datetime(2026, 12, 1, 3), 2.0, 0.0),
        ]
        tage = planner.price_history(rows, self.w, 0.27, 10, "day")
        self.assertEqual([t for t, _, _ in tage], [dt(0), dt(0, tag=3), datetime(2026, 12, 1)])
        self.assertEqual(tage[0][1], 15.0)
        self.assertAlmostEqual(tage[0][2], (1.8 + 1.75) / 15 * 100, places=2)
        self.assertAlmostEqual(tage[1][2], 18 * 1.1, places=2)
        monate = planner.price_history(rows, self.w, 0.27, 10, "month")
        self.assertEqual([t for t, _, _ in monate], [datetime(2026, 11, 1), datetime(2026, 12, 1)])
        self.assertEqual(monate[0][1], 19.0)
        jahre = planner.price_history(rows, self.w, 0.27, 10, "year")
        self.assertEqual(jahre, [(datetime(2026, 1, 1), 21.0, jahre[0][2])])

    def test_ohne_bezug(self):
        p = planner.price_stats([], dt(0), dt(6), self.w, 0.27, 21.04)
        self.assertIsNone(p.avg)
        self.assertIsNone(p.avg_total)


if __name__ == "__main__":
    unittest.main()
