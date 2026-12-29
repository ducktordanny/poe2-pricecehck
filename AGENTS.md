# Notes for agents working in this repo

This is a small personal tool: a Python script that price-checks Path of Exile 2 items against the official trade site, plus a Claude Code skill that uses it. See `README.md` for what it does and how it is used.

## Layout

- `pricecheck.py`: the whole tool in one file. `parse()` reads the in-game item text, `build_filters()` turns mods into trade filters, `search()` calls the API, `main()` runs the passes and prints.
- `watch_clipboard.py`: polls the clipboard and prints `NEW ITEM: <name> | <path>` per newly copied item. Meant to be run under a monitor so each line reaches the chat.
- `skill/SKILL.md`: the `poe2-price` skill. `~/.claude/skills/poe2-price` is a symlink to `skill/`, so edits here take effect immediately. The skill calls the script by the absolute path `~/poe2-pricecheck/pricecheck.py`; update it if the repo moves.
- `samples/`: real items in the detailed (Ctrl+Alt+C) copy format.

## Conventions

- Standard library only. Do not add dependencies or install packages without asking the owner first.
- Keep it one readable file per tool; no packaging, no framework.
- Commit only when the owner asks.

## Testing

There is no test suite. Run the script on the samples and read the output:

```bash
python3 pricecheck.py samples/gloves.txt
python3 pricecheck.py samples/sword.txt
```

These hit the live trade site, so results change over time. Check that the "Searching for" block matches the item and that listings come back. Each run takes up to a minute; run them one at a time.

## Trade API facts worth knowing

Learned while building this; none of it is officially documented.

- Endpoints: `POST /api/trade2/search/poe2/<league>` returns ids, `GET /api/trade2/fetch/<up to 10 ids>?query=<search id>` returns the listings. The league name must be URL-encoded. Reference data: `/api/trade2/data/stats`, `/data/filters`, `/data/leagues`.
- No login is needed for search and fetch. The currency exchange endpoint does need a login, so there are no live exchange rates. Results sorted by price use the site's own conversion, so rely on result order rather than converting currencies.
- Rate limits are tight. The script pauses between searches and honours `Retry-After` on a 429. Do not parallelise requests or loop over many items.
- Send a generic `User-Agent` (`poe2-pricecheck/1.0`). Never put the owner's name, email or account in requests.
- Armour, evasion, energy shield and weapon DPS filters compare values at 20% quality. `build_filters()` scales the item's defences up to match.
- Stat ids come from `/data/stats`, cached for a week in `~/.cache/poe2-pricecheck/stats.json`. Mod text is matched by replacing numbers with `#`; a mod with no match is reported as ignored rather than failing.
- Life and elemental resistances use the `pseudo.pseudo_total_*` stats so that any mix of resistances counts.
- A stat group of type `count` with `value.min` gives "at least N of these mods", which is how the looser passes work.
- In the item text, a lower tier number is a better roll (Tier 1 is the top).

## Known gaps

- Hybrid mods print as two lines (for example accuracy plus light radius) and are searched as two separate stats.
- Desecrated and fractured mods fall back to the explicit stat id when no specific one exists, which may miss matches.
- Uniques, gems, currency and waystones are out of scope.

## Do not

- Automate game input or listing items. It breaks the game's terms of service. Reading the clipboard after the player presses the game's own copy key is fine.
