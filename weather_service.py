# -*- coding: utf-8 -*-
"""
KrishiMitra AI - Weather Service & Agricultural Decision Advisory
Connects to OpenWeatherMap API using WEATHER_API_KEY environment variable.
Generates evidence-based operational farm advisories (spraying, irrigation, disease risks).
"""

import os
import requests
from flask import current_app

class WeatherService:
    @staticmethod
    def get_weather_data(city_name="Pune"):
        api_key = os.getenv("WEATHER_API_KEY") or (current_app.config.get("WEATHER_API_KEY") if current_app else "")
        
        # If OpenWeatherMap key is absent/placeholder, use live Open-Meteo API (no key required)
        if not api_key or api_key == "your_openweather_api_key_here":
            live_open_meteo = WeatherService._get_open_meteo_weather(city_name)
            if live_open_meteo:
                return live_open_meteo
            return {
                "configured": False,
                "error": "Weather API unavailable. Showing fallback advisory.",
                "demo_mode": True,
                "city": city_name,
                "temp": 28.5,
                "feels_like": 29.2,
                "temp_min": 22.0,
                "temp_max": 31.0,
                "humidity": 65,
                "wind_speed": 9.2,
                "condition": "Partly Cloudy",
                "condition_code": "Clouds",
                "icon": "03d",
                "rain_prob": 15,
                "pressure": 1012,
                "advisories": WeatherService._generate_agronomic_advisories(28.5, 65, 9.2, 15, "Partly Cloudy"),
                "forecast": WeatherService._generate_demo_forecast()
            }

        try:
            # 1. Fetch Current Weather
            curr_url = f"https://api.openweathermap.org/data/2.5/weather?q={city_name}&appid={api_key}&units=metric"
            curr_resp = requests.get(curr_url, timeout=8)
            
            if curr_resp.status_code != 200:
                live_om = WeatherService._get_open_meteo_weather(city_name)
                if live_om:
                    return live_om
                return WeatherService._stored_baseline(city_name)

            data = curr_resp.json()
            temp = round(data["main"]["temp"], 1)
            feels_like = round(data["main"]["feels_like"], 1)
            temp_min = round(data["main"]["temp_min"], 1)
            temp_max = round(data["main"]["temp_max"], 1)
            humidity = data["main"]["humidity"]
            wind_speed = round(data["wind"]["speed"] * 3.6, 1)  # convert m/s to km/h
            condition = data["weather"][0]["description"].title()
            condition_code = data["weather"][0]["main"]
            icon = data["weather"][0]["icon"]
            rain_mm = data.get("rain", {}).get("1h", 0) or data.get("rain", {}).get("3h", 0)
            rain_prob = 80 if rain_mm > 0 else (40 if "rain" in condition.lower() or "drizzle" in condition.lower() else 10)

            # 2. Fetch 5-Day Forecast
            forecast_url = f"https://api.openweathermap.org/data/2.5/forecast?q={city_name}&appid={api_key}&units=metric"
            forecast_resp = requests.get(forecast_url, timeout=8)
            forecast_items = []
            if forecast_resp.status_code == 200:
                f_data = forecast_resp.json()
                # Sample 1 forecast per day (around 12:00 PM)
                seen_dates = set()
                for item in f_data.get("list", []):
                    dt_txt = item["dt_txt"]
                    date_part = dt_txt.split(" ")[0]
                    time_part = dt_txt.split(" ")[1]
                    if "12:00:00" in time_part and date_part not in seen_dates:
                        seen_dates.add(date_part)
                        forecast_items.append({
                            "date": date_part,
                            "temp": round(item["main"]["temp"], 1),
                            "humidity": item["main"]["humidity"],
                            "condition": item["weather"][0]["description"].title(),
                            "icon": item["weather"][0]["icon"],
                            "pop": int(item.get("pop", 0) * 100)  # probability of precipitation
                        })
                    if len(forecast_items) >= 5:
                        break

            if not forecast_items:
                forecast_items = WeatherService._generate_demo_forecast()

            return {
                "configured": True,
                "error": None,
                "city": data.get("name", city_name),
                "country": data.get("sys", {}).get("country", "IN"),
                "temp": temp,
                "feels_like": feels_like,
                "temp_min": temp_min,
                "temp_max": temp_max,
                "humidity": humidity,
                "wind_speed": wind_speed,
                "condition": condition,
                "condition_code": condition_code,
                "icon": icon,
                "rain_prob": rain_prob,
                "pressure": data["main"].get("pressure", 1013),
                "advisories": WeatherService._generate_agronomic_advisories(temp, humidity, wind_speed, rain_prob, condition),
                "forecast": forecast_items
            }

        except requests.exceptions.RequestException:
            live_om = WeatherService._get_open_meteo_weather(city_name)
            if live_om:
                return live_om
            return WeatherService._stored_baseline(city_name)

    @staticmethod
    def _stored_baseline(city_name):
        return {
            "configured": False,
            "error": "Live weather provider unavailable. Displaying stored regional baseline.",
            "demo_mode": True,
            "city": city_name,
            "temp": 28.5,
            "feels_like": 29.2,
            "temp_min": 22.0,
            "temp_max": 31.0,
            "humidity": 65,
            "wind_speed": 9.2,
            "condition": "Partly Cloudy",
            "condition_code": "Clouds",
            "icon": "03d",
            "rain_prob": 15,
            "pressure": 1012,
            "advisories": WeatherService._generate_agronomic_advisories(28.5, 65, 9.2, 15, "Partly Cloudy"),
            "forecast": WeatherService._generate_demo_forecast(),
        }

    @staticmethod
    def _generate_agronomic_advisories(temp, humidity, wind_speed, rain_prob, condition):
        """Rule-based agronomic advisory based on meteorological thresholds."""
        advisories = {
            "spraying": {
                "status": "Safe",
                "badge": "success",
                "title": "Spraying Window Open",
                "message": "Wind speed and rainfall risk are low. Ideal window for protective or nutrient foliar spraying."
            },
            "irrigation": {
                "status": "Normal",
                "badge": "info",
                "title": "Regular Drip Irrigation",
                "message": "Soil moisture loss is moderate. Follow regular scheduled morning fertigation."
            },
            "disease_risk": {
                "status": "Low",
                "badge": "success",
                "title": "Low Disease Spread Risk",
                "message": "Current humidity and leaf wetness are unfavorable for rapid fungal spore germination."
            }
        }

        # Spraying evaluation
        if wind_speed > 14:
            advisories["spraying"] = {
                "status": "Unsafe (High Drift)",
                "badge": "danger",
                "title": "Avoid Chemical Spraying",
                "message": f"Wind speed is {wind_speed} km/h (above 14 km/h threshold). Spray drift will cause severe chemical wastage and off-target hazard."
            }
        elif rain_prob > 50 or "rain" in condition.lower():
            advisories["spraying"] = {
                "status": "Unsafe (Rain Expected)",
                "badge": "warning",
                "title": "Delay Chemical Sprays",
                "message": "Rain is likely within the next few hours. Foliar sprays will wash off before systemic absorption."
            }

        # Irrigation evaluation
        if rain_prob > 60 or "rain" in condition.lower():
            advisories["irrigation"] = {
                "status": "Delay Irrigation",
                "badge": "warning",
                "title": "Hold Scheduled Irrigation",
                "message": "Rainfall will provide sufficient root zone moisture. Prevent root asphyxiation and damping-off rot."
            }
        elif temp > 34:
            advisories["irrigation"] = {
                "status": "Increase Frequency",
                "badge": "danger",
                "title": "High Evapotranspiration Alert",
                "message": f"Ambient temperature is {temp}°C. Increase drip watering duration in early mornings to prevent flower blossom drop."
            }

        # Fungal & Pest Risk
        if humidity > 78 and 18 <= temp <= 28:
            advisories["disease_risk"] = {
                "status": "High Fungal Risk",
                "badge": "danger",
                "title": "Late Blight & Bacterial Warning",
                "message": f"High humidity ({humidity}%) and warm weather ({temp}°C) create optimal conditions for blight and leaf mold. Scout underside of leaves."
            }
        elif humidity < 45 and temp > 32:
            advisories["disease_risk"] = {
                "status": "Spider Mite Alert",
                "badge": "warning",
                "title": "Two-Spotted Spider Mite Outbreak Risk",
                "message": "Hot, dry conditions favor rapid mite multiplication. Check for yellow stippling and silk webbing on leaves."
            }

        return advisories

    @staticmethod
    def _generate_demo_forecast():
        from datetime import datetime, timedelta
        forecasts = []
        base = datetime.now()
        conditions = [
            {"cond": "Partly Cloudy", "temp": 29, "hum": 62, "pop": 10, "icon": "02d"},
            {"cond": "Light Rain Showers", "temp": 26, "hum": 78, "pop": 65, "icon": "10d"},
            {"cond": "Sunny & Clear", "temp": 31, "hum": 55, "pop": 5, "icon": "01d"},
            {"cond": "Passing Clouds", "temp": 30, "hum": 58, "pop": 15, "icon": "03d"},
            {"cond": "Clear Sky", "temp": 32, "hum": 50, "pop": 0, "icon": "01d"}
        ]
        for i in range(1, 6):
            day = base + timedelta(days=i)
            c = conditions[i-1]
            forecasts.append({
                "date": day.strftime("%Y-%m-%d"),
                "temp": c["temp"],
                "humidity": c["hum"],
                "condition": c["cond"],
                "icon": c["icon"],
                "pop": c["pop"]
            })
        return forecasts

    @staticmethod
    def _wmo_to_desc(code):
        if code == 0:
            return ("Clear Sky", "Clear", "01d")
        if code in (1, 2):
            return ("Partly Cloudy", "Clouds", "02d")
        if code == 3:
            return ("Overcast Clouds", "Clouds", "03d")
        if code in (45, 48):
            return ("Foggy / Mist", "Mist", "50d")
        if code in (51, 53, 55, 61, 63, 65, 80, 81, 82):
            return ("Rain Showers", "Rain", "10d")
        if code in (95, 96, 99):
            return ("Thunderstorm", "Thunderstorm", "11d")
        return ("Partly Cloudy", "Clouds", "02d")

    @staticmethod
    def _get_open_meteo_weather(city_name):
        """Fetches real-time weather & 5-day forecast via Open-Meteo (free, no API key needed)."""
        try:
            geo_resp = requests.get(
                "https://geocoding-api.open-meteo.com/v1/search",
                params={"name": city_name, "count": 1, "language": "en", "format": "json"},
                timeout=6,
            )
            if geo_resp.status_code != 200:
                return None
            results = geo_resp.json().get("results")
            if not results:
                return None

            place = results[0]
            lat, lon = place["latitude"], place["longitude"]
            resolved_name = place.get("name", city_name)
            country = place.get("country_code", "IN")

            w_resp = requests.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "current": "temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,surface_pressure,wind_speed_10m",
                    "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,relative_humidity_2m_mean",
                    "timezone": "auto",
                    "forecast_days": 6,
                },
                timeout=8,
            )
            if w_resp.status_code != 200:
                return None

            w = w_resp.json()
            curr = w.get("current", {})
            daily = w.get("daily", {})

            temp = round(float(curr.get("temperature_2m", 28.0)), 1)
            feels_like = round(float(curr.get("apparent_temperature", temp)), 1)
            humidity = int(curr.get("relative_humidity_2m", 60))
            wind_speed = round(float(curr.get("wind_speed_10m", 8.0)), 1)
            pressure = int(round(float(curr.get("surface_pressure", 1012))))
            wmo = int(curr.get("weather_code", 1))
            condition, condition_code, icon = WeatherService._wmo_to_desc(wmo)

            t_mins = daily.get("temperature_2m_min", [temp - 4])
            t_maxs = daily.get("temperature_2m_max", [temp + 4])
            pops = daily.get("precipitation_probability_max", [10])
            dates = daily.get("time", [])
            codes = daily.get("weather_code", [])
            hums = daily.get("relative_humidity_2m_mean", [])

            temp_min = round(float(t_mins[0]), 1) if t_mins else round(temp - 4, 1)
            temp_max = round(float(t_maxs[0]), 1) if t_maxs else round(temp + 4, 1)
            rain_prob = int(pops[0]) if pops and pops[0] is not None else 10

            forecast_items = []
            for idx in range(1, min(6, len(dates))):
                d_code = int(codes[idx]) if idx < len(codes) and codes[idx] is not None else 1
                d_cond, _, d_icon = WeatherService._wmo_to_desc(d_code)
                d_max = float(t_maxs[idx]) if idx < len(t_maxs) and t_maxs[idx] is not None else temp
                d_min = float(t_mins[idx]) if idx < len(t_mins) and t_mins[idx] is not None else temp - 4
                d_hum = int(hums[idx]) if idx < len(hums) and hums[idx] is not None else humidity
                d_pop = int(pops[idx]) if idx < len(pops) and pops[idx] is not None else 10
                forecast_items.append({
                    "date": dates[idx],
                    "temp": round((d_max + d_min) / 2.0, 1),
                    "humidity": d_hum,
                    "condition": d_cond,
                    "icon": d_icon,
                    "pop": d_pop,
                })

            return {
                "configured": True,
                "demo_mode": False,
                "error": None,
                "provider": "Open-Meteo Live",
                "city": resolved_name,
                "country": country,
                "temp": temp,
                "feels_like": feels_like,
                "temp_min": temp_min,
                "temp_max": temp_max,
                "humidity": humidity,
                "wind_speed": wind_speed,
                "condition": condition,
                "condition_code": condition_code,
                "icon": icon,
                "rain_prob": rain_prob,
                "pressure": pressure,
                "advisories": WeatherService._generate_agronomic_advisories(
                    temp, humidity, wind_speed, rain_prob, condition
                ),
                "forecast": forecast_items or WeatherService._generate_demo_forecast(),
            }
        except Exception:
            return None
