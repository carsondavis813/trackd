import argparse
from contextlib import closing
import json
import os
import re
import sqlite3
import time
import unicodedata
import urllib.request
from pathlib import Path


API = 'https://api.deezer.com'
DB_PATH = Path(os.environ.get('TRACKD_DATABASE_PATH', Path(__file__).resolve().parent / 'trackd.db'))

GENRE_ARTISTS = {
    'Rock': [('Radiohead', 399), ('Fleetwood Mac', 169)],
    'Jazz': [('Miles Davis', 1910), ('John Coltrane', 2449)],
    'Folk': [('Bob Dylan', 808), ('Joni Mitchell', 3283)],
    'Classical': [('Ludovico Einaudi', 4331), ('Yo-Yo Ma', 58960)],
    'Blues': [('B.B. King', 3614), ('Muddy Waters', 5414)],
    'Movie scores': [('Hans Zimmer', 1935), ('John Williams', 805)],
}

RELEASES = (
    ('Jazz', 'Miles Davis', 1910, 1441464),
    ('Jazz', 'Miles Davis', 1910, 645702),
    ('Jazz', 'John Coltrane', 2449, 215745),
    ('Jazz', 'John Coltrane', 2449, 100448982),
    ('Folk', 'Bob Dylan', 808, 1329897),
    ('Folk', 'Bob Dylan', 808, 1399868),
    ('Folk', 'Joni Mitchell', 3283, 254297),
    ('Folk', 'Joni Mitchell', 3283, 85834),
    ('Classical', 'Ludovico Einaudi', 4331, 118633),
    ('Classical', 'Ludovico Einaudi', 4331, 2267671),
    ('Classical', 'Yo-Yo Ma', 58960, 65749212),
    ('Blues', 'B.B. King', 3614, 239674),
    ('Blues', 'B.B. King', 3614, 6234349),
    ('Blues', 'Muddy Waters', 5414, 76057),
    ('Blues', 'Muddy Waters', 5414, 70199692),
    ('Movie scores', 'Hans Zimmer', 1935, 185320622),
    ('Movie scores', 'Hans Zimmer', 1935, 550485632),
    ('Movie scores', 'John Williams', 805, 20044821),
    ('Movie scores', 'John Williams', 805, 122987032),
)


def normalize(value):
    value = unicodedata.normalize('NFKD', value).encode('ascii', 'ignore').decode()
    return ' '.join(re.findall(r'[a-z0-9]+', value.lower()))


def api_get(url):
    if not url.startswith('https://'):
        url = API + url
    request = urllib.request.Request(url, headers={'User-Agent': 'Trackd/1.0 catalog import'})
    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.loads(response.read())
    if data.get('error'):
        raise RuntimeError(f'Deezer API error for {url}: {data["error"]}')
    time.sleep(0.15)
    return data


def get_tracks(album_id):
    url = f'{API}/album/{album_id}/tracks?limit=100'
    tracks = []
    while url:
        data = api_get(url)
        tracks.extend(data.get('data', []))
        url = data.get('next')
    return tracks


def fetch_catalog():
    artists = {}
    for genre, selections in GENRE_ARTISTS.items():
        for expected_name, artist_id in selections:
            if artist_id in artists:
                continue
            artist = api_get(f'/artist/{artist_id}')
            if normalize(artist.get('name', '')) != normalize(expected_name):
                raise RuntimeError(
                    f'Deezer artist ID {artist_id} resolved to {artist.get("name")!r}, '
                    f'not {expected_name!r}.'
                )
            artists[artist_id] = artist

    releases = []
    for genre, expected_artist, artist_id, album_id in RELEASES:
        album = api_get(f'/album/{album_id}')
        actual_artist = album.get('artist', {})
        if actual_artist.get('id') != artist_id or normalize(actual_artist.get('name', '')) != normalize(expected_artist):
            raise RuntimeError(
                f'Deezer album ID {album_id} is credited to {actual_artist.get("name")!r}, '
                f'not {expected_artist!r}.'
            )
        if album.get('record_type') not in ('album', 'ep', 'single'):
            raise RuntimeError(f'Unexpected release type for {album.get("title")!r}.')
        tracks = get_tracks(album_id)
        if not tracks:
            raise RuntimeError(f'No tracklist returned for {album.get("title")!r}.')
        releases.append((genre, expected_artist, artist_id, album, tracks))
    return artists, releases


def artist_slug(name):
    return re.sub(r'-+', '-', re.sub(r'[^a-z0-9]+', '-', normalize(name))).strip('-')


def find_or_create_artist(db, name, artist_data):
    target = normalize(name)
    row = next(
        (candidate for candidate in db.execute('SELECT id, name FROM musicians')
         if normalize(candidate['name']) == target),
        None,
    )
    if row is None:
        db.execute(
            '''INSERT OR IGNORE INTO musicians
               (name, slug, image_url, image_source_url) VALUES (?, ?, ?, ?)''',
            (name, artist_slug(name), artist_data.get('picture_xl') or artist_data.get('picture_big'),
             f'https://www.deezer.com/artist/{artist_data["id"]}'),
        )
        row = db.execute('SELECT id, name FROM musicians WHERE slug = ?', (artist_slug(name),)).fetchone()
        if row is None:
            raise RuntimeError(f'Could not create or locate musician {name!r}.')
    db.execute(
        '''UPDATE musicians SET image_url = COALESCE(image_url, ?),
           image_source_url = COALESCE(image_source_url, ?) WHERE id = ?''',
        (artist_data.get('picture_xl') or artist_data.get('picture_big'),
         f'https://www.deezer.com/artist/{artist_data["id"]}', row['id']),
    )
    return row


