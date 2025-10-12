from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from utils.data_utils import (
    get_coordinates,
    fetch_satellite_data,
    calculate_changes,
    generate_pixel_change_overlay
)
import folium
import tempfile, os

app = FastAPI()

# -------------------- CORS --------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)

# -------------------- Analysis Endpoint --------------------
@app.post("/analyze")
async def analyze(request: Request):
    try:
        data = await request.json()
        city = data.get("city")
        datetime1 = data.get("datetime1")
        datetime2 = data.get("datetime2")

        if not city or not datetime1 or not datetime2:
            return {"error": "Missing fields"}

        # -------------------- Fetch Coordinates --------------------
        lat, lon, coord_source = get_coordinates(city)

        # -------------------- Satellite Images --------------------
        image1 = fetch_satellite_data(lat, lon, simulate_change=False)  # Before
        image2 = fetch_satellite_data(lat, lon, simulate_change=True)   # After

        # -------------------- Pixel Change Overlay --------------------
        overlay_image = generate_pixel_change_overlay(image1, image2)

        # -------------------- Parameter Changes --------------------
        changes = calculate_changes(lat, lon, datetime1, datetime2, state_name=city)

        # -------------------- Folium Map --------------------
        m = folium.Map(location=[lat, lon], zoom_start=10)
        labels = changes["live_params"]
        offset = 0.001
        for i, (param, val_dict) in enumerate(labels.items()):
            value = val_dict.get("value") if isinstance(val_dict, dict) else val_dict
            coords = [lat + i*offset, lon + i*offset]
            folium.Marker(
                location=coords,
                popup=f"{param}: {value}",
                icon=folium.Icon(color='red', icon='info-sign')
            ).add_to(m)

        tmp_map_file = tempfile.NamedTemporaryFile(delete=False, suffix=".html")
        m.save(tmp_map_file.name)
        map_filename = os.path.basename(tmp_map_file.name)

        # -------------------- Return Response --------------------
        return {
            "image1": image1,
            "image2": image2,
            "overlay_image": overlay_image,
            "changes": changes,
            "live_weather": changes["live_params"],
            "coordinates": {"lat": lat, "lon": lon, "source": coord_source},
            "map_file": map_filename
        }

    except Exception as e:
        return {"error": str(e)}

# -------------------- Serve Folium Map --------------------
@app.get("/map/{map_filename}", response_class=HTMLResponse)
async def serve_map(map_filename: str):
    path = os.path.join(tempfile.gettempdir(), map_filename)
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read())
    return {"error": "Map not found"}
