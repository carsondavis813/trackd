import os
import re
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

_test_directory = tempfile.TemporaryDirectory(prefix='trackd-tests-')
os.environ['TRACKD_DATABASE_PATH'] = str(Path(_test_directory.name) / 'initial.db')

import app as trackd


class UserWorkflowTests(unittest.TestCase):
    def setUp(self):
        trackd.DB_PATH = Path(_test_directory.name) / f'{self.id().split(".")[-1]}.db'
        trackd.init_db()
        trackd.app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
        self.client = trackd.app.test_client()

    def csrf(self, response):
        match = re.search(rb'name="_csrf_token" value="([^"]+)"', response.data)
        if match:
            return match.group(1).decode()
        with self.client.session_transaction() as session:
            token = session.get('_csrf_token')
        self.assertIsNotNone(token, 'Rendered page should initialize a CSRF token')
        return token

    def database(self):
        connection = sqlite3.connect(trackd.DB_PATH)
        connection.row_factory = sqlite3.Row
        return connection

    def test_primary_navigation_matches_local_order(self):
        response = self.client.get('/')
        navigation = re.search(
            rb'<nav aria-label="Primary navigation">(.*?)</nav>',
            response.data,
            re.DOTALL,
        )
        self.assertIsNotNone(navigation)
        labels = [
            re.sub(rb'<[^>]+>', b'', label).decode().strip()
            for label in re.findall(rb'<a\b[^>]*>(.*?)</a>', navigation.group(1), re.DOTALL)
        ]
        self.assertEqual(
            labels,
            [
                'For You', 'Songs', 'Albums', 'Musicians', 'Genres',
                'Moments', 'Posts', 'Search', 'My Account',
            ],
        )
        self.assertIn(b'href="/search"', navigation.group(1))

    def test_search_is_a_separate_cross_catalog_page(self):
        with closing(self.database()) as db:
            album = db.execute('SELECT title FROM albums ORDER BY id LIMIT 1').fetchone()
            song = db.execute('SELECT title FROM songs ORDER BY id LIMIT 1').fetchone()
            musician = db.execute('SELECT name FROM musicians ORDER BY id LIMIT 1').fetchone()
            genre = db.execute('SELECT name FROM genres ORDER BY id LIMIT 1').fetchone()

        page = self.client.get('/search')
        self.assertEqual(page.status_code, 200)
        self.assertIn(b'FIND YOUR NEXT LISTEN', page.data)
        self.assertNotIn(b'THE MUSIC COMMUNITY', page.data)
        album_results = self.client.get('/search', query_string={'q': album['title']})
        self.assertIn(b'Albums', album_results.data)
        self.assertIn(album['title'].encode(), album_results.data)
        song_results = self.client.get('/search', query_string={'q': song['title']})
        self.assertIn(b'Songs', song_results.data)
        self.assertIn(song['title'].encode(), song_results.data)
        musician_results = self.client.get('/search', query_string={'q': musician['name']})
        self.assertEqual(musician_results.status_code, 200)
        self.assertIn(b'Musicians', musician_results.data)
        self.assertIn(musician['name'].encode(), musician_results.data)
        genre_results = self.client.get('/search', query_string={'q': genre['name']})
        self.assertIn(b'Genres', genre_results.data)
        self.assertIn(genre['name'].encode(), genre_results.data)
        empty_results = self.client.get('/search', query_string={'q': 'unlikely-trackd-no-match-9382'})
        self.assertIn(b'No matches', empty_results.data)

    def test_albums_has_a_dedicated_catalog_page(self):
        response = self.client.get('/albums?sort=newest')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'THE ALBUM LIBRARY', response.data)
        self.assertIn(b'Album catalog', response.data)
        self.assertNotIn(b'THE MUSIC COMMUNITY', response.data)

    def register(self, username='listener_one'):
        page = self.client.get('/register')
        return self.client.post('/register', data={
            '_csrf_token': self.csrf(page),
            'username': username,
            'password': 'soundtrack123',
            'genres': ['6'],
        })

    def test_browse_review_sign_out_and_return(self):
        for path in ('/', '/albums', '/songs', '/genres'):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)

        self.assertEqual(self.register().status_code, 302)
        album_page = self.client.get('/album/10')
        first_review = self.client.post('/album/10', data={
            '_csrf_token': self.csrf(album_page),
            'rating': '4.5',
            'category': 'Chilling',
            'review': 'First thoughts after listening.',
        })
        self.assertEqual(first_review.status_code, 302)
        album_page = self.client.get('/album/10')
        response = self.client.post('/album/10', data={
            '_csrf_token': self.csrf(album_page),
            'rating': '4',
            'category': 'Late-night drive',
            'review': 'Updating my rating after another listen.',
        })
        self.assertEqual(response.status_code, 302)

        with closing(self.database()) as db:
            album_reviews = db.execute(
                'SELECT user_id, display_name, rating, review_text FROM reviews WHERE album_id = 10'
                ' AND user_id IS NOT NULL'
            ).fetchall()
            self.assertEqual(len(album_reviews), 1)
            self.assertEqual(
                (album_reviews[0]['display_name'], album_reviews[0]['rating'], album_reviews[0]['review_text']),
                ('listener_one', 4, 'Updating my rating after another listen.'),
            )
            self.assertIsNotNone(album_reviews[0]['user_id'])
            self.assertEqual(
                db.execute('SELECT genre_id FROM user_genres WHERE user_id = ?',
                           (album_reviews[0]['user_id'],)).fetchone()['genre_id'],
                6,
            )
            song_id = db.execute('SELECT id FROM songs WHERE album_id = 10 ORDER BY track_number LIMIT 1').fetchone()['id']

        song_page = self.client.get(f'/song/{song_id}')
        self.assertEqual(song_page.status_code, 200)
        response = self.client.post(f'/song/{song_id}', data={
            '_csrf_token': self.csrf(song_page),
            'rating': '4',
            'category': 'Gym',
            'review': 'First listen: a great track.',
        })
        self.assertEqual(response.status_code, 302)
        song_page = self.client.get(f'/song/{song_id}')
        response = self.client.post(f'/song/{song_id}', data={
            '_csrf_token': self.csrf(song_page),
            'rating': '4.5',
            'category': 'Late-night drive',
            'review': 'Second listen: still a great track.',
        })
        self.assertEqual(response.status_code, 302)
        with closing(self.database()) as db:
            song_review = db.execute(
                'SELECT rating, review_text FROM song_reviews WHERE song_id = ? AND user_id IS NOT NULL',
                (song_id,),
            ).fetchall()
        self.assertEqual(len(song_review), 1)
        self.assertEqual((song_review[0]['rating'], song_review[0]['review_text']),
                         (4.5, 'Second listen: still a great track.'))
        self.assertIn(b'4.5', self.client.get(f'/song/{song_id}').data)
        self.assertIn(b'4.0', self.client.get('/album/10').data)

        account = self.client.get('/account')
        self.assertIn(b'Updating my rating after another listen.', account.data)
        self.assertIn(b'Second listen: still a great track.', account.data)

        logout = self.client.post('/logout', data={'_csrf_token': self.csrf(account)})
        self.assertEqual(logout.status_code, 302)
        self.assertEqual(self.client.get('/account').status_code, 302)

        login_page = self.client.get('/login')
        login = self.client.post('/login', data={
            '_csrf_token': self.csrf(login_page),
            'username': 'LISTENER_ONE',
            'password': 'soundtrack123',
        })
        self.assertEqual(login.status_code, 302)
        account = self.client.get('/account')
        self.assertIn(b'Updating my rating after another listen.', account.data)
        self.assertIn(b'Second listen: still a great track.', account.data)

    def test_guest_is_sent_to_login_before_reviewing(self):
        self.register('returning_listener')
        account = self.client.get('/account')
        self.client.post('/logout', data={'_csrf_token': self.csrf(account)})
        album_page = self.client.get('/album/10')
        response = self.client.post('/album/10', data={
            '_csrf_token': self.csrf(album_page),
            'rating': '5',
            'category': 'Chilling',
            'review': 'A guest review attempt.',
        })
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login?next=/album/10', response.headers['Location'])
        login_page = self.client.get(response.headers['Location'])
        login = self.client.post('/login', data={
            '_csrf_token': self.csrf(login_page),
            'username': 'returning_listener',
            'password': 'soundtrack123',
            'next': '/album/10',
        })
        self.assertEqual(login.status_code, 302)
        self.assertEqual(login.headers['Location'], '/album/10')
        with closing(self.database()) as db:
            count = db.execute(
                "SELECT COUNT(*) FROM reviews WHERE review_text = 'A guest review attempt.'"
            ).fetchone()[0]
        self.assertEqual(count, 0)

    def test_registration_rejects_missing_csrf_and_weak_password(self):
        response = self.client.post('/register', data={
            'username': 'weakpass',
            'password': 'short',
        })
        self.assertEqual(response.status_code, 400)
        page = self.client.get('/register')
        response = self.client.post('/register', data={
            '_csrf_token': self.csrf(page),
            'username': 'weakpass',
            'password': 'short',
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'at least 8 characters', response.data)

    def test_bundled_genre_catalog_is_applied_idempotently(self):
        catalog = json.loads(
            (trackd.BASE_DIR / 'data' / 'genre_catalog.json').read_text(encoding='utf-8')
        )

        def verify_catalog():
            with closing(self.database()) as db:
                artist_names = [artist['name'] for artist in catalog['artists']]
                placeholders = ', '.join('?' for _ in artist_names)
                self.assertEqual(
                    db.execute(
                        f'SELECT COUNT(*) FROM musicians WHERE name IN ({placeholders})',
                        artist_names,
                    ).fetchone()[0],
                    len(artist_names),
                )
                for release in catalog['releases']:
                    album = db.execute(
                        '''SELECT id FROM albums
                           WHERE title = ? COLLATE NOCASE AND artist = ? COLLATE NOCASE''',
                        (release['title'], release['artist']),
                    ).fetchone()
                    self.assertIsNotNone(album, release['title'])
                    self.assertEqual(
                        db.execute(
                            'SELECT COUNT(*) FROM songs WHERE album_id = ?',
                            (album['id'],),
                        ).fetchone()[0],
                        len(release['tracks']),
                        release['title'],
                    )

        verify_catalog()
        trackd.init_db()
        verify_catalog()

    def test_startup_migration_preserves_existing_unowned_reviews(self):
        legacy_path = Path(_test_directory.name) / 'legacy.db'
        with closing(sqlite3.connect(legacy_path)) as db:
            db.executescript('''
                CREATE TABLE albums (
                    id INTEGER PRIMARY KEY, title TEXT NOT NULL, artist TEXT NOT NULL,
                    year INTEGER NOT NULL, genre TEXT NOT NULL, art_class TEXT NOT NULL
                );
                CREATE TABLE reviews (
                    id INTEGER PRIMARY KEY, album_id INTEGER NOT NULL, display_name TEXT NOT NULL,
                    rating REAL NOT NULL, review_text TEXT NOT NULL, created_at TEXT NOT NULL
                );
                CREATE TABLE songs (
                    id INTEGER PRIMARY KEY, musicbrainz_id TEXT NOT NULL UNIQUE,
                    album_id INTEGER NOT NULL, title TEXT NOT NULL, track_number INTEGER NOT NULL,
                    length_ms INTEGER
                );
                CREATE TABLE song_reviews (
                    id INTEGER PRIMARY KEY, song_id INTEGER NOT NULL, display_name TEXT NOT NULL,
                    rating REAL NOT NULL, review_text TEXT NOT NULL, created_at TEXT NOT NULL
                );
                INSERT INTO albums VALUES (900, 'Legacy album', 'Legacy artist', 2000, 'Pop', 'art-blonde');
                INSERT INTO reviews VALUES (901, 900, 'legacy_user', 4.5, 'Keep this review.', '2025-01-01');
                INSERT INTO songs VALUES (902, 'legacy-song-id', 900, 'Legacy song', 1, NULL);
                INSERT INTO song_reviews VALUES (903, 902, 'legacy_user', 4, 'Keep this song review.', '2025-01-02');
            ''')
            db.commit()

        original_path = trackd.DB_PATH
        try:
            trackd.DB_PATH = legacy_path
            trackd.init_db()
            with closing(sqlite3.connect(legacy_path)) as db:
                album_review = db.execute(
                    'SELECT id, review_text, user_id FROM reviews WHERE id = 901'
                ).fetchone()
                song_review = db.execute(
                    'SELECT id, review_text, user_id FROM song_reviews WHERE id = 903'
                ).fetchone()
            self.assertEqual(album_review, (901, 'Keep this review.', None))
            self.assertEqual(song_review, (903, 'Keep this song review.', None))
        finally:
            trackd.DB_PATH = original_path


if __name__ == '__main__':
    unittest.main()
