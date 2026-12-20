BASE_URL = "https://app.uz.gov.ua/api"
TRIPS_PATH = "/v3/trips"
PARAM_FROM, PARAM_TO, PARAM_DATE = "station_from_id", "station_to_id", "date"
HEADERS = {"User-Agent": "Mozilla/5.0", "Accept-Language": "uk"}

# poradie = poradie na trase Przemysl -> Kyiv; ID doplni z DevTools
STOPS = {
    "Przemysl": "ID",
    "Lviv": "ID",
    "Ternopil": "ID",
    "Khmelnytskyi": "ID",
    "Vinnytsia": "ID",
    "Koziatyn 1": "ID",
    "Kyiv-Pasazhyrskyi": "ID",
}

FULL_MATRIX = False          # True = vsetky dvojice stanic
TRAIN_NUMBERS = []           # napr. ["705"]; prazdne = vsetky vlaky
CLASSES_SHOWN = ["C1", "C2"] # None = zobraz aj ostatne triedy
DAYS_AHEAD = 31
SLEEP = 1.5
