# 🏹 Idle Hunter

*Hunt always; Grind always; Idle never — wait, that's impossible!*

Idle Hunter puts you in the wild: click to hunt and grind your way to legendary prey. Step away and let your hired hunters do the work — come back to loot, level up, and dive back in.

Start your hunting journey with any command and a detailed tutorial!

---

## 🌿 Features

- **Hunting** — Hunt animals across 13 unique biomes, from the humble Village to the divine Celestial Peaks
- **Tools & Ammo** — 20 tools across 20 tiers, each with compatible ammo types that boost your Luck, Sell price, and XP. Every tool also has a **role** — Quiet (tracking), Power (fights), Capture (collection goals) or All-rounder — so a stronger weapon isn't the right pick for every job, and you can swap gear right from the tracking and fight screens
- **Tracking & region rules** — mythical creatures are tracked over several choices where the scene on screen (muddy prints, an exposed clearing, a fading trail…) changes the right move, and every biome has its own rule (swamp noise, tundra cold, ruin carvings, desert mirages…)
- **Explore Mode (beta)** — opt-in in `/settings`; with it on, `/hunt` opens a Pillow-drawn 7x7 map you walk on foot: trees block, bushes hide animals, clues fade, chests hold loot, every weapon has a shape (single shot, sweep, line, cone, burst, circle) that is auto-aimed at your chosen target, plus small discoveries, regional landmarks and a friendlier chase (a shot is a real hunt)
- **Idle Income** — Hire workers that earn ◈ passively while you're away; stack them for massive returns
- **Biomes** — Unlock new biomes as you level up, each with rarer animals and higher payouts
- **Events & story** — a season-long storyline, *The Hollow Star*, told through 15 quest events (meteor showers, the Great Fog, Admin Error 404, a Tribe Relay, Biome Conquest…). Events change *what you do*, never prices or income: fixed reward budgets, cosmetic rewards (titles, badges, profile keepsakes) and a different **daily theme** every weekday, including Friday's Most Wanted hunt and Saturday's Monster Rampage world boss
- **Tribes teamwork** — hunting parties, territory (outposts per region), and a weekly contribution chest, tuned so three active hunters can compete
- **Tribes** — Join or create a tribe to share Luck, Sell, and XP boosts with your crew; level it up, pool a **Treasury** and vote on upgrades, take down the **weekly Tribe Boss**, and pick an emblem and banner colour
- **Prestige** — Reset at Level 1,000 for a permanent +20% boost to everything. Repeat.
- **Daily Rewards** — Claim free ◈ or 💎 every day and build your streak for a bonus multiplier
- **Leaderboards** — Global and server-scoped rankings for Level, Money, Animals Caught, and Prestige
- **Achievements & Badges** — Track milestones, earn titles, and flex your Gold and Platinum badges
- **Gambling** — Coinflip, Slots, Blackjack, Roulette, and Rock Paper Scissors
- **Lottery** — Buy tickets daily for a chance at the prize pool
- **Gifts** — Send ◈ or 💎 to other hunters with a personal message
- **Vehicles** — Reduce your hunt cooldown with upgradeable vehicles
- **Colors** — Customize your panel accent color; unlock custom hex at Level 1,200

---

## 🚀 Getting Started

Invite the bot to your server or install it as a user app, then run any command to begin. A tutorial will walk you through the basics automatically.

