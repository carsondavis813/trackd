# Trackd database

Trackd uses SQLite in `trackd.db` by default. Set `TRACKD_DATABASE_PATH` to use
another database file. Startup migrations add account ownership columns without
deleting catalog items or existing reviews.

## Entity relationship diagram

```mermaid
erDiagram
    USERS ||--o{ REVIEWS : writes
    USERS ||--o{ SONG_REVIEWS : writes
    USERS ||--o{ USER_GENRES : prefers
    GENRES ||--o{ USER_GENRES : selected_by
    ALBUMS ||--o{ SONGS : contains
    ALBUMS ||--o{ REVIEWS : receives
    SONGS ||--o{ SONG_REVIEWS : receives
    ALBUMS ||--o{ ALBUM_GENRES : tagged
    GENRES ||--o{ ALBUM_GENRES : classifies
    USERS ||--o{ LISTENING_MOMENTS : logs
    ALBUMS ||--o{ LISTENING_MOMENTS : describes
    SONGS o|--o{ LISTENING_MOMENTS : highlights

    USERS {
        int id PK
        string username UK
        string password_hash
        datetime created_at
    }
    ALBUMS {
        int id PK
        string title
        string artist
        int year
        string release_type
    }
    SONGS {
        int id PK
        int album_id FK
        string title
        int track_number
    }
    REVIEWS {
        int id PK
        int user_id FK "nullable for older community posts"
        int album_id FK
        float rating "0.5 to 5"
        string review_text
        string category
        datetime created_at
    }
    SONG_REVIEWS {
        int id PK
        int user_id FK "nullable for older community posts"
        int song_id FK
        float rating "0.5 to 5"
        string review_text
        string category
        datetime created_at
    }
    GENRES {
        int id PK
        string name UK
        string slug UK
    }
    USER_GENRES {
        int user_id PK, FK
        int genre_id PK, FK
    }
    ALBUM_GENRES {
        int album_id PK, FK
        int genre_id PK, FK
    }
    LISTENING_MOMENTS {
        int id PK
        int user_id FK
        int album_id FK
        int mvp_song_id FK
        string context
        string note
    }
```

Ratings are stored with their written review (`rating`), rather than in a
separate ratings table. Authenticated users have one editable album review and
one editable song review per item. Partial unique indexes enforce this while
allowing old imported/demo posts with no associated account to remain intact.
Passwords are stored as Werkzeug password hashes, never as plain text.

## Automated workflow checks

Run `python -m unittest discover -s tests -v`. The workflow tests create isolated
temporary SQLite files, so they do not alter the project database. They cover
browsing, registration, account-linked album and song ratings/reviews,
account-history persistence, logout/login, login-required review submission,
and CSRF/weak-password rejection.
