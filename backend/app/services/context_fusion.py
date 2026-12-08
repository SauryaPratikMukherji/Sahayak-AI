"""Live Context Fusion service integrating Weather, Maps/Facilities, and News feeds.

Uses real APIs when credentials are configured and reachable; otherwise provides
clearly-labeled SIMULATED demonstration feeds so simulated data is never presented as live.
"""

from datetime import datetime, timezone
from math import asin, cos, radians, sin, sqrt
from typing import Dict, List, Optional
from urllib.parse import quote_plus

import httpx

from app.core.config import get_settings
from app.models.schemas import (
    ContextFusionBundle,
    FacilityInfo,
    LocationInfo,
    NewsContextItem,
    WeatherContext,
)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    return round(2 * r * asin(sqrt(a)), 2)


# Clearly labeled reference demonstration hubs for major Indian cities
SIMULATED_CITY_DATA: Dict[str, Dict] = {
    "kolkata": {
        "lat": 22.5726,
        "lon": 88.3639,
        "weather": {
            "condition": "Heavy Monsoon Thunderstorm & Waterlogging Risk",
            "temperature_c": 27.4,
            "rainfall_mm_hr": 68.5,
            "humidity_pct": 94,
            "alert": "ORANGE ALERT (SIMULATED): Severe urban waterlogging risk in low-lying wards.",
        },
        "facilities": [
            {
                "name": "SSKM Hospital (IPGMER) — Demo Reference",
                "facility_type": "Emergency Hospital",
                "address": "244 AJC Bose Road, Bhowanipore, Kolkata",
                "latitude": 22.5393,
                "longitude": 88.3426,
                "status": "operational",
            },
            {
                "name": "Calcutta Medical College Hospital — Demo Reference",
                "facility_type": "Emergency Hospital",
                "address": "88 College Street, Kolkata",
                "latitude": 22.5745,
                "longitude": 88.3627,
                "status": "operational",
            },
            {
                "name": "Kolkata Disaster Relief Hub (Salt Lake) — Demo Reference",
                "facility_type": "Disaster Relief Shelter",
                "address": "Sector III, Salt Lake City, Kolkata",
                "latitude": 22.5697,
                "longitude": 88.4143,
                "status": "operational",
            },
        ],
        "news": [
            {
                "headline": "Simulated Municipal Advisory: Heavy rain causes waterlogging along Central Avenue and College Street",
                "source": "SAHAYAK Demo Civic Feed (SIMULATED)",
                "corroboration_status": "Corroborates flooding reports in Central Kolkata",
            },
            {
                "headline": "Simulated Traffic Bulletin: Slow movement reported near Shyambazar and Park Circus junctions",
                "source": "SAHAYAK Demo Traffic Feed (SIMULATED)",
                "corroboration_status": "Advisory context only",
            },
        ],
        "route_advisory": "SIMULATED ADVISORY: Avoid underpasses and AJC Bose low-lying stretches; verify road passability visually before dispatch.",
    },
    "bengaluru": {
        "lat": 12.9716,
        "lon": 77.5946,
        "weather": {
            "condition": "Heavy Evening Rain & Gusty Winds",
            "temperature_c": 22.8,
            "rainfall_mm_hr": 34.0,
            "humidity_pct": 89,
            "alert": "YELLOW ALERT (SIMULATED): Localized waterlogging near Outer Ring Road & Silk Board.",
        },
        "facilities": [
            {
                "name": "St. John's Medical College Hospital — Demo Reference",
                "facility_type": "Emergency Hospital",
                "address": "Sarjapur Road, Koramangala, Bengaluru",
                "latitude": 12.9296,
                "longitude": 77.6213,
                "status": "operational",
            },
            {
                "name": "Manipal Hospital Old Airport Road — Demo Reference",
                "facility_type": "Emergency Hospital",
                "address": "98 HAL Old Airport Road, Bengaluru",
                "latitude": 12.9592,
                "longitude": 77.6480,
                "status": "operational",
            },
        ],
        "news": [
            {
                "headline": "Simulated Traffic Alert: Severe congestion reported along Outer Ring Road Bellandur stretch",
                "source": "SAHAYAK Demo Traffic Feed (SIMULATED)",
                "corroboration_status": "Corroborates arterial road congestion",
            }
        ],
        "route_advisory": "SIMULATED ADVISORY: Outer Ring Road corridors showing heavy delay; prefer arterial hospital access via Koramangala inner roads.",
    },
    "mumbai": {
        "lat": 19.0760,
        "lon": 72.8777,
        "weather": {
            "condition": "High-Intensity Coastal Rain & High Tide",
            "temperature_c": 26.5,
            "rainfall_mm_hr": 54.0,
            "humidity_pct": 93,
            "alert": "ORANGE ALERT (SIMULATED): High tide + intense rain advisory in low-lying suburbs.",
        },
        "facilities": [
            {
                "name": "KEM Hospital — Demo Reference",
                "facility_type": "Emergency Hospital",
                "address": "Acharya Donde Marg, Parel, Mumbai",
                "latitude": 19.0022,
                "longitude": 72.8417,
                "status": "operational",
            },
            {
                "name": "Lilavati Hospital — Demo Reference",
                "facility_type": "Emergency Hospital",
                "address": "A-791 Bandra Reclamation, Mumbai",
                "latitude": 19.0510,
                "longitude": 72.8290,
                "status": "operational",
            },
        ],
        "news": [
            {
                "headline": "Simulated Civic Notice: Water accumulation reported near Hindmata and Sion subways",
                "source": "SAHAYAK Demo Civic Feed (SIMULATED)",
                "corroboration_status": "Corroborates flood-prone transit disruption",
            }
        ],
        "route_advisory": "SIMULATED ADVISORY: Avoid Hindmata and Andheri subways during peak rainfall.",
    },
    "delhi": {
        "lat": 28.6139,
        "lon": 77.2090,
        "weather": {
            "condition": "Hazy / Moderate Air Quality & Traffic Bottleneck",
            "temperature_c": 29.2,
            "rainfall_mm_hr": 0.0,
            "humidity_pct": 52,
            "alert": None,
        },
        "facilities": [
            {
                "name": "AIIMS Trauma Centre — Demo Reference",
                "facility_type": "Trauma & Emergency Hospital",
                "address": "Ansari Nagar East, New Delhi",
                "latitude": 28.5672,
                "longitude": 77.2100,
                "status": "operational",
            },
            {
                "name": "Safdarjung Hospital — Demo Reference",
                "facility_type": "Emergency Hospital",
                "address": "Ring Road, New Delhi",
                "latitude": 28.5686,
                "longitude": 77.2066,
                "status": "operational",
            },
        ],
        "news": [
            {
                "headline": "Simulated Traffic Update: Heavy congestion reported near Dhaula Kuan and Ring Road",
                "source": "SAHAYAK Demo Traffic Feed (SIMULATED)",
                "corroboration_status": "Corroborates arterial congestion",
            }
        ],
        "route_advisory": "SIMULATED ADVISORY: Ring Road junctions experiencing delays; confirm corridor clearance.",
    },
}


