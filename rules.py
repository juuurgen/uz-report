# Stavy segmentu: "" = volne miesta aj mimo 1. triedy, "1" = zostala len 1. trieda, "obs" = obsadene
# Kluc: (Lviv, Ternopil, Kyjev) -> (pasmo, dodatok)  dodatok: "" | "KH" (Chmelnyckyj-Kyjev) | "TE" (Ternopil-Kyjev)
FIRST_CLASS = ["C1"]
KEY_STATIONS = ["Lviv", "Ternopil", "Kyiv-Pasazhyrskyi"]

LEVELS = {
    "N": "N: nevybráno",
    "2": "2: normál",
    "3": "3: stred",
    "4": "4: špička",
    "5": "5: superšpička",
    "Z": "Z: zákaz predaja",
    "?": "?: bez dát",
}

BAN = {
    "fwd": {"KH": "zakázať Chmelnyckyj až Kyjev", "TE": "zakázať Ternopil až Kyjev"},
    "rev": {"KH": "zakázať Kyjev až Chmelnyckyj", "TE": "zakázať Kyjev až Ternopil"},
}

O = "obs"
RULES = {
    ("", "", ""): ("N", ""),
    ("", "", "1"): ("N", ""),
    ("", "", O): ("N", "KH"),
    ("", "1", ""): ("N", ""),
    ("", "1", "1"): ("N", ""),
    ("", "1", O): ("N", "KH"),
    ("", O, ""): ("N", ""),
    ("", O, "1"): ("N", ""),
    ("", O, O): ("N", "TE"),
    ("1", "", ""): ("2", ""),
    ("1", "", "1"): ("2", ""),
    ("1", "", O): ("2", "KH"),
    ("1", "1", ""): ("4", ""),
    ("1", "1", "1"): ("4", ""),
    ("1", "1", O): ("4", "KH"),
    ("1", O, ""): ("4", ""),
    ("1", O, "1"): ("4", ""),
    ("1", O, O): ("4", "TE"),
    (O, "", ""): ("2", ""),
    (O, "", "1"): ("2", ""),
    (O, "", O): ("2", "KH"),
    (O, "1", ""): ("4", ""),
    (O, "1", "1"): ("4", ""),
    (O, "1", O): ("4", "KH"),
    (O, O, ""): ("3", ""),
    (O, O, "1"): ("5", ""),
    (O, O, O): ("Z", ""),
}
