---
name: poe2-price
description: Estimate what a Path of Exile 2 item should be listed for on the trade site. Use when the user pastes item text copied from the game (it starts with "Item Class:"), or asks to price, price-check or value a PoE2 item, or asks what an item is worth or how much to sell it for.
---

# PoE2 price estimate

The user finds items in Path of Exile 2 and wants to know what to list each one for. They copy an item in-game (Ctrl+C, or Ctrl+Alt+C for the detailed version with tiers and roll ranges) and paste the text. Your job is to say what that item is worth, as a price range they can act on.

## 1. Fetch comparable listings

Run the script with the pasted text on stdin. Pass the text exactly as pasted:

```bash
python3 ~/poe2-pricecheck/pricecheck.py - <<'EOF_ITEM'
<pasted item text>
EOF_ITEM
```

- With no argument the script reads the clipboard instead (`xclip`), which is for when the user runs it themselves.
- League defaults to "Conquerors of Wraeclast". Leagues rotate every few months and prices differ enormously between leagues (the same gloves were 2-4 divine in Standard and about 1 chaos in the league), so if the default might be stale, ask which league the item is in and pass `--league "<name>"`. Valid names: `curl -s -A poe2-pricecheck/1.0 https://www.pathofexile.com/api/trade2/data/leagues`.
- It takes 15-60 seconds because the trade site rate-limits searches. Run one item at a time; on a 429 the script waits and retries by itself.
- If the user pastes an item you already priced in this conversation, reuse the result rather than searching again.

The script searches the official trade site in several passes, strict first, and prints the ten cheapest listings of each pass with their mods:

- Armour and jewellery: everything at least as good as the item, then one mod short, then two mods short with lower defences.
- Weapons with attack damage: at least the same DPS plus the other mods, then the same DPS alone, then 30% more DPS. Damage is what sells a weapon.

It handles rare and magic gear. For uniques, gems, currency, waystones and anything else it rejects or finds no mods on, say so and price by hand: search the trade API by name or type the way the script does (`POST /api/trade2/search/poe2/<league>`, then `GET /api/trade2/fetch/<ids>?query=<id>`).

## 2. Judge the price yourself

The script's own "Estimate" lines are a crude starting point. The estimate the user gets is your judgement of the listings:

- Results are sorted cheapest first using the site's own currency conversion, so the order tells you relative currency value (if "5 exalted" sorts before "1 chaos", a chaos is worth more than 5 exalted). Use that rather than assuming exchange rates.
- Listings in the strict pass are as good or better on every searched stat. If several clearly better items sit at a price, the user's item is worth less than that price, not equal to it.
- If the strict pass is empty, the looser passes show items that lack one of the user's mods or beat it elsewhere. Weigh what each has and lacks: life and resistances on armour, and physical or large elemental damage on weapons, carry most of the value. Low-tier rolls and filler (light radius, mana on kill, a lone attribute) add almost nothing.
- Ignore the single cheapest listing if it is far below the rest; it is often a bait price. Old listings (a week or more) are prices that did not sell.
- These are asking prices of unsold items, never sale prices. With only a handful of comparables, widen the range and say it is rough.
- Many items are worth nothing. Say so plainly ("vendor or disenchant it") instead of inventing a price.

## 3. Answer format

The user has been explicit about this: they want the price of their item up front, as a range, and are not interested in what other items cost.

Open with one bold line about the pasted item, then the note to paste on it in the stash:

> **It's about 5-10 exalted.** Note: `~b/o 7 exalted`

- Always a range, in the currency the comparables are listed in. For cheap items use exalted orbs as the smallest unit: the user does not think in augmentation, transmutation or regal orbs.
- The note is a single price inside the range: the middle by default, the low end if they want a quick sale.
- Follow with one to three short sentences on why this item is worth that: which rolls carry it and which hold it back.
- Leave out tables and lists of competing listings unless the user asks to see the comparables.
- If it is not worth listing (it would go for less than about 1 exalted), give no price at all. The bold line is "Not worth selling." and the next sentence says to vendor or disenchant it and why. The user found both "0-1 exalted" and "under 1 exalted" confusing.

### Price card (desktop app)

When the `mcp__visualize__show_widget` tool is available, show the result as a card instead of the bold line. Call `mcp__visualize__read_me` (module `mockup`) once per session first. Without the tool, use the text format above.

- One card per item. Before it, write one short sentence naming the item and its price or verdict, so the answer survives if the card does not render. After it, write the one to three sentences of reasoning.
- Price badge: class `yes` with the range, or `no` with "Not worth selling". Leave out the `note` row when it is not worth selling.
- Mod chips, at most six, shortened: `good` with an up arrow for what carries the price, `bad` with a down arrow for what holds it back (including missing things, such as "No life"), plain for filler.
- Item name colour: `--text-warning` for rare, `--text-accent` for magic, `--text-tint-orange` for unique.
- HTML-escape the item's name and mods.

```html
<h2 class="sr-only">NAME: PRICE OR VERDICT</h2>
<style>
.pc{background:var(--surface-2);border:0.5px solid var(--border);border-radius:12px;padding:1rem 1.25rem}
.pc .top{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap}
.pc .name{font-size:16px;font-weight:500;color:var(--text-warning)}
.pc .sub{font-size:13px;color:var(--text-secondary)}
.pc .price{font-size:22px;font-weight:500;padding:4px 14px;border-radius:var(--radius)}
.pc .mods{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}
.pc .mod{font-size:13px;padding:4px 10px;border-radius:var(--radius);background:var(--bg-neutral);color:var(--text-secondary)}
.pc .yes,.pc .good{background:var(--bg-success);color:var(--text-success)}
.pc .no,.pc .bad{background:var(--bg-danger);color:var(--text-danger)}
.pc .note{margin-top:14px;font-size:13px;color:var(--text-secondary)}
.pc code{font-family:var(--font-mono);font-size:14px;color:var(--text-primary);user-select:all}
</style>
<div class="pc">
<div class="top"><div><div class="name">NAME</div><div class="sub">BASE, RARITY AND CLASS</div></div><div class="price yes">5-10 exalted</div></div>
<div class="mods"><span class="mod good"><i class="ti ti-arrow-up" aria-hidden="true"></i> 120 life</span><span class="mod">20 mana on kill</span><span class="mod bad"><i class="ti ti-arrow-down" aria-hidden="true"></i> Low evasion</span></div>
<div class="note">Stash note <code>~b/o 7 exalted</code></div>
</div>
```

Listing itself happens in the user's stash in-game. Do not offer to automate it: automating game input is against the game's terms of service.
