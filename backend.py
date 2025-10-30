
from flask import Flask, request, jsonify
import requests, random, math

app = Flask(__name__)

# ---------------- CONFIG ----------------
GEOAPIFY_KEY = "ecd717b7a44b4050b904f610ee762e8b"

def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def geoapify_geocode(place):
    url = "https://api.geoapify.com/v1/geocode/search"
    params = {"text": f"{place}, India", "apiKey": GEOAPIFY_KEY}
    try:
        res = requests.get(url, params=params, timeout=10)
        res.raise_for_status()
        data = res.json()
        if "results" in data and data["results"]:
            return float(data["results"][0]["lat"]), float(data["results"][0]["lon"])
        elif "features" in data and data["features"]:
            coords = data["features"][0]["geometry"]["coordinates"]
            return float(coords[1]), float(coords[0])
    except Exception as e:
        print("❌ Geocode error:", e)
    return None, None

def geoapify_places(lat, lon, categories, radius=15000, limit=30):
    url = "https://api.geoapify.com/v2/places"
    params = {
        "categories": ",".join(categories),
        "filter": f"circle:{lon},{lat},{radius}",
        "bias": f"proximity:{lon},{lat}",
        "limit": limit,
        "apiKey": GEOAPIFY_KEY
    }
    try:
        res = requests.get(url, params=params, timeout=15)
        res.raise_for_status()
        feats = res.json().get("features", [])
        out = []
        for f in feats:
            p = f.get("properties", {})
            if not p.get("name"): continue
            latp = p.get("lat") or f["geometry"]["coordinates"][1]
            lonp = p.get("lon") or f["geometry"]["coordinates"][0]
            out.append({
                "name": p["name"],
                "address": p.get("formatted",""),
                "map_url": f"https://www.google.com/maps?q={latp},{lonp}"
            })
        return out
    except Exception as e:
        print("⚠️ Geoapify error:", e)
        return []

def wikipedia_fallback(region):
    try:
        url = "https://en.wikipedia.org/w/rest.php/v1/search/title"
        params = {"q": f"Tourist attractions in {region} India", "limit": 10}
        headers = {"User-Agent": "TripPlannerBot/1.0"}
        r = requests.get(url, params=params, headers=headers, timeout=10)
        pages = r.json().get("pages", [])
        return [{"name": p["title"], "address": region} for p in pages]
    except:
        return []

def mood_stays(lat, lon, mood):
    mood = mood.lower().strip()
    cfg = {
        "relaxed": (["accommodation.resort", "accommodation.hotel"], (4000,20000)),
        "adventurous": (["accommodation.hostel","camping"], (800,6000)),
        "cultural": (["accommodation.home_stay","accommodation.guest_house"], (1200,8000)),
        "spiritual": (["religion.place_of_worship","accommodation.lodge"], (400,3000))
    }.get(mood, (["accommodation"], (2000,8000)))

    stays = geoapify_places(lat, lon, cfg[0])
    if not stays: stays = [{"name": f"Default {mood.title()} Stay", "address":"City Center"}]
    for s in stays: s["price_inr"]=random.randint(*cfg[1])
    return stays[:5]

def estimate_cost(days, avg_price):
    food = round(avg_price*0.3)
    travel = random.randint(500,2000)
    return {
        "stay_per_day": avg_price,
        "food_per_day": food,
        "travel_per_day": travel,
        "total_inr": (avg_price+food+travel)*days
    }

@app.route("/plan_trip", methods=["POST"])
def plan_trip():
    d = request.get_json()
    region, days, mood = d.get("region"), int(d.get("days",3)), d.get("mood","relaxed")
    lat, lon = geoapify_geocode(region)
    if not lat: return jsonify({"error":"Could not geocode region"}),400
    attractions = geoapify_places(lat, lon, ["tourism.attraction","leisure.park"]) or wikipedia_fallback(region)
    stays = mood_stays(lat, lon, mood)
    avg = int(sum(s["price_inr"] for s in stays)/len(stays))
    cost = estimate_cost(days, avg)
    return jsonify({
        "region": region, "coordinates":{"lat":lat,"lon":lon},
        "mood": mood, "days": days,
        "stays": stays, "attractions": attractions,
        "estimated_cost": cost
    })

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5050)
