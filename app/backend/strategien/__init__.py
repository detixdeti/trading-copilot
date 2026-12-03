STRATEGIEN: dict[str, dict] = {
    "orb": {
        "titel": "Eröffnungs-Ausbruch",
        "zeitraum": "5m",
        "regel": (
            "Einstieg: Erste 5-Min-Kerze, die über dem Hoch (long) oder unter dem Tief (short) "
            "der Eröffnungsspanne (9:00–9:15 Xetra, 9:30–9:45 US) schließt. "
            "Ausstieg: Stop an der Spannenmitte oder zum Sitzungsende."
        ),
    },
    "ausbruch20": {
        "titel": "20-Tage-Ausbruch",
        "zeitraum": "1d",
        "regel": (
            "Einstieg: Tagesschluss über dem Hoch der 20 Vortage (long) bzw. "
            "unter dem Tief der 20 Vortage (short). "
            "Ausstieg: Stop 2×ATR(14) oder nach 5 Handelstagen zum Schluss."
        ),
    },
    "ma_kreuz": {
        "titel": "MA-Kreuzung (20/50)",
        "zeitraum": "1d",
        "regel": (
            "Einstieg: SMA20 kreuzt SMA50 nach oben (long) bzw. nach unten (short). "
            "Ausstieg: Stop 2×ATR(14) oder nach 5 Handelstagen zum Schluss."
        ),
    },
}
