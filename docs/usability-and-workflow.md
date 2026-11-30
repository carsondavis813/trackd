# User workflow validation

## Automated end-to-end checks

Run with `python -m unittest discover -s tests -v`. The latest run passed all
six tests:

1. Verify the primary navigation, including Moments and Posts, matches the
   local site's order.
2. Browse the catalog, register, write album and song reviews, sign out, sign
   back in, and verify both reviews remain in the account diary.
3. Verify a signed-out visitor is sent to sign-in before reviewing and can
   return to the item they were viewing after signing in.
4. Verify missing CSRF tokens and short passwords are rejected.
5. Apply the bundled cross-genre catalog twice and verify it remains
   duplicate-free.
6. Upgrade a temporary database with existing reviews and verify their IDs and
   text remain intact after migration.

These are automated functional checks, not a moderated usability study. No
external participants were recruited, so there are no participant counts,
completion-time measurements, or interview results to report.

## Feedback addressed

Earlier direct feedback in the Trackd development conversation identified
several interface issues. Changes made in response:

- Song posts now show the song title first and list the source album separately.
- The For You page places reviews before recommendations and limits repeated
  artists/albums so recommendations are less repetitive.
- Genre recommendations now use a card layout.
- Sample community reviews include more casual, humorous writing.

For the account workflow, review forms now explain that sign-in is required,
preserve the intended album/song destination through sign-in, and show a
user's saved reviews and ratings on My Account. These changes are verified by
the automated workflow checks above; they still need feedback from real
participants before being described as user-tested.

## Suggested participant task

Ask a participant to browse to an album, create an account, rate and review it,
sign out, sign back in, and find the review in My Account. Repeat with a song.
Record any hesitation, errors, or unclear labels, then update this report with
the participant's consent and actual observations.
