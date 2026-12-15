"""Generate two public, static reading lists. Python 3.11+, no keys or dependencies."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from html import unescape
import json
from pathlib import Path
import random
import re
from urllib.parse import urlencode, urlsplit, quote
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

PROFILES = {
    'science': ('America/Los_Angeles', ['perception', 'complex systems', 'cognition', 'astronomy', 'computation', 'optics']),
    'craft': ('Europe/Rome', ['acoustics', 'oceanography', 'optics', 'metallurgy', 'navigation', 'cartography']),
}
RSS = {'Aeon': 'https://aeon.co/feed.rss', 'Public Domain Review': 'https://publicdomainreview.org/rss.xml'}
MET = 'https://collectionapi.metmuseum.org/public/collection/'
WIKI = 'https://en.wikipedia.org'
NOW = datetime.now(timezone.utc)
UA = 'OpenFieldNotes/1.0 (public reading lists)'


def fetch(url, params=None, raw=False):
    if params:
        url += '?' + urlencode(params)
    with urlopen(Request(url, headers={'User-Agent': UA, 'Accept-Encoding': 'identity'}), timeout=12) as res:
        data = res.read(3_000_001)
        if len(data) > 3_000_000 or not res.url.startswith('https://'):
            raise ValueError('Unexpected response')
    return data if raw else json.loads(data)


def clean(s, length=180):
    text = re.sub(r'<[^>]*>', ' ', unescape(str(s or '')))
    return ' '.join(text.split())[:length].strip()


def https(url):
    try:
        p = urlsplit(url or '')
        if p.scheme == 'https' and p.hostname and not p.username and len(url) <= 650:
            return url
    except ValueError:
        pass
    return ''


def card(title, link, *fields, image=''):
    summary = ' · '.join(dict.fromkeys(clean(x) for x in fields if x))
    return {'title': clean(title, 145), 'url': https(link), 'summary': clean(summary, 300), 'image': https(image)}


def journal(label):
    raw = fetch(RSS[label], raw=True)
    if b'<!DOCTYPE' in raw.upper():
        raise ValueError('Unexpected document type')
    root = ET.fromstring(raw)
    for el in root.iter():
        el.tag = el.tag.rsplit('}', 1)[-1]
    for item in list(root.iter('item')) + list(root.iter('entry')):
        link = item.find('link')
        if link is not None:
            url = link.get('href') or link.text or ''
            if urlsplit(url).hostname not in {urlsplit(RSS[label]).hostname, 'www.' + urlsplit(RSS[label]).hostname}:
                continue
            author = item.findtext('creator') or item.findtext('author/name')
            yield card(item.findtext('title'), url, label, author, item.findtext('category'),
                       (item.findtext('pubDate') or item.findtext('published') or '')[:16])


def calendar(day):
    month = day.strftime('%B').lower()
    base = 'https://nationaldaycalendar.com'
    doc = fetch(f'{base}/{month}/{day.day}', raw=True).decode('utf-8', 'replace')
    for href, name in re.findall(r'<a\b[^>]*href="(/celebrations/[-a-z0-9]+)"[^>]*>([^<>]{3,110})</a>', doc, re.I):
        if href.endswith(f'-{month}-{day.day}'):
            yield card(name, base + href, 'National Day Calendar', day.isoformat())


def museum(term):
    result = fetch('https://api.artic.edu/api/v1/artworks/search', dict(q=term, limit=48,
                   fields='id,title,artist_display,date_display,medium_display,image_id,is_public_domain',
                   **{'query[term][is_public_domain]': 'true'}))
    for obj in result['data']:
        if obj.get('is_public_domain') and obj.get('image_id'):
            yield card(obj.get('title'), 'https://www.artic.edu/artworks/' + str(obj['id']),
                       obj.get('artist_display'), obj.get('date_display'), obj.get('medium_display'),
                       image='https://www.artic.edu/iiif/2/' + obj['image_id'] + '/full/400,/0/default.jpg')


def met(term):
    result = fetch(MET + 'v1.1/search', dict(q=term, hasImages='true', isPublicDomain='true', limit=100))
    ids = result.get('objectIDs') or []
    for key in random.sample(ids, min(len(ids), 6)):
        try:
            obj = fetch(MET + 'v1/objects/' + str(int(key)))
            if obj.get('isPublicDomain') and obj.get('primaryImageSmall'):
                yield card(obj.get('title'), obj.get('objectURL'), obj.get('artistDisplayName'),
                           obj.get('objectDate'), obj.get('medium'), image=obj['primaryImageSmall'])
        except (OSError, ValueError, KeyError):
            continue


def science(term):
    result = fetch('https://api.openalex.org/works', {'search': term, 'per-page': 35,
                   'select': 'title,publication_year,authorships,doi,id'})
    for obj in result['results']:
        authors = ', '.join((a.get('author', {}).get('display_name') or '') for a in obj.get('authorships', [])[:2])
        yield card(obj.get('title'), obj.get('doi') or obj.get('id'), authors, obj.get('publication_year'), term)


def street():
    result = fetch(WIKI + '/w/api.php', dict(action='query', generator='random', grnnamespace=0,
                   grnlimit=16, prop='info|description', inprop='url', format='json'))
    for obj in result['query']['pages'].values():
        yield card(obj.get('title'), obj.get('fullurl'), obj.get('description'), 'Wikipedia')


def history(day):
    result = fetch(WIKI + '/api/rest_v1/feed/onthisday/events/' + day.strftime('%m/%d'))
    for event in result['events']:
        pages = event.get('pages') or []
        if pages:
            obj = pages[0]
            title = obj.get('titles', {}).get('normalized') or obj.get('title')
            yield card(title, obj.get('content_urls', {}).get('desktop', {}).get('page'),
                       day.strftime('%b %d') + ', ' + str(event.get('year')), obj.get('description'), 'Wikipedia')


def books(term):
    result = fetch('https://openlibrary.org/search.json', dict(q=term, limit=35,
                   fields='key,title,author_name,first_publish_year,cover_i'))
    for b in result['docs']:
        cover = 'https://covers.openlibrary.org/b/id/' + str(b['cover_i']) + '-M.jpg' if b.get('cover_i') else ''
        yield card(b.get('title'), 'https://openlibrary.org' + b['key'], (b.get('author_name') or [''])[0],
                   b.get('first_publish_year'), term, image=cover)


def news():
    result = fetch('https://hn.algolia.com/api/v1/search_by_date',
                   dict(tags='story', hitsPerPage=60, numericFilters='points>5'))
    for obj in result['hits']:
        yield card(obj.get('title'), 'https://news.ycombinator.com/item?id=' + str(obj['objectID']),
                   urlsplit(obj.get('url') or '').hostname, obj.get('author'), (obj.get('created_at') or '')[:10])


def jobs(profile):
    tz, topics = PROFILES[profile]
    day = NOW.astimezone(ZoneInfo(tz)).date()
    shift = int(NOW.timestamp() // 21600)
    craft = profile == 'craft'
    art = ['maritime', 'compass', 'engraving', 'watch', 'ship', 'woodcut'] if craft else [
        'architecture', 'forest', 'night', 'etching', 'sea', 'photograph']
    sources = {'Museum': (museum, art[shift % len(art)]), 'Science': (science, topics[shift % len(topics)]),
               'Street': (street,), 'On this day': (history, day)}
    if craft:
        sources.update({'Open Library': (books, random.choice(['shipbuilding', 'horology', 'navigation', 'typography'])),
                        'The Met': (met, random.choice(['clock', 'compass', 'sundial', 'astrolabe', 'lighthouse']))})
    else:
        sources.update({'Calendar': (calendar, day), 'Hacker News': (news,), **{label: (journal, label) for label in RSS}})
    return sources


def select(pools):
    # Round-robin across sources. No single one can dominate, even during outages.
    titles, links, result = set(), set(), []
    for items in pools.values():
        random.shuffle(items)
    for _ in range(20):
        for label in random.sample(list(pools), len(pools)):
            while pools[label]:
                item = pools[label].pop()
                title = item['title'].casefold()
                if not title or not item['url'] or title in titles or item['url'] in links:
                    continue
                titles.add(title)
                links.add(item['url'])
                result.append(dict(item, feed=label))
                if len(result) == 78:
                    return result
                break
    return result


def number(x, low, high):
    v = float(x)
    if not low <= v <= high:
        raise ValueError('Reading out of range')
    return v


def sample(at, value):
    if not -300 <= (NOW - at).total_seconds() <= 12 * 3600:
        raise ValueError('Stale reading')
    return dict(at=at.isoformat(timespec='seconds').replace('+00:00', 'Z'), value=value)


def weather(lat, lon, tz, sea=False):
    params = dict(latitude=lat, longitude=lon, timezone=tz, forecast_days=1)
    if sea:
        url = 'https://marine-api.open-meteo.com/v1/marine'
        params.update(current='wave_height,wave_period,wave_direction,sea_surface_temperature', cell_selection='sea')
    else:
        url = 'https://api.open-meteo.com/v1/forecast'
        params.update(current='temperature_2m,pressure_msl,wind_speed_10m,wind_direction_10m,weather_code',
                      wind_speed_unit='kn', daily='sunrise,sunset')
    r = fetch(url, params)
    m = r['current']
    clock = datetime.fromisoformat(m['time'])
    at = clock.replace(tzinfo=ZoneInfo(tz)).astimezone(timezone.utc)
    if sea:
        value = dict(wave=number(m['wave_height'], 0, 60), period=m.get('wave_period'),
                     dir=m.get('wave_direction'), temp=m.get('sea_surface_temperature'))
    else:
        direction = int(number(m['wind_direction_10m'], 0, 360) / 45 + .5) % 8
        value = dict(pressure=round(number(m['pressure_msl'], 800, 1150)),
                     wind=number(m['wind_speed_10m'], 0, 300), temp=round(number(m['temperature_2m'], -100, 70)),
                     code=m.get('weather_code'), dir=['N','NE','E','SE','S','SW','W','NW'][direction],
                     rise=r['daily']['sunrise'][0], set=r['daily']['sunset'][0])
    return sample(at, value)


def utc_time(s):
    return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)


def water_level():
    r = fetch('https://api.tidesandcurrents.noaa.gov/api/prod/datagetter',
              dict(station=9447130, datum='MLLW', time_zone='gmt', units='metric', format='json',
                   application='OpenFieldNotes', product='water_level', date='recent'))
    rows = [p for p in r['data'] if p.get('v') and p.get('t')]
    last = rows[-1]
    level = number(last['v'], -20, 20)
    delta = level - float(rows[-4]['v']) if len(rows) >= 4 else 0
    trend = 'Steady' if abs(delta) < .01 else 'Rising' if delta > 0 else 'Falling'
    return sample(utc_time(last['t']), dict(level=level, trend=trend))


def planetary():
    rows = fetch('https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json')
    for row in reversed(rows):
        try:
            t, kp = (row['time_tag'], row['Kp']) if isinstance(row, dict) else row[:2]
            return sample(utc_time(t), number(kp, 0, 9))
        except (KeyError, ValueError, TypeError):
            continue
    raise ValueError('No valid Kp')


def observations():
    stations = {
        'science': {'home': (weather, 47.61, -122.34, 'America/Los_Angeles'),
                    'tide': (water_level,), 'kp': (planetary,)},
        'craft': {'home': (weather, 44.3485, 9.1558, 'Europe/Rome'),
                  'north': (weather, 54.1802, 7.8888, 'Europe/Berlin'),
                  'southSea': (weather, 44.3485, 9.1558, 'Europe/Rome', True),
                  'northSea': (weather, 54.1802, 7.8888, 'Europe/Berlin', True)}
    }
    readings = {p: {} for p in stations}
    with ThreadPoolExecutor(max_workers=4) as pool:
        running = {pool.submit(*job): (p, key) for p in stations for key, job in stations[p].items()}
        for future in as_completed(running):
            profile, key = running[future]
            try:
                readings[profile][key] = future.result()
                print(profile, key, readings[profile][key]['at'])
            except Exception as exc:
                print(profile, key, type(exc).__name__, getattr(exc, 'code', ''))
    return readings


def build():
    readings = observations()
    packets = {}
    with ThreadPoolExecutor(max_workers=5) as pool:
        pending, gathered = {}, {p: {} for p in PROFILES}
        for profile in PROFILES:
            for label, args in jobs(profile).items():
                pending[pool.submit(lambda fn, *a: list(fn(*a)), *args)] = profile, label
        for future in as_completed(pending):
            profile, label = pending[future]
            try:
                gathered[profile][label] = future.result()
            except Exception as exc:
                print(profile, label, type(exc).__name__, getattr(exc, 'code', ''))
    for profile, pools in gathered.items():
        items = select(pools)
        counts = {key: sum(c['feed'] == key for c in items) for key in jobs(profile)}
        print(profile, len(items), counts)
        if len(items) < 60 or sum(v > 0 for v in counts.values()) < 4:
            raise RuntimeError('Insufficient variety, keep the previous deployment')
        packets[profile] = dict(version=1, profile=profile, generated=NOW.isoformat(timespec="seconds"), meters=readings[profile], items=items)
    out = Path('_site')
    out.mkdir(exist_ok=True)
    for profile, packet in packets.items():
        (out / (profile + '.json')).write_text(json.dumps(packet, ensure_ascii=False, separators=(',', ':')), encoding='utf8')
    (out / 'index.html').write_text('<!doctype html><meta charset="utf-8"><title>Open Field Notes</title>'
        '<h1>Open Field Notes</h1><p>Public reading lists, updated ' + NOW.strftime('%Y-%m-%d %H:%M UTC') +
        '.</p><a href="science.json">Science</a> · <a href="craft.json">Craft</a>'
        '<p>Weather and marine data from <a href="https://open-meteo.com/">Open-Meteo</a> and MET Norway. '
        'Water levels and planetary Kp from <a href="https://www.noaa.gov/">NOAA</a>.</p>'
        '<p>Metadata links to the original sources. Wikipedia contributions by Wikimedia contributors '
        'under <a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>.</p>', encoding='utf8')


if __name__ == '__main__':
    build()