def _infer_city_key(location: LocationInfo, text: str) -> str:
    combined = f"{location.city or ''} {location.address or ''} {text}".lower()
    if any(k in combined for k in ("kolkata", "calcutta", "howrah", "salt lake", "college street", "bengal", "কলকাতা")):
        return "kolkata"
    if any(k in combined for k in ("bengaluru", "bangalore", "koramangala", "bellandur", "silk board", "whitefield")):
        return "bengaluru"
    if any(k in combined for k in ("mumbai", "bandra", "parel", "andheri", "sion", "dadar")):
        return "mumbai"
    if any(k in combined for k in ("delhi", "ncr", "noida", "gurgaon", "aiims")):
        return "delhi"
    return "kolkata"


async def _fetch_live_weather(lat: float, lon: float, city: str) -> Optional[WeatherContext]:
    settings = get_settings()
    if not settings.openweather_api_key:
        return None
    try:
        async with httpx.AsyncClient(timeout=4.0) as client:
            resp = await client.get(
                "https://api.openweathermap.org/data/2.5/weather",
                params={"lat": lat, "lon": lon, "appid": settings.openweather_api_key, "units": "metric"},
            )
            if resp.status_code != 200:
                return None
            data = resp.json()
            rain_1h = data.get("rain", {}).get("1h", 0.0)
            weather_desc = (data.get("weather") or [{}])[0].get("description", "Clear").title()
            return WeatherContext(
                city=data.get("name") or city,
                condition=weather_desc,
                temperature_c=data.get("main", {}).get("temp"),
                rainfall_mm_hr=rain_1h,
                humidity_pct=data.get("main", {}).get("humidity"),
                alert="Heavy rainfall detected" if rain_1h and rain_1h >= 25 else None,
                source="OpenWeatherMap Live API",
                is_simulated=False,
                timestamp=_utc_now_iso(),
            )
    except Exception:
        return None