| Command | Description |
|---|---|
| `/menu` | Open the main hub — everything in one place |
| `/hunt` | Go hunting in your current biome |
| `/shop` | Buy boosts, tools, ammo, and vehicles |
| `/world` | Where you are, where you can travel, the map and the news |
| `/equip` | Equip your tools, ammo, and vehicle |
| `/use` | Open crates and use items you own |
| `/camp` | Your Hunting Camp: collect what your hunters caught |
| `/daily` | Claim your daily reward |
| `/tribe` | Your tribe: invite, manage, expedition, server goal; or create or find one |
| `/prestige` | Reset for a permanent boost multiplier |
| `/inventory` | Your bag: caught animals, what they're worth, Sell All |
| `/showcmd` | Bot admins: post any command's help card in the current chat |
| `/balance` | See your money and gems (or another player's) |
| `/profile` | Your profile: stats, records, hunt log, bag and sessions |
| `/guide` | Your collection, and a search for anything in the game |
| `/settings` | Tips, reminders, color and other options |
| `/leaderboard` | View global rankings |
| `/gamble` | Coinflip, slots, blackjack, roulette, dice, high-low and rock paper scissors. `game:` opens one directly |
| `/lottery` | Buy tickets for the daily draw |
| `/gift` | Give money or gems to another player; leave the amount out to choose with buttons |
| `/progression` | View your achievements, badges, and titles |
| `/team` | **Team Hunt**: 1 to 4 hunters on one small map, one shared picture. Joins the hunt in this channel or starts one |
| `/fight` | **Trail Standoff**: a hide-and-seek duel against another hunter, for fun or for a stake (10% burned). Records, top list and rules inside |
| `/events` | The live event, today's **daily theme**, and your **Chronicle** of *The Hollow Star* |
| `/giveaway` | Server giveaways, loot drops, number guesses and hunt races (`list` for everyone; hosting is admin-only) |
| `/update` | View the latest developer updates |
| `/rules` | View the server rules |
| `/tutorial` | Turn tutorial tips on or off |
| `/verify` | Complete a verification check |
| `/suggest` | Send a suggestion to the developers |
| `/report` | Report a user or a bug |
| `/invite` | Add Idle Hunter to a server — or to your own account, to use it anywhere |
| `/help` | View all available commands |

*More commands are coming soon!

---

## ⚙️ Self-Hosting

### Requirements

- Python 3.12+
- A Discord bot token with `bot` and `applications.commands` scopes
- The following packages:
    discord.py
    aiosqlite
    requests
    python-dotenv
  
  Install with:
  ```bash
  pip install discord.py aiosqlite python-dotenv requests
  ```

### Setup

1. Clone the repository
2. Create a `token.env` file:
     TOKEN=your_bot_token_here_in_string
3. If migrating from JSON, place your `users_info.json` and `tribe_info.json` in the root directory — they will be imported automatically on first boot
4. Run the bot:
```bash
python app.py
```

The database (`idle_hunter.db`) is created automatically on first run. Data is saved every 20 seconds via autosave.

---

## 🍓 Running on a Raspberry Pi

A Pi 3B or newer (current Raspberry Pi OS Lite) can run the bot itself, with no hosting panel:

```bash
sudo apt update && sudo apt install -y git
git clone https://github.com/Hypernimtz/Idle-Hunter-Bot.git
bash Idle-Hunter-Bot/tools/pi_host_setup.sh
```

The script installs the bot as a service, offers to move the data off the panel, and pulls tested updates from GitHub every 5 minutes. First set the repository variable `PI_DEPLOY` = `true` so GitHub stops deploying to the panel. Logs: `journalctl -u idle-hunter -f`.

For a copy of the data, twice a day, in a **private** GitHub repository, run `bash Idle-Hunter-Bot/tools/pi_backup_setup.sh` afterwards. To restore, stop the bot (`sudo systemctl stop idle-hunter`), copy a file from `backups/` over `idle_hunter.db`, copy the files from the `backups/files-<day>` folder with the same date next to it, delete `idle_hunter.db-wal` and `-shm`, and start it again. `token.env` is not in the backup, so keep your own copy. On a new Pi, put the restored files in place before running `pi_host_setup.sh`, and reset the bot's token so an old copy can't run at the same time.

To keep the host and only deploy from the Pi, run `tools/pi_setup.sh` instead.

---

## 🗄️ Data & Storage

| File | Purpose |
|---|---|
| `idle_hunter.db` | Main SQLite database — all user and tribe data |
| `config.json` | Maintenance settings, dev mail, and update log |
| `lottery.json` | Current lottery pool, tickets, and last winner |
| `token.env` | Bot token — never commit this |

---

## 📜 Rules

Use `/rules` in Discord to view the full list of rules. Key points:

- No autoclickers, bots, or automation
- No exploiting bugs or glitches
- No real money trading
- No harassment or impersonation
- Follow Discord's Terms of Service at all times

---

## 🤝 Support

Join the support server for help, updates, and to see lottery winners:
[discord.gg/X9JzdxeS8p](https://discord.gg/X9JzdxeS8p)

---

*© Idle Hunter — All rights reserved.*
