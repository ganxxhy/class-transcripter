"""Solar altitude and accessible Jornada palette, ported from docs/sky.js."""
from datetime import datetime
import math
import json
from urllib.request import Request, urlopen
from . import weather

CITIES = {
    'Madrid': (40.42, -3.70), 'Barcelona': (41.39, 2.17), 'Zaragoza': (41.65, -0.88),
    'Valencia': (39.47, -0.38), 'Sevilla': (37.39, -5.98), 'Bilbao': (43.26, -2.93),
    'Las Palmas': (28.12, -15.43), 'Lisboa': (38.72, -9.14), 'Londres': (51.51, -0.13),
    'París': (48.86, 2.35), 'Berlín': (52.52, 13.40), 'Roma': (41.90, 12.50),
    'Ciudad de México': (19.43, -99.13), 'Bogotá': (4.71, -74.07), 'Lima': (-12.05, -77.04),
    'Santiago': (-33.45, -70.66), 'Buenos Aires': (-34.60, -58.38), 'Nueva York': (40.71, -74.01),
    'Los Ángeles': (34.05, -118.24), 'Tokio': (35.68, 139.69), 'Sídney': (-33.87, 151.21),
}
ZONES = dict(zip(('Europe/Madrid', 'Atlantic/Canary', 'Europe/Lisbon', 'Europe/London', 'Europe/Paris', 'Europe/Berlin', 'Europe/Rome', 'America/Mexico_City', 'America/Bogota', 'America/Lima', 'America/Santiago', 'America/Argentina/Buenos_Aires', 'America/New_York', 'America/Los_Angeles', 'Asia/Tokyo', 'Australia/Sydney'), ('Madrid', 'Las Palmas', 'Lisboa', 'Londres', 'París', 'Berlín', 'Roma', 'Ciudad de México', 'Bogotá', 'Lima', 'Santiago', 'Buenos Aires', 'Nueva York', 'Los Ángeles', 'Tokio', 'Sídney')))
ZONES.update({'Romance Standard Time': 'Madrid', 'W. Europe Standard Time': 'Berlín', 'GMT Standard Time': 'Londres'})
KEYS = [(-90,'#060B1A','#0B1530','#14223F'),(-14,'#08122A','#11204A','#1D2F5C'),(-7,'#0E1F4A','#25407A','#4A64A0'),(-2.5,'#1E3F7A','#4F6FA8','#E9946A'),(2,'#4F84C8','#E9AE86','#FFD0A6'),(8,'#74AEEB','#BFD7F2','#F8E5CF'),(20,'#8EC5FF','#CFE6FF','#F3F8FF'),(90,'#86C0FF','#CBE4FF','#F3F8FF')]


def decorative_height(altitude, peak):
    """Project a visible arc into the sky, with space for the enlarged disc.

    This is artistic screen geometry, not an altitude measurement. Keep a
    minimum reference height for bodies that only graze the horizon.
    """
    fraction = max(0, min(1, altitude/max(22, peak)))
    return .76 - .58*fraction**.85


def _horizontal(now, latitude, longitude, ra, dec):
    d = now.timestamp() / 86400 - 10957.5
    hour = math.radians(((18.697374558 + 24.06570982441908*d) * 15 + longitude) % 360) - ra
    hour = (hour + math.pi) % (2 * math.pi) - math.pi
    lat = math.radians(latitude)
    altitude = math.degrees(math.asin(max(-1, min(1, math.sin(lat)*math.sin(dec)+math.cos(lat)*math.cos(dec)*math.cos(hour)))))
    # Spread the *visible* arc across the decorative viewport rather than
    # across a full 24-hour rotation. Low winter arcs retain visual presence.
    # The ephemeris, horizon visibility and palette still use true altitude.
    offset = math.sin(lat)*math.sin(dec)
    amplitude = math.cos(lat)*math.cos(dec)
    peak = math.degrees(math.asin(max(-1, min(1, offset+amplitude))))
    if amplitude <= 1e-12 or offset >= amplitude or offset <= -amplitude:
        # Circumpolar and never-rising bodies have no ordinary rise/set pair.
        # A continuous loop avoids jumping across the screen at lower transit.
        progress = math.sin(hour)
    else:
        horizon = math.acos(max(-1, min(1, -offset/amplitude)))
        progress = max(-1, min(1, hour/max(horizon, 1e-12)))
    return {"altitude": round(altitude, 4), "x": .5 + .35*progress,
            "y": decorative_height(altitude, peak)}


def _sun_equatorial(now):
    d = now.timestamp() / 86400 - 10957.5
    g = math.radians(357.529 + .98560028*d)
    q = 280.459 + .98564736*d
    longitude_sun = math.radians(q + 1.915*math.sin(g) + .02*math.sin(2*g))
    obliquity = math.radians(23.439 - 3.6e-7*d)
    dec = math.asin(math.sin(obliquity)*math.sin(longitude_sun))
    ra = math.atan2(math.cos(obliquity)*math.sin(longitude_sun), math.cos(longitude_sun))
    return ra, dec, longitude_sun, obliquity


def solar_altitude(now, latitude, longitude):
    """Use a UTC instant, not civil clock time, so DST is applied exactly once."""
    ra, dec, _, _ = _sun_equatorial(now)
    return _horizontal(now, latitude, longitude, ra, dec)["altitude"]


