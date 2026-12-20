BASE_URL = "https://app.uz.gov.ua/api/v4"

# poradie = poradie na trase Przemysl -> Kyiv (ID zo stations?search=)
STATIONS = {
    "Przemysl": 5100096,
    "Lviv": 2218000,
    "Ternopil": 2218300,
    "Khmelnytskyi": 2200300,
    "Vinnytsia": 2200200,
    "Koziatyn 1": 2200302,
    "Kyiv-Pasazhyrskyi": 2200001,
}

FULL_MATRIX = False          # True = vsetky dvojice stanic
TRAIN_NUMBERS = ["706", "715"]  # porovnava sa len ciselna cast; prazdne = vsetky vlaky
CLASSES_SHOWN = None         # None = vsetky triedy; alebo napr. ["C1", "C2"]
DAYS_AHEAD = 31
SLEEP = 1.0                  # pauza medzi dotazmi (s)
JITTER = 1.0                 # nahodna pridavna pauza (s)
CAPTCHA_WAIT = 120           # cakanie po captche (s), nasobi sa poctom pokusu
