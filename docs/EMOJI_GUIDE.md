# One sign per meaning

Every sign comes from the registry `game_data.EMOJI`. Use the entry in this table and no other one.
Text: `emoji("name")`. Buttons and menus: `emoji_partial("name")` in the `emoji` field, never inside a label.

## Rules

1. At most one sign per line, at the front. None in the middle of a sentence, unless it names a thing (an animal, a tool, gems).
2. A sign never stands alone: the word is always next to it.
3. No sign inside a code box, a button label, a menu text or the title of a form. Our own emoji show there as raw code.
4. A sign that only decorates goes out.

## The table

| Meaning | Entry | Replaces |
|---|---|---|
| Money, in front of an amount | `◈` (text, `ui_money`) | 💰 💵 💲 in front of a number |
| Money, as a button or heading | `money_bag` | 💰 💸 🪙 |
| Gems | `gem` | 💎 |
| XP | `xp` | 📚 |
| Level | `levels` | |
| Level up | `level_up` | ⬆️ 🎉 |
| A better thing you can buy | `upgrade` | ⬆️ 🔼 |
| Health | `hp` | ❤️ ❤ |
| Success, done, on | `check_mark` | ✅ 🟢 ✔ |
| Failure, no, off | `cross_mark` | ❌ ✖ ⛔ 🚫 |
| Careful | `warning` | ⚠️ ❗ |
| Danger, a Mythical is near | `siren` | 🚨 |
| Knocked out | `skull` | 💀 ☠️ |
| Wait, time left | `cooldown` | ⏳ ⏱️ ⏰ `clock` |
| Locked | `lock` | 🔒 |
| Now open | `key` | 🔓 |
| New for you | `new` | 🆕 ✨ |
| Something waits for you | `new_notif` | 🔔 |
| Luck | `luck` | 🍀 |
| A chance or a glow, Perfect Catch | `sparkles` | ✨ 🌟 |
| A star you earned (Explore star, season lap, first rare catch) | `gold_star` | ⭐ 🌟 |
| Best, winner, record, region complete | `trophy` | 🏆 |
| Crown of a region | `crown` | 👑 |
| Crate, any kind | `crate_sample` | 📦 |
| Crate of one rarity | `<rarity>_crate` | 📦 |
| Gift, something to claim | `gift` | 🎁 |
| Quest | `quests` | 🎯 📜 |
| Goal, target, hit | `target` | 🎯 |
| Daily reward | `daily` | 📅 |
| Season | `SEASON_PASS["emoji"]` | |
| Camp | `idle_camp` | 🏕️ ⛺ |
| Fire at a camp, a streak | `fire` | 🔥 |
| Tribe | `tribe` | 🏕️ 👥 |
| Together with somebody | `handshake` | 🤝 |
| A friend helps or looks | `eyes` | 👀 |
| Explore Mode, its steps | `explore` | 🧭 `compass` |
| Where you are | `location_pin` | 📍 |
| World | `earth` | 🌍 🗺️ |
| Collection, a page to read | `collection` | 📖 📚 |
| Bag | `inventory` | 🎒 |
| Items to use, souvenirs | `souvenir` | 🎒 |
| Hunt | `bow` | 🏹 |
| Duel | `crossed_swords` | ⚔️ |
| An animal got away | `dash` | 💨 |
| Tip | `tip` | 💡 |
| Search | `search_alt` | 🔎 🔍 |
| Home menu | `home` | 🏠 |
| News | `announcement` | 📢 |
| Vote in a tribe | `ballot_box` | 🗳️ |
| Treasury | `bank` | 🏦 |
| A move in a fight | `icon` in `FIGHT_TELLS` (⚡ 💥 🛡️ 🌀 🔥 🎯) | only in fights, always with the move's name |
| Look shop, card colors | `palette` | 🎨 |
| Save a picture | 📷 | only on that button |

## Rarity

Write it with `rarity_text(rarity)`: the sign, then the word. The colour is in `RARITY_RGB` (cards, crates and pictures).

| Rarity | Sign | Colour | Contrast on white / on dark |
|---|---|---|---|
| Common | `rarity_common` | `#8D95AA` | 3.0 / 4.6 |
| Uncommon | `rarity_uncommon` | `#039F62` | 3.4 / 4.0 |
| Rare | `rarity_rare` | `#3D98EE` | 3.0 / 4.6 |
| Epic | `rarity_epic` | `#9C64AC` | 4.4 / 3.2 |
| Legendary | `rarity_legendary` | `#CF7103` | 3.5 / 3.9 |
| Mythic | `rarity_mythic` | `#FD5A7A` | 3.0 / 4.6 |

The entries `crown`, `new`, `gold_star`, `explore`, `souvenir`, `medal` and `traveller` are plain emoji for now. Upload an
emoji with the same name and the bot uses it after the next start.