async def _fetch_live_news(query_city: str, incident_keywords: Optional[List[str]] = None) -> Optional[List[NewsContextItem]]:
    settings = get_settings()
    if not settings.news_api_key:
        return None
    topic_terms = incident_keywords or ["flood", "waterlogging", "heavy rain", "accident", "traffic jam", "emergency", "hospital"]
    try:
        async with httpx.AsyncClient(timeout=4.0) as client:
            resp = await client.get(
                "https://newsapi.org/v2/everything",
                params={
                    "q": f'"{query_city}" AND (flood OR waterlogging OR "heavy rain" OR accident OR ambulance OR hospital OR landslide OR cyclone)',
                    "searchIn": "title,description",
                    "language": "en",
                    "sortBy": "publishedAt",
                    "pageSize": 8,
                    "apiKey": settings.news_api_key,
                },
            )
            if resp.status_code != 200:
                return None
            articles = resp.json().get("articles", [])
            city_lower = query_city.lower()
            relevant: List[NewsContextItem] = []
            for a in articles:
                title = (a.get("title") or "").strip()
                desc = (a.get("description") or "").strip()
                blob = f"{title} {desc}".lower()
                # Must explicitly mention the target city and an emergency/weather/traffic keyword (exclude sports/entertainment noise)
                has_city = city_lower in blob
                has_topic = any(k in blob for k in topic_terms)
                is_noise = any(n in blob for n in ("racing", "championship", "cricket", "ipl", "bollywood", "box office", "match", "tournament"))
                if has_city and has_topic and not is_noise:
                    relevant.append(
                        NewsContextItem(
                            headline=title or "Untitled report",
                            source=(a.get("source") or {}).get("name", "NewsAPI"),
                            published_at=a.get("publishedAt") or _utc_now_iso(),
                            corroboration_status="Matches city and emergency topic",
                            is_simulated=False,
                        )
                    )
                if len(relevant) >= 3:
                    break
            return relevant
    except Exception:
        return None


