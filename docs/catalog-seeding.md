# Cross-genre catalog additions

The targeted importer `add_genre_catalog.py` uses verified Deezer artist,
release, and track metadata. Run it with `--dry-run` to validate the selected
items without writing to SQLite; running it normally is additive and safe to
repeat. Existing album and song rows are matched before inserts, and existing
genre relationships are retained.

`data/genre_catalog.json` is the deployment snapshot of the verified metadata.
The app applies it additively during database initialization, so code deploys
can update the catalog without shipping a changed SQLite file or erasing user
reviews. The migration can safely run again on later starts.

The curated set includes:

- **Rock:** existing Radiohead and Fleetwood Mac releases, newly tagged as Rock.
- **Jazz:** Miles Davis and John Coltrane, including *Kind of Blue*, *Bitches
  Brew*, *A Love Supreme*, and *Blue Train*.
- **Folk:** Bob Dylan and Joni Mitchell, including *Highway 61 Revisited*,
  *Blood on the Tracks*, *Blue*, and *Court and Spark*.
- **Classical:** Ludovico Einaudi and Yo-Yo Ma, including *Divenire*, *Una
  Mattina*, and *Six Evolutions - Bach: Cello Suites*.
- **Blues:** B.B. King and Muddy Waters, including *Live at the Regal*,
  *Blues 'N' Jazz*, *Hard Again*, and *Folk Singer*.
- **Movie scores:** Hans Zimmer and John Williams, including *Interstellar*,
  *Dune: Part Two*, *Star Wars Episode IV: A New Hope*, and *The Rise of
  Skywalker*.

After import, the local database contained 12 represented artists, 19 selected
releases, and 255 newly added tracks. Genre browsing also includes the artists'
other already-cataloged releases where available. Verified post-import counts
were:

| Genre | Artists | Albums | Songs |
|---|---:|---:|---:|
| Rock | 2 | 102 | 1,005 |
| Jazz | 2 | 4 | 21 |
| Folk | 2 | 4 | 40 |
| Classical | 2 | 3 | 61 |
| Blues | 2 | 5 | 43 |
| Movie scores | 2 | 4 | 90 |
