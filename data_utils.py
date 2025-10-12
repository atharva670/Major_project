import requests
import base64
from datetime import datetime
from meteostat import Point, Hourly
import pandas as pd
import random
import math
import os
from PIL import Image, ImageChops, ImageEnhance
from io import BytesIO

# ---------------- API KEYS ----------------
MAPBOX_API_KEY = "pk.eyJ1IjoiYXRoYXJ2YS0xMjM0IiwiYSI6ImNtZjlpem0wejE4MHcyaXM5bXN1dTM2cWEifQ.uFwjr0XgUmIaT0YSdSbsvg"
OPENWEATHER_API_KEY = "aaea760beed42cab1a92f39e617b73bc"
OPENCAGE_API_KEY = "e0d6aa427bd04eda8bbc2fc24c8ca55c"

# ---------------- Load Local Data ----------------
LAND_DATA_PATH = r"C:/sat_img_change2/data.csv"  # Update with your path
land_df = pd.read_csv(LAND_DATA_PATH)
land_df.set_index("State", inplace=True)

# ---------------- Helper Functions ----------------

def clean_value(val, default=0.0):
    try:
        if val is None or (isinstance(val, float) and (math.isnan(val) or math.isinf(val))):
            return default
        return float(val)
    except:
        return default

def clean_dict_values(d):
    for k, v in d.items():
        if isinstance(v, dict) and "value" in v:
            v["value"] = clean_value(v["value"])
        elif isinstance(v, dict):
            clean_dict_values(v)
    return d

# ---------------- Coordinates ----------------

def get_coordinates(city):
    """Get latitude and longitude for a city"""
    try:
        url = f"https://api.opencagedata.com/geocode/v1/json?q={city}&key={OPENCAGE_API_KEY}"
        response = requests.get(url, timeout=5)
        response.raise_for_status()
        data = response.json()
        if data.get('results'):
            lat = clean_value(data['results'][0]['geometry']['lat'])
            lon = clean_value(data['results'][0]['geometry']['lng'])
            return lat, lon, "real"
    except:
        pass
    return 19.0760, 72.8777, "random/fallback"

# ---------------- Satellite Images ----------------

def fetch_satellite_data(lat, lon, simulate_change=False, change_factor=1.1):
    """
    Fetch satellite image from Mapbox.
    simulate_change=True will adjust brightness to reflect parameter changes.
    change_factor >1 = brighter, <1 = darker
    """
    try:
        zoom = 10
        width, height = 400, 400
        marker = f"pin-s+ff0000({lon},{lat})"
        url = (
            f"https://api.mapbox.com/styles/v1/mapbox/satellite-v9/static/"
            f"{marker}/{lon},{lat},{zoom},0/{width}x{height}?access_token={MAPBOX_API_KEY}"
        )
        response = requests.get(url, timeout=10)
        if response.status_code == 200:
            img = Image.open(BytesIO(response.content)).convert("RGB")

            if simulate_change:
                enhancer = ImageEnhance.Brightness(img)
                img = enhancer.enhance(change_factor)

            buffered = BytesIO()
            img.save(buffered, format="PNG")
            img_base64 = base64.b64encode(buffered.getvalue()).decode("utf-8")
            return f"data:image/png;base64,{img_base64}"
    except Exception as e:
        print("Error fetching satellite data:", e)
    return ""

# ---------------- Pixel Change Overlay ----------------

def generate_pixel_change_overlay(image1_b64, image2_b64):
    """Generate visual overlay showing pixel differences"""
    try:
        img1_data = base64.b64decode(image1_b64.split(",")[1])
        img2_data = base64.b64decode(image2_b64.split(",")[1])

        img1 = Image.open(BytesIO(img1_data)).convert("RGB")
        img2 = Image.open(BytesIO(img2_data)).convert("RGB")

        diff = ImageChops.difference(img1, img2)
        enhancer = ImageEnhance.Brightness(diff)
        diff = enhancer.enhance(5)  # Make differences more visible

        # Colorize differences in red
        red_overlay = Image.new("RGB", diff.size, (255,0,0))
        mask = diff.convert("L")
        diff_colored = Image.composite(red_overlay, img2, mask)

        buffered = BytesIO()
        diff_colored.save(buffered, format="PNG")
        overlay_b64 = base64.b64encode(buffered.getvalue()).decode("utf-8")
        return f"data:image/png;base64,{overlay_b64}"
    except Exception as e:
        print("Error generating pixel overlay:", e)
        return ""