def celestial_state(now, latitude, longitude):
    """Low-precision lunar ephemeris for decoration, not astronomical use."""
    ra, dec, sun_lon, obliquity = _sun_equatorial(now)
    sun = _horizontal(now, latitude, longitude, ra, dec)
    d = now.timestamp() / 86400 - 10957.5
    mean_lon = math.radians((218.316 + 13.176396*d) % 360)
    anomaly = math.radians((134.963 + 13.064993*d) % 360)
    argument = math.radians((93.272 + 13.229350*d) % 360)
    moon_lon = mean_lon + math.radians(6.289)*math.sin(anomaly)
    moon_lat = math.radians(5.128)*math.sin(argument)
    moon_ra = math.atan2(math.sin(moon_lon)*math.cos(obliquity)-math.tan(moon_lat)*math.sin(obliquity), math.cos(moon_lon))
    moon_dec = math.asin(math.sin(moon_lat)*math.cos(obliquity)+math.cos(moon_lat)*math.sin(obliquity)*math.sin(moon_lon))
    moon = _horizontal(now, latitude, longitude, moon_ra, moon_dec)
    elongation = (moon_lon - sun_lon) % (2*math.pi)
    moon.update(illumination=(1-math.cos(elongation))/2, waxing=elongation < math.pi)
    return {"sun": sun, "moon": moon}


def rgb(value):
    return [int(value[i:i+2],16) for i in (1,3,5)]


def mix(a,b,t):
    return '#' + ''.join(f'{math.floor(x+(y-x)*t+.5):02x}' for x,y in zip(rgb(a),rgb(b)))


def luminance(channels):
    return sum((s/12.92 if s <= .04045 else ((s+.055)/1.055)**2.4)*w for s,w in zip((v/255 for v in channels),(.2126,.7152,.0722)))


def palette(altitude):
    i = 0
    while i < len(KEYS)-2 and altitude > KEYS[i+1][0]:
        i += 1
    a,b = KEYS[i:i+2]
    t = max(0,min(1,(altitude-a[0])/(b[0]-a[0])))
    stops = [mix(x,y,t) for x,y in zip(a[1:],b[1:])]
    options = []
    for dark, ink, mute, target in [(False,'#0D2340','#3F5068','#FFFFFF'),(True,'#F2F5FA','#DCE6F4','#000000')]:
        foreground = luminance(rgb(mute))
        for step in range(101):
            adjusted = [mix(c,target,step/100) for c in stops]
            channels = list(zip(*(rgb(c) for c in adjusted)))
            background = luminance([(max if dark else min)(c) for c in channels])
            ratio = (max(background,foreground)+.05)/(min(background,foreground)+.05)
            if ratio >= 4.6 and (background < foreground if dark else background > foreground):
                options.append((step,dark,ink,mute,adjusted))
                break
    _,dark,ink,mute,stops = min(options,key=lambda o:o[0])
    return {'top':stops[0], 'middle':stops[1], 'bottom':stops[2], 'dark':dark, 'ink':ink, 'muted':mute,
            'stars':max(0,min(1,(-altitude-4)/10))}


def validate_ip_location(payload):
    """Keep only approximate coordinates and a city label, never the IP address."""
    if not isinstance(payload, dict) or payload.get("error"):
        raise ValueError("El servicio no pudo determinar la ubicación.")
    try:
        lat, lon = float(payload["latitude"]), float(payload["longitude"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("No se recibieron coordenadas válidas.") from exc
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("No se recibieron coordenadas válidas.")
    city = str(payload.get("city") or payload.get("country_name") or "Ubicación aproximada").strip()[:100]
    return {"latitude": round(lat, 2), "longitude": round(lon, 2), "city": city}


def lookup_ip_location():
    """One opt-in HTTPS lookup; no profile, account, or recording data is sent."""
    request = Request("https://ipapi.co/json/", headers={"Accept": "application/json", "User-Agent": "Estudio-Jornada/1.0"})
    try:
        with urlopen(request, timeout=5) as response:
            payload = json.loads(response.read(65536))
        return validate_ip_location(payload)
    except (OSError, ValueError) as exc:
        raise RuntimeError("No se pudo determinar la ubicación por IP. Puedes elegir una ciudad manualmente.") from exc


def sky_state(now=None, city='auto', zone='', ip_location=None, weather_mode='procedural'):
    now = now or datetime.now().astimezone()
    if now.tzinfo is None:
        now = now.astimezone()
    selected = city if city in CITIES or city == 'ip' else 'auto'
    place = selected if selected in CITIES else ZONES.get(zone, '')
    if not place:
        place = ZONES.get(getattr(now.tzinfo,'key',''), '')
    if place:
        lat,lon = CITIES[place]
    else:
        lat,lon = 40, now.utcoffset().total_seconds()/240
        place = 'Tu zona horaria (aprox.)'
    if selected == 'ip':
        try:
            location = validate_ip_location(ip_location)
        except ValueError:
            selected = 'auto'
        else:
            lat, lon = location['latitude'], location['longitude']
            place = location['city'] + ' (IP aprox.)'
    celestial = celestial_state(now, lat, lon)
    alt = celestial['sun']['altitude']
    phase = 'Noche' if alt < -12 else ('Amanecer' if now.hour < 12 else 'Anochecer') if alt < -1 else ('Mañana temprana' if now.hour < 12 else 'Atardecer') if alt < 8 else 'Día'
    return {**palette(alt), 'altitude':round(alt,2),'phase':phase,'place':place,'city':selected,
            'celestial': celestial, 'weather': weather.simulated(now, weather_mode),
            'weatherSamples': weather.preview_samples(),
            'cities':[{'label':'Automática según zona horaria','value':'auto'}]+([{'label':'Ubicación por IP guardada','value':'ip'}] if selected == 'ip' else [])+[{'label':c,'value':c} for c in CITIES]}
