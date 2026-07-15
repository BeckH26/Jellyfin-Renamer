# Jellyfin Episode Renamer

Little GUI tool for batch-renaming TV episode files so Jellyfin actually
picks them up properly. Jellyfin wants filenames like `Show Name S01E02.mkv`,
and downloaded episodes almost never come named that way, so this scans a
folder, guesses the season/episode for each file, and lets you review +
tweak everything before it renames anything.

## Getting started

1. Download `JellyfinRenamer.exe` (or whatever it's named on your OS) and run it.
   No install needed, no Python required — just double-click it.
2. Click **Browse...** and pick the show's root folder.
   - Works whether the folder has `Season 1`, `Season 2`, etc. subfolders,
     or is just one flat folder of episodes.
3. Type in the show name you want used in the new filenames (this
   defaults to the folder name — edit it if that's wrong or ugly).
4. Check the table. It shows what season/episode it detected for every
   video file and what the new filename would be.
5. Didn't guess right on something? Double-click that row to toggle
   whether it gets renamed. **Toggle All** flips everything at once.
6. Hit **Rename Files**. You'll get a confirmation popup with a preview
   first — nothing actually happens until you click yes.

## What it does (and doesn't) touch

- Only renames files with a recognized video extension
  (`.mp4`, `.mkv`, `.avi`, `.mov`, `.wmv`, `.flv`, `.webm`, `.m4v`, `.ts`).
  Subtitles, `.nfo` files, artwork, etc. are left alone.
- Files it can't confidently detect an episode number for are excluded
  by default (marked with a ✘) — you can still force-include them if
  you want, but there's no episode number to build a filename from, so
  those stay skipped.
- Won't overwrite an existing file. If the target filename is already
  taken, that file gets skipped and you'll see it listed at the end.
- Nothing is ever deleted. This only renames files in place.

## How it figures out season/episode

- If a filename already has something like `S01E02` in it, that's used
  directly — most reliable case.
- Otherwise it falls back to guessing from the folder name (e.g. a
  `Season 2` folder) for the season, and tries a few patterns on the
  filename for the episode number (`Episode 3`, `ep03`, `e03`, or as a
  last resort just the first standalone number it finds).
- If nothing matches, the file is left out of the rename — better to
  skip a file than rename it wrong.

## Known limitations

- Numbering guesses aren't perfect on messy/unusual filenames — always
  glance over the preview table before hitting rename.
- Only handles single episodes per file (no multi-episode files like
  `S01E01-E02`).
- Windows/macOS/Linux all supported, but if running from source you'll
  need Python 3 with tkinter installed (`sudo apt install python3-tk`
  on most Linux distros).

## License

Do whatever you want with it.