def import_catalog(artists_data, releases, dry_run=False):
    if dry_run:
        for genre, artist, _, album, tracks in releases:
            print(f'{genre}: {artist} — {album["title"]} ({len(tracks)} tracks)')
        print(f'Dry run: verified {len(artists_data)} artists and {len(releases)} releases; database unchanged.')
        return

    with closing(sqlite3.connect(DB_PATH)) as db:
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys = ON')
        genres = {row['name']: row['id'] for row in db.execute('SELECT id, name FROM genres')}
        for genre in GENRE_ARTISTS:
            if genre not in genres:
                raise RuntimeError(f'Genre {genre!r} is missing from {DB_PATH}.')

        artist_rows = {}
        for genre, selections in GENRE_ARTISTS.items():
            for name, artist_id in selections:
                artist = find_or_create_artist(db, name, artists_data[artist_id])
                artist_rows[name] = artist
                db.execute(
                    'INSERT OR IGNORE INTO musician_genres (musician_id, genre_id) VALUES (?, ?)',
                    (artist['id'], genres[genre]),
                )
                existing_albums = db.execute(
                    'SELECT id FROM albums WHERE artist = ? COLLATE NOCASE', (artist['name'],)
                ).fetchall()
                for existing_album in existing_albums:
                    db.execute(
                        'INSERT OR IGNORE INTO album_musicians (album_id, musician_id) VALUES (?, ?)',
                        (existing_album['id'], artist['id']),
                    )
                    db.execute(
                        'INSERT OR IGNORE INTO album_genres (album_id, genre_id) VALUES (?, ?)',
                        (existing_album['id'], genres[genre]),
                    )

        added_albums = 0
        added_songs = 0
        for genre, artist_name, artist_id, album, tracks in releases:
            musician = artist_rows[artist_name]
            row = db.execute(
                '''SELECT id FROM albums
                   WHERE title = ? COLLATE NOCASE AND artist = ? COLLATE NOCASE LIMIT 1''',
                (album['title'], musician['name']),
            ).fetchone()
            release_date = album.get('release_date') or ''
            year_match = re.match(r'\d{4}', release_date)
            year = int(year_match.group()) if year_match else 0
            if row:
                album_id = row['id']
                db.execute(
                    '''UPDATE albums SET year = CASE WHEN year = 0 THEN ? ELSE year END,
                       cover_url = COALESCE(cover_url, ?),
                       release_type = COALESCE(release_type, ?) WHERE id = ?''',
                    (year, album.get('cover_xl') or album.get('cover_big'),
                     album.get('record_type', 'album').capitalize(), album_id),
                )
            else:
                cursor = db.execute(
                    '''INSERT INTO albums
                       (title, artist, year, genre, art_class, release_type, cover_url)
                       VALUES (?, ?, ?, ?, 'art-imported', ?, ?)''',
                    (album['title'], musician['name'], year, genre,
                     album.get('record_type', 'album').capitalize(),
                     album.get('cover_xl') or album.get('cover_big')),
                )
                album_id = cursor.lastrowid
                added_albums += 1

            db.execute(
                'INSERT OR IGNORE INTO album_musicians (album_id, musician_id) VALUES (?, ?)',
                (album_id, musician['id']),
            )
            db.execute(
                'INSERT OR IGNORE INTO album_genres (album_id, genre_id) VALUES (?, ?)',
                (album_id, genres[genre]),
            )
            for position, track in enumerate(tracks, 1):
                title = (track.get('title') or '').strip()
                if not title:
                    continue
                length_ms = int(track.get('duration', 0) * 1000) or None
                preview_url = track.get('preview') or None
                existing_song = db.execute(
                    'SELECT id FROM songs WHERE album_id = ? AND title = ? COLLATE NOCASE LIMIT 1',
                    (album_id, title),
                ).fetchone()
                if existing_song:
                    db.execute(
                        '''UPDATE songs SET track_number = ?,
                           length_ms = COALESCE(length_ms, ?),
                           preview_url = COALESCE(preview_url, ?) WHERE id = ?''',
                        (position, length_ms, preview_url, existing_song['id']),
                    )
                    continue
                db.execute(
                    '''INSERT INTO songs
                       (musicbrainz_id, album_id, title, track_number, length_ms, preview_url)
                       VALUES (?, ?, ?, ?, ?, ?)''',
                    (f'deezer:{artist_slug(musician["name"])}:album:{album["id"]}:track:{position}',
                     album_id, title, position, length_ms, preview_url),
                )
                added_songs += 1
        db.commit()
    print(f'Catalog updated: {len(artists_data)} artists verified, {added_albums} albums and {added_songs} songs added.')


def main():
    parser = argparse.ArgumentParser(description='Add a curated rock, jazz, folk, classical, blues, and film-score catalog.')
    parser.add_argument('--dry-run', action='store_true', help='Verify Deezer metadata without changing the database.')
    args = parser.parse_args()
    artists, releases = fetch_catalog()
    import_catalog(artists, releases, dry_run=args.dry_run)


if __name__ == '__main__':
    main()