async def geocode_location_if_needed(location: LocationInfo) -> LocationInfo:
    """Resolve missing GPS coordinates from an address/city using Google Geocoding API when configured."""
    settings = get_settings()
    if location.latitude is not None and location.longitude is not None:
        return location
    query = ", ".join(p for p in [location.address, location.city] if p)
    if not query or not settings.google_maps_api_key:
        return location
    try:
        async with httpx.AsyncClient(timeout=4.0) as client:
            resp = await client.get(
                "https://maps.googleapis.com/maps/api/geocode/json",
                params={"address": query, "region": "in", "key": settings.google_maps_api_key},
            )
            if resp.status_code != 200:
                return location
            data = resp.json()
            results = data.get("results") or []
            if data.get("status") != "OK" or not results:
                return location
            top = results[0]
            geom = (top.get("geometry") or {}).get("location") or {}
            lat = geom.get("lat")
            lon = geom.get("lng")
            if lat is None or lon is None:
                return location
            city_val = location.city
            if not city_val:
                for comp in top.get("address_components") or []:
                    types = comp.get("types") or []
                    if "locality" in types or "administrative_area_level_2" in types:
                        city_val = comp.get("long_name")
                        break
            return LocationInfo(
                address=location.address or top.get("formatted_address"),
                city=city_val,
                latitude=float(lat),
                longitude=float(lon),
            )
    except Exception:
        return location


async def _fetch_live_google_hospitals(
    lat: float, lon: float, blocked_set: set[str]
) -> Optional[List[FacilityInfo]]:
    """Query Google Places API (New, with Legacy fallback) for real nearby hospitals."""
    settings = get_settings()
    if not settings.google_maps_api_key:
        return None

    facilities: List[FacilityInfo] = []
    # 1. Try Google Places API (New)
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(
                "https://places.googleapis.com/v1/places:searchNearby",
                headers={
                    "Content-Type": "application/json",
                    "X-Goog-Api-Key": settings.google_maps_api_key,
                    "X-Goog-FieldMask": "places.displayName,places.formattedAddress,places.location,places.businessStatus",
                },
                json={
                    "includedTypes": ["hospital"],
                    "maxResultCount": 5,
                    "rankPreference": "DISTANCE",
                    "locationRestriction": {
                        "circle": {"center": {"latitude": lat, "longitude": lon}, "radius": 8000.0}
                    },
                },
            )
            if resp.status_code == 200:
                places = resp.json().get("places") or []
                for p in places:
                    loc = p.get("location") or {}
                    plat, plon = loc.get("latitude"), loc.get("longitude")
                    name = (p.get("displayName") or {}).get("text")
                    if not name or plat is None or plon is None:
                        continue
                    is_blocked = any(b in name.lower() for b in blocked_set)
                    status_val = (
                        "inaccessible_simulated"
                        if is_blocked
                        else ("operational" if p.get("businessStatus", "OPERATIONAL") == "OPERATIONAL" else "limited")
                    )
                    nav_dest = f"{plat},{plon}"
                    facilities.append(
                        FacilityInfo(
                            name=name,
                            facility_type="Hospital (Google Places Live)",
                            address=p.get("formattedAddress") or "Address unavailable",
                            latitude=float(plat),
                            longitude=float(plon),
                            distance_km=_haversine_km(lat, lon, float(plat), float(plon)),
                            status=status_val,
                            navigation_url=f"https://www.google.com/maps/dir/?api=1&destination={quote_plus(nav_dest)}",
                            is_simulated=False,
                        )
                    )
                if facilities:
                    return sorted(facilities, key=lambda f: f.distance_km or 9999)
    except Exception:
        pass

    # 2. Fallback to Google Places Legacy Nearby Search
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(
                "https://maps.googleapis.com/maps/api/place/nearbysearch/json",
                params={
                    "location": f"{lat},{lon}",
                    "radius": 8000,
                    "type": "hospital",
                    "key": settings.google_maps_api_key,
                },
            )
            if resp.status_code == 200 and resp.json().get("status") == "OK":
                for p in (resp.json().get("results") or [])[:5]:
                    loc = (p.get("geometry") or {}).get("location") or {}
                    plat, plon = loc.get("lat"), loc.get("lng")
                    name = p.get("name")
                    if not name or plat is None or plon is None:
                        continue
                    is_blocked = any(b in name.lower() for b in blocked_set)
                    nav_dest = f"{plat},{plon}"
                    facilities.append(
                        FacilityInfo(
                            name=name,
                            facility_type="Hospital (Google Places Live)",
                            address=p.get("vicinity") or "Address unavailable",
                            latitude=float(plat),
                            longitude=float(plon),
                            distance_km=_haversine_km(lat, lon, float(plat), float(plon)),
                            status="inaccessible_simulated" if is_blocked else "operational",
                            navigation_url=f"https://www.google.com/maps/dir/?api=1&destination={quote_plus(nav_dest)}",
                            is_simulated=False,
                        )
                    )
                if facilities:
                    return sorted(facilities, key=lambda f: f.distance_km or 9999)
    except Exception:
        pass

    return None