# ---------------- Weather ----------------

def fetch_realtime_weather(lat, lon):
    try:
        url = f"http://api.openweathermap.org/data/2.5/weather?lat={lat}&lon={lon}&units=metric&appid={OPENWEATHER_API_KEY}"
        res = requests.get(url, timeout=5).json()
        return clean_dict_values({
            "temperature": {"value": res.get("main", {}).get("temp",0), "source":"real"},
            "humidity": {"value": res.get("main", {}).get("humidity",0), "source":"real"},
            "air_pressure": {"value": res.get("main", {}).get("pressure",0), "source":"real"},
            "moisture": {"value": res.get("rain", {}).get("1h",0), "source":"real"}
        })
    except:
        return clean_dict_values({
            "temperature": {"value": random.uniform(10,40), "source":"random/fallback"},
            "humidity": {"value": random.uniform(20,90), "source":"random/fallback"},
            "air_pressure": {"value": random.uniform(950,1050), "source":"random/fallback"},
            "moisture": {"value": random.uniform(0,10), "source":"random/fallback"}
        })

def fetch_historical_weather(lat, lon, datetime_str):
    try:
        dt = datetime.fromisoformat(datetime_str)
        loc = Point(lat, lon)
        df = Hourly(loc, dt, dt).fetch()
        if df.empty:
            raise ValueError("No historical data")
        row = df.iloc[0]
        return clean_dict_values({
            "temperature": {"value": row.get("temp",0), "source":"real"},
            "humidity": {"value": row.get("rhum",0), "source":"real"},
            "air_pressure": {"value": row.get("pres",0), "source":"real"},
            "moisture": {"value": row.get("prcp",0), "source":"real"}
        })
    except:
        return clean_dict_values({
            "temperature": {"value": random.uniform(10,40), "source":"random/fallback"},
            "humidity": {"value": random.uniform(20,90), "source":"random/fallback"},
            "air_pressure": {"value": random.uniform(950,1050), "source":"random/fallback"},
            "moisture": {"value": random.uniform(0,10), "source":"random/fallback"}
        })

def fetch_weather(lat, lon, datetime_str):
    today = datetime.now().date()
    if datetime.fromisoformat(datetime_str).date() == today:
        return fetch_realtime_weather(lat, lon)
    return fetch_historical_weather(lat, lon, datetime_str)

# ---------------- World Bank & Land Data ----------------

def fetch_world_bank_data(state_name=None, country="IN"):
    indicators = {
        'NY.GDP.MKTP.CD':'GDP',
        'FP.CPI.TOTL.ZG':'Inflation',
        'SL.UEM.TOTL.ZS':'Unemployment',
        'NV.IND.MANF.ZS':'IndustryPctGDP',
        'SP.POP.TOTL':'Population'
    }
    all_data = {}
    for code,name in indicators.items():
        try:
            url = f"http://api.worldbank.org/v2/country/{country}/indicator/{code}?format=json&date=2018:2025"
            res = requests.get(url, timeout=5).json()
            if len(res)>1:
                values = [clean_value(d['value'], None) for d in res[1] if d['value'] is not None]
                all_data[name] = values[-1] if values else 0
        except:
            all_data[name] = 0

    if state_name and state_name in land_df.index:
        all_data['AgriculturePct'] = clean_value(land_df.loc[state_name, "AgriculturePct"])
        all_data['ForestPct'] = clean_value(land_df.loc[state_name, "ForestPct"])
    else:
        all_data['AgriculturePct'] = random.uniform(5,50)
        all_data['ForestPct'] = random.uniform(5,50)

    return all_data

# ---------------- Main Analysis ----------------

def calculate_changes(lat, lon, datetime1, datetime2, state_name=None):
    weather1 = fetch_weather(lat, lon, datetime1)
    weather2 = fetch_weather(lat, lon, datetime2)

    # Random land area change
    weather1["land_area_change"] = {"value":0.0, "source":"random/fallback"}
    weather2["land_area_change"] = {"value": clean_value(random.uniform(-1,1)), "source":"random/fallback"}

    economy_data = fetch_world_bank_data(state_name)
    latest_economy = {k: {"value": clean_value(v), "source":"real"} for k,v in economy_data.items()}

    live_params = {**weather2, "land_area_change": weather2["land_area_change"], **latest_economy}

    return {
        "previous": weather1,
        "after": weather2,
        "economy": [latest_economy],
        "live_params": live_params
    }
