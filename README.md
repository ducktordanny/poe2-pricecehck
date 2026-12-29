# poe2-pricecheck

Estimates what a Path of Exile 2 item should be listed for, by finding similar items on the official trade site.

Copy an item in-game, run the script, and it shows the cheapest comparable listings. Used through Claude Code, the `poe2-price` skill turns those listings into a price range and the note to paste on the item.

> **Unofficial tool.** This project is not affiliated with or endorsed by Grinding Gear Games. It uses the trade site's public web endpoints, which are not an officially supported API and may change or be restricted at any time.

## Requirements

- Python 3.10 or newer (standard library only)
- `xclip` (or `xsel` / `wl-paste`) for reading the clipboard

## Usage

Hover an item in-game and press Ctrl+C, or Ctrl+Alt+C for the detailed text with tiers and roll ranges. Then:

```bash
python3 pricecheck.py                     # read the item from the clipboard
python3 pricecheck.py samples/gloves.txt  # read it from a file
python3 pricecheck.py -                   # read it from stdin
python3 pricecheck.py --league Standard   # search another league
```

The default league is "Conquerors of Wraeclast". Prices differ enormously between leagues, so check this when a new league starts.

A check takes 15 to 60 seconds because the trade site rate-limits searches.

## What it searches

Listings are sorted cheapest first, ten per pass.

| Item type | Passes |
|---|---|
| Armour, jewellery | As good or better on everything; then one mod short; then two mods short with lower defences |
| Weapons with attack damage | At least the same DPS and the other mods; then the same DPS alone; then 30% more DPS |

Life and elemental resistances are searched as totals. Defences are compared at 20% quality, the way the trade site does. Rune and enchant mods are ignored because a buyer can change them.

## Limits

- Prices are asking prices of unsold items, not sales. With few comparables the result is rough.
- Built for rare and magic gear. Uniques, gems, currency and waystones are not handled.
- Caster weapons (wands, staves, sceptres) are matched on mods only.
- It cannot list items for you. Pricing happens in your stash in-game.

## Using it with Claude Code

`skill/SKILL.md` is a Claude Code skill. Link it into your personal skills folder once:

```bash
ln -s "$PWD/skill" ~/.claude/skills/poe2-price
```

After that, paste an item into any Claude Code session (or say "price this") and Claude runs the script, weighs the listings and answers with a range such as "It's about 5-10 exalted" plus the stash note.

### Hands-free while playing

`watch_clipboard.py` prints one line each time a new PoE2 item lands on the clipboard and saves the item text under `~/.cache/poe2-pricecheck/items/`. Ask Claude to start the clipboard watcher in a session; every item you copy in-game is then priced in that chat without pasting.

## Files

| File | Purpose |
|---|---|
| `pricecheck.py` | Parses the item, searches the trade site, prints comparable listings |
| `watch_clipboard.py` | Clipboard watcher for hands-free price checks |
| `skill/SKILL.md` | The `poe2-price` Claude Code skill |
| `samples/` | Example items for testing |

## Licence

MIT. See `LICENSE`.
