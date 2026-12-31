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
SHARDS = 6                   # pocet sucasnych casti zberu (musi sediet s matrix v report.yml)
SLEEP = 4.0                  # pauza medzi dotazmi (s)
JITTER = 2.0                 # nahodna pridavna pauza (s)
CAPTCHA_WAIT = 120           # cakanie po captche v priebehu zberu (s), nasobi sa poctom pokusu
CAPTCHA_WAIT_START = 15      # cakanie po captche na samom zaciatku (s), potom sa cast hned konci a workflow ju zopakuje na novom serveri