async def gather_context_fusion(
    location: LocationInfo,
    text_context: str = "",
    blocked_facility_names: Optional[List[str]] = None,
    use_live_apis: bool = True,
) -> ContextFusionBundle:
    """Gather weather, nearby facilities, and news context with strict live-vs-simulated attribution."""
    resolved_loc = await geocode_location_if_needed(location) if use_live_apis else location
    city_key = _infer_city_key(resolved_loc, text_context)
    city_pack = SIMULATED_CITY_DATA[city_key]
    ref_lat = resolved_loc.latitude if resolved_loc.latitude is not None else city_pack["lat"]
    ref_lon = resolved_loc.longitude if resolved_loc.longitude is not None else city_pack["lon"]
    city_label = resolved_loc.city or city_key.title()

    live_weather = await _fetch_live_weather(ref_lat, ref_lon, city_label) if use_live_apis else None
    if live_weather:
        weather = live_weather
    else:
        w = city_pack["weather"]
        weather = WeatherContext(
            city=city_label,
            condition=w["condition"],
            temperature_c=w["temperature_c"],
            rainfall_mm_hr=w["rainfall_mm_hr"],
            humidity_pct=w["humidity_pct"],
            alert=w["alert"],
            source="SAHAYAK Demo Weather Feed (SIMULATED)",
            is_simulated=True,
            timestamp=_utc_now_iso(),
        )

    blocked_set = {b.lower() for b in (blocked_facility_names or [])}
    live_hospitals = await _fetch_live_google_hospitals(ref_lat, ref_lon, blocked_set) if use_live_apis else None
    if live_hospitals:
        facilities = live_hospitals
        route_advisory = (
            "Nearby hospitals retrieved live via Google Places API; verify local road passability before dispatch."
        )
    else:
        facilities = []
        for fac in city_pack["facilities"]:
            dist = _haversine_km(ref_lat, ref_lon, fac["latitude"], fac["longitude"])
            is_blocked = any(b in fac["name"].lower() for b in blocked_set)
            nav_dest = f"{fac['latitude']},{fac['longitude']}"
            nav_url = f"https://www.google.com/maps/dir/?api=1&destination={quote_plus(nav_dest)}"
            facilities.append(
                FacilityInfo(
                    name=fac["name"],
                    facility_type=fac["facility_type"],
                    address=fac["address"],
                    latitude=fac["latitude"],
                    longitude=fac["longitude"],
                    distance_km=dist,
                    status="inaccessible_simulated" if is_blocked else fac["status"],
                    navigation_url=nav_url,
                    is_simulated=True,
                )
            )
        route_advisory = city_pack["route_advisory"]

    live_news = await _fetch_live_news(city_label) if use_live_apis else None
    if live_news is not None:
        news = live_news
    else:
        news = [
            NewsContextItem(
                headline=item["headline"],
                source=item["source"],
                published_at=_utc_now_iso(),
                corroboration_status=item["corroboration_status"],
                is_simulated=True,
            )
            for item in city_pack["news"]
        ]

    any_simulated = weather.is_simulated or any(f.is_simulated for f in facilities) or any(n.is_simulated for n in news)

    return ContextFusionBundle(
        weather=weather,
        nearby_facilities=facilities,
        news_reports=news,
        route_advisory=route_advisory,
        is_simulated=any_simulated,
    )
