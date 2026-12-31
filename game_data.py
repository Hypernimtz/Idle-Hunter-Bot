"""
game_data.py — All static game content: biomes, animals, tools, ammo,
vehicles, boosts, colors, achievements, badges, tips, and command IDs.

Does NOT import from bot.py or backend.py.
Discord is imported only for Color constants.
"""

import discord, random, string, datetime, re
from datetime import datetime, timezone

def today_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


# ═════════════════════════════════════════════════════════════════════════
# EMOJI  ·  SINGLE SOURCE OF TRUTH
# ═════════════════════════════════════════════════════════════════════════
# Every custom emoji the bot uses is defined ONCE here. To change an emoji
# (new id, point it elsewhere, or swap to a plain-unicode fallback), edit its
# value in this dict and nowhere else — BIOME_EMOJIS, RARITY_ICONS,
# TRIBE_EMOJIS, USER_EMOJIS, UPGRADE_EMOJI and the /menu options
# are all built from it further down.
#
# Format: "<:name:id>" for a custom emoji, or just "🐾" for plain unicode.

EMOJI = {
    # ── Biomes ────────────────────────────────────────────────
    "village":            "<:village:1545568997565800529>",
    "forest":             "<:forest:1545568996005249205>",
    "woods":              "<:woods:1545568994529120416>",
    "small_desert":       "<:small_desert:1545568992826236939>",
    "sunken_coast":       "<:sunken_coast:1546352080770564246>",
    "tundra":             "<:tundra:1545568990657519676>",
    "jungle":             "<:jungle:1545568989323731084>",
    "swamp":              "<:swamp:1545568987914575983>",
    "volcanic_highlands": "<:volcanic_highlands:1545569995688255618>",
    "cursed_ruins":       "<:cursed_ruins:1545568986865999963>",
    "rainbow":            "<:rainbow:1545568985465225327>",
    "abyssal_depths":     "<:abyssal_depths:1545568984131178506>",
    "celestial_peaks":    "<:celestial_peaks:1545568982629883986>",

    # ── One sign per meaning (docs/EMOJI_GUIDE.md has the whole table) ──
    "crown":              "👑",   # holds a region today
    "new":                "🆕",   # the player never had this before
    "gold_star":          "⭐",   # a star the player earned (a region done in Explore, a season lap)
    "explore":            "🧭",   # Explore Mode and its steps
    "souvenir":           "🎒",   # souvenirs and items to use
    "medal":              "🏅",   # discovery stamps
    "traveller":          "🧳",   # a visitor at the camp

    # ── Rarity ────────────────────────────────────────────────
    "rarity_common":      "<:Common_Rarity:1499983185105387590>",
    "rarity_uncommon":    "<:Uncommon_Rarity:1499983588236460032>",
    "rarity_rare":        "<:Rare_Rarity:1499983646973497344>",
    "rarity_epic":        "<:Epic_Rarity:1499983688304431266>",
    "rarity_legendary":   "<:Legendary_Rarity:1499983727936147547>",
    "rarity_mythic":      "<:Mythic_Rarity:1499983777923993732>",

    # ── Crafting crystals (shards use the rarity icons above) ──
    "crystal_common":     "<:common_crystal:1546362605214371881>",
    "crystal_uncommon":   "<:uncommon_crystal:1546362604044292116>",
    "crystal_rare":       "<:rare_crystal:1546362602849050634>",
    "crystal_epic":       "<:epic_crystal:1546362601590628452>",
    "crystal_legendary":  "<:legendary_crystal:1546362600030212148>",
    "crystal_mythic":     "<:mythic_crystal:1546362599095013376>",

    # ── Bot / stat icons ──────────────────────────────────────
    "upgrade":            "<:Upgrades:1545300062853402746>",
    "xp":                 "<:XP:1544879141156028558>",
    "levels":             "<:lvl:1545569013105426493>",
    "stats":              "<:Stats:1545295849448276041>",
    "luck":               "<:Luck:1544879017755418634>",
    "biome":              "<:Biome:1545295450712834118>",
    "cooldown":           "<:cooldown:1545569008072523847>",
    "level_up":           "<:Level_Up:1545300418525929552>",
    "profile":            "<:Profile:1544881489164902480>",
    "sell_boost":         "<:sell_boost:1545569009414705233>",
    "xp_boost":           "<:xp_boost:1545569010886774784>",
    "luck_boost":         "<:luck_boost:1545569011906125915>",

    # ── Currency ──────────────────────────────────────────────
    "gem":                "<:Gem:1544879711400890398>",
    "coin_sample":        "<:Currency_SAMPLE:1544879593599803402>",

    # ── Feature icons (menu / screen headers) ────────────────
    "settings":           "<:Settings:1545295653922537522>",
    "daily":              "<:Daily:1545296051739828234>",
    "quests":             "<:Quests:1545296208434561054>",
    "leaderboard":        "<:Leaderboard:1545296515092713493>",
    "new_notif":          "<:New_Notif:1545296680373452882>",
    "achievements":       "<:Achievement:1545299593758244864>",
    "bow":                "<:Bow:1545299720052678737>",
    "collection":         "<:Collection:1545300017819164722>",
    "equipment":          "<:Equipment:1545300191618269184>",
    "inventory":          "<:Inventory:1545300256139247707>",
    "key":                "<:Key:1545300311147675688>",
    "lock":               "<:Lock:1545300385248452638>",
    "mail":               "<:Mail:1545300476856373298>",
    "vip":                "<:VIP:1545301018412195850>",
    "list":               "<:List:1545301191515176971>",
    "prestige":           "<:Prestige:1545301302756778024>",
    "season_pass":        "<:Season_Pass:1545301442489880668>",
    "clock":              "<:Clock:1544880382988517376>",
    "crate_sample":       "<:crate_sample:1545568981547491368>",  # generic crate (fallback art)
    "idle_camp":          "<:idle_camp:1545578488197546086>",

    # ── Vehicles (key = "vehicle_" + name.lower().replace(" ","_")) ──
    "vehicle_trail_boots":   "<:boots:1552151667854540877>",
    "vehicle_bicycle":       "<:bicycle:1552151666772672542>",
    "vehicle_dirt_bike":     "<:motorcycle:1552151665497612348>",
    "vehicle_pickup_truck":  "<:pickup_truck:1552152598713475193>",
    "vehicle_4x4_offroader": "<:4x4_offroader:1552160131397980220>",
    "vehicle_rowboat":       "<:rowboat:1552152597215977512>",
    "vehicle_helicopter":    "<:helicopter:1552152595647438849>",
    "vehicle_horse":         "<:horse:1552152593877307413>",
    "vehicle_military_jeep": "<:jeep:1549918393015214270>",
    "vehicle_hovercraft":    "<:hovercraft:1552152592375742535>",
    "potion_bottle":         "<:potion_bottle:1552151589299429497>",

    # ── Trophy materials (key = "trophy_" + _slug(drop name)) ──
    "trophy_gold_threaded_feather":   "<:gold_threaded_feather:1549967955939295322>",
    "trophy_frost_matted_pelt":       "<:frost_matted_pelt:1549967954806833223>",
    "trophy_fire_gland_sac":          "<:fire_gland_sac:1549967953737425036>",
    "trophy_everburning_ember":       "<:everburning_ember:1549967952735117392>",
    "trophy_ember_eye_coal":          "<:ember_eye_coal:1549967951585607690>",
    "trophy_dripping_bridle":         "<:dripping_bridle:1549967950386045018>",
    "trophy_coffin_nail":             "<:coffin_nail:1549967949266157688>",
    "trophy_coarse_yowie_hair":       "<:coarse_yowie_hair:1549967947907473488>",
    "trophy_bronze_nose_ring":        "<:bronze_nose_ring:1549967946690863254>",
    "trophy_broken_hel_chain_link":   "<:broken_hel_chain_link:1549967945642287245>",
    "trophy_bottle_of_dragon_breath": "<:bottle_of_dragon_breath:1549967944442708060>",
    "trophy_bone_reef_lyre_string":   "<:bone_reef_lyre_string:1549967943289274529>",
    "trophy_black_cloud_wisp":        "<:black_cloud_wisp:1549967942119067708>",
    "trophy_billabong_tusk":          "<:billabong_tusk:1549967940798119996>",
    "trophy_barrel_thick_scale":      "<:barrel_thick_scale:1549967939321729174>",
    "trophy_barbed_tail_spine":       "<:barbed_tail_spine:1549967938084147210>",
    "trophy_grapnel_talon":           "<:grapnel_talon:1549967915120459886>",
    "trophy_hollow_fang":             "<:hollow_fang:1549967917523669053>",
    "trophy_immortal_head_tooth":     "<:immortal_head_tooth:1549967918761119844>",
    "trophy_jar_of_closet_shadow":    "<:jar_of_closet_shadow:1549967920057294930>",
    "trophy_kraken_ink_vial":         "<:kraken_ink_vial:1549967921046884402>",
    "trophy_loch_silt_sample":        "<:loch_silt_sample:1549967922250653696>",
    "trophy_matted_fur_tuft":         "<:matted_fur_tuft:1549967923471450174>",
    "trophy_petrified_troll_nose":    "<:petrified_troll_nose:1549967924817694751>",
    "trophy_petrifying_eye":          "<:petrifying_eye:1549967925933383721>",
    "trophy_primary_flight_quill":    "<:primary_flight_quill:1549967927103721623>",
    "trophy_reeking_wing_feather":    "<:reeking_wing_feather:1549967928282054667>",
    "trophy_silver_burned_fang":      "<:silver_burned_fang:1549967929607725106>",
    "trophy_six_fanged_collar":       "<:six_fanged_collar:1549967930719076372>",
    "trophy_snake_mane_scale":        "<:snake_mane_scale:1549967931985629224>",
    "trophy_stone_gaze_lens":         "<:stone_gaze_lens:1549967933147586642>",
    "trophy_vial_of_grave_dust":      "<:vial_of_grave_dust:1549967934330511360>",
    "trophy_webbed_claw":             "<:webbed_claw:1549967935655641168>",
    "trophy_weighing_scale_feather":  "<:weighing_scale_feather:1549967936788103219>",

    # ── Tribe ─────────────────────────────────────────────────
    "tribe":              "<:Tribe:1544881569792135198>",
    "tribe_members":      "<:Members:1545301250784886885>",
    "tribe_kick":         "<:tribe_kick:1545569000204013578>",
    "tribe_invite":       "<:tribe_invite:1545569006944133160>",
    "tribe_ban":          "<:tribe_ban:1545569001273303130>",
    "tribe_leave":        "<:tribe_leave:1545571276150542366>",
    "tribe_leader":       "<:Leader:1545300347617280120>",
    "tribe_officer":      "<:Officer:1545300510108688414>",
    "tribe_demote":       "<:tribe_demote:1545569003374645288>",
    "tribe_set_desc":     "<:tribe_set_desc:1545569004524015656>",
    "tribe_promote":      "<:tribe_promote:1545569002372202587>",
    "tribe_transfer":     "<:tribe_transfer:1545569005874708500>",


    # ── Animals ───────────────────────────────────────────────
    "animal_fallback":    "🐾",   # used for any animal with no emoji of its own

    # ── Tools ─────────────────────────────────────────────────
    # Keys are "tool_" + tool name lower-cased with spaces → underscores.
    "tool_bare_hands":      "<:barehands:1546251150368448623>",
    "tool_slingshot":       "<:slingshot:1546251170903892080>",
    "tool_hunting_knife":   "<:huntingknife:1546251158904119307>",
    "tool_spear":           "<:spear:1546251174733283348>",
    "tool_shortbow":        "<:shortbow:1546251168341303457>",
    "tool_longbow":         "<:longbow:1546251161353326772>",
    "tool_crossbow":        "<:crossbow:1546251153900183663>",
    "tool_musket":          "<:musket:1546251162620268614>",
    "tool_hunting_rifle":   "<:huntingrifle:1546251160141430946>",
    "tool_shotgun":         "<:shotgun:1546251169544802345>",
    "tool_sniper_rifle":    "<:sniperrifle:1546251172040679424>",
    "tool_tranq_gun":       "<:tranqgun:1546251176079655103>",
    "tool_plasma_caster":   "<:plasmacaster:1546251167045259294>",
    "tool_gravity_trap":    "<:gravitytrap:1546251156387405925>",
    "tool_soul_snare":      "<:soulsnare:1546251173529657514>",
    "tool_void_bow":        "<:voidbow:1546251178340257944>",
    "tool_celestial_lance": "<:celestiallance:1546251151408893982>",
    "tool_mythic_net":      "<:mythicnet:1546251164377686228>",
    "tool_dragon_cannon":   "<:dragoncannon:1546251155213000804>",
    "tool_cosmic_rpg":      "<:cosmicrpg:1546251152113532979>",
    "tool_nuke_launcher":   "<:nukelauncher:1546251165803483236>",

    # ── Ammo ──────────────────────────────────────────────────
    # Keys are "ammo_" + ammo name lower-cased with spaces → underscores.
    "ammo_wooden_arrow":     "<:woodenarrow:1546251096647794738>",
    "ammo_iron_arrow":       "<:ironarrow:1546251075831468112>",
    "ammo_enchanted_arrow":  "<:enchantedarrow:1546251067346526248>",
    "ammo_phantom_arrow":    "<:phantomarrow:1546251081510686860>",
    "ammo_crude_bolt":       "<:crudebolt:1546251065521868931>",
    "ammo_steel_bolt":       "<:steelbolt:1546251090322784307>",
    "ammo_gilded_bolt":      "<:gildedbolt:1546251073440714942>",
    "ammo_venom_bolt":       "<:venombolt:1546251092201832578>",
    "ammo_lead_ball":        "<:leadball:1546251077052145816>",
    "ammo_hollow_point":     "<:hollowpoint:1546251074808062052>",
    "ammo_silver_bullet":    "<:silverbullet:1546251086430470236>",
    "ammo_void_round":       "<:voidround:1546251093498138706>",
    "ammo_basic_tranq":      "<:basictranq:1546251061839536280>",
    "ammo_potent_tranq":     "<:potenttranq:1546251083868012584>",
    "ammo_exotic_serum":     "<:exoticserum:1546251070437724190>",
    "ammo_void_serum":       "<:voidserum:1546251094550642728>",
    "ammo_charged_cell":     "<:chargedcell:1546251063999336579>",
    "ammo_overcharged_cell": "<:overchargedcell:1546251080416108686>",
    "ammo_plasma_core":      "<:plasmacore:1546251082563457084>",
    "ammo_singularity_cell": "<:singularitycell:1546251087474856019>",
    "ammo_fractured_shard":  "<:fracturedshard:1546251071461269537>",
    "ammo_pure_shard":       "<:pureshard:1546251085180571699>",
    "ammo_void_shard":       "<:voidshard:1546251095603544235>",
    "ammo_eternal_shard":    "<:eternalshard:1546251069401862295>",
    "ammo_star_slug":        "<:starslug:1546251088565379164>",
    "ammo_nebula_round":     "<:nebularound:1546251078243455016>",
    "ammo_celestial_core":   "<:celestialcore:1546251063034912798>",
    "ammo_eternal_cosmos":   "<:eternalcosmos:1546251068055224412>",
    "ammo_nuke":             "<:nuke:1546251079354945577>",

    # ── Badges (gold / platinum tiers) ────────────────────────
    # Keyed "badge_<BADGES[key]['icon']>_gold" / "_plat".
    "badge_ammo_master_gold":         "<:ammo_master_gold:1546342864726925402>",
    "badge_ammo_master_plat":         "<:ammo_master_plat:1546342768245219328>",
    "badge_ammo_variety_gold":        "<:ammo_variety_gold:1546342865985081344>",
    "badge_blackjack_dealer_gold":    "<:blackjack_dealer_gold:1546342867268673576>",
    "badge_blackjack_dealer_plat":    "<:blackjack_dealer_plat:1546342769394712576>",
    "badge_coinflip_tosser_gold":     "<:coinflip_tosser_gold:1546342868577161276>",
    "badge_coinflip_tosser_plat":     "<:coinflip_tosser_plat:1546342770803744838>",
    "badge_crate_master_gold":        "<:crate_master_gold:1546342869583794227>",
    "badge_crate_master_plat":        "<:crate_master_plat:1546342772078805033>",
    "badge_daily_daily_gold":         "<:daily_daily_gold:1546342870766845982>",
    "badge_daily_daily_plat":         "<:daily_daily_plat:1546342773710528543>",
    "badge_events_completer_gold":    "<:events_completer_gold:1546342871852912780>",
    "badge_events_completer_plat":    "<:events_completer_plat:1546342775614869544>",
    "badge_game_master_gold":         "<:game_master_gold:1546342873312657408>",
    "badge_game_master_plat":         "<:game_master_plat:1546342776835285032>",
    "badge_legendary_hunter_gold":    "<:legendary_hunter_gold:1546342874478805032>",
    "badge_legendary_hunter_plat":    "<:legendary_hunter_plat:1546342777846104134>",
    "badge_leveler_gold":             "<:leveler_gold:1546342875569070131>",
    "badge_leveler_plat":             "<:leveler_plat:1546342779037421609>",
    "badge_lottery_winner_gold":      "<:lottery_winner_gold:1546342876789743656>",
    "badge_lottery_winner_plat":      "<:lottery_winner_plat:1546342781021192213>",
    "badge_prestige_master_gold":     "<:prestige_master_gold:1546342879213916200>",
    "badge_prestige_master_plat":     "<:prestige_master_plat:1546342782166237266>",
    "badge_roulette_spinner_gold":    "<:roulette_spinner_gold:1546342880732385340>",
    "badge_roulette_spinner_plat":    "<:roulette_spinner_plat:1546342783047041126>",
    "badge_rps_npc_gold":             "<:rps_npc_gold:1546342881801936956>",
    "badge_rps_npc_plat":             "<:rps_npc_plat:1546342784074653717>",
    "badge_slots_human_machine_gold": "<:slots_human_machine_gold:1546342882573688933>",
    "badge_slots_human_machine_plat": "<:slots_human_machine_plat:1546342785626542161>",
    "badge_xp_explosion_gold":        "<:xp_explosion_gold:1546342884020723774>",
    "badge_xp_explosion_plat":        "<:xp_explosion_plat:1546342787321167952>",
    # Special badges — admin-granted, no tiers.
    "badge_special_recon":            "<:special_recon_badge:1547379036769099778>",
    "badge_tester":                   "<:tester_badge:1547379022680563812>",
    "badge_bug_hunter":               "<:bug_hunter_badge:1547379006020657232>",

    # ── UI / status icons (replace bare unicode across the bot) ───
    "red_ball":            "<:red_ball:1547385227226259586>",       # 🔴  off / active-maintenance / burned
    "yellow_ball":         "<:yellow_ball:1547385226169425970>",    # 🟡  warning
    "green_ball":          "<:green_ball:1547384987618254938>",     # 🟢  on / normal / minted
    "dice":               "<:dice:1547384990554136738>",           # 🎲  gamble / dice
    "target":             "<:shot_on_target:1547384989031596183>", # 🎯  caught / catches-per-hunt
    "location_pin":       "<:destination_pin:1547384986297171978>",# 📍  you-are-here / region
    "flag":               "🚩",                                       # 🚩  tribe outpost holder
    "refresh":            "<:refresh_button:1547384984934031432>", # 🔄  refresh buttons
    "announcement":       "<:annoucement:1547384983440728097>",    # 📢  dev mail / updates
    "link":               "<:links:1547384981989359730>",          # 🔗  invite links
    "plane":              "<:plane:1547384980294869102>",           # ✈️  travel / transit
    "tip":                "<:tip:1547384978336120882>",             # 💡  tips / suggestions
    "trash":              "<:trash:1547384976683565116>",           # 🗑️  delete / clear
    "fire":               "<:fire:1547384975261704203>",            # 🔥  daily streak
    "gift":               "<:gift:1547384972778930216>",            # 🎁  gift mail
    "earth":              "<:earth:1549917823189516479>",           # 🌍  global / world events
    "check_mark":         "<:check_mark:1549917883809792172>",      # ✅  success / confirm
    "cross_mark":         "<:cross_mark:1549918397914157166>",      # ❌  error / deny
    "warning":            "<:warning:1549918396705935450>",         # ⚠️  warning / caution
    "jeep":               "<:jeep:1549918393015214270>",            # 🚙  vehicle
    "palette":            "<:palette:1545568998954111018>",         # 🎨  color picker
    "home":               "<:Home:1544949741211885568>",            # 🏠  menu / home nav

    # -- Awaiting custom art (2026-09-16 sweep) --------------------
    # Bare-unicode placeholders for every remaining inline emoji in the
    # bot. Design/upload real art and swap each value for "<:name:id>" --
    # nothing else needs to change, ph()/emoji()/emoji_partial() all pick
    # up the new art automatically. Ordered by how often each is used.
    "camping":                          "🏕",   # x25
    "package":                          "📦",   # x19
    "wrench":                           "🔧",   # x15
    "sparkles":                         "✨",   # x14
    "wolf":                             "🐺",   # x14
    "hammer":                           "🔨",   # x13
    "world_map":                        "🗺",   # x13
    "eagle":                            "🦅",   # x12
    "first_place_medal":                "🥇",   # x11
    "label":                            "🏷",   # x11
    "party_popper":                     "🎉",   # x10
    "minus":                            "➖",   # x10
    "bar_chart":                        "📊",   # x10
    "star":                             "★",   # x10
    "military_medal":                   "🎖",   # x10
    "impact":                           "💥",   # x9
    "test_tube":                        "🧪",   # x9
    "deer":                             "🦌",   # x9
    "snake":                            "🐍",   # x9
    "pistol":                           "🔫",   # x8
    "heart":                            "❤",   # x8
    "handshake":                        "🤝",   # x8
    "shield":                           "🛡",   # x8
    "siren":                            "🚨",   # x7
    "diamond_small":                    "🔸",   # x7
    "eyes":                             "👀",   # x7
    "raised_fist":                      "✊",   # x7
    "leopard":                          "🐆",   # x7
    "gear":                             "⚙",   # x6
    "chart_with_upwards_trend":         "📈",   # x6
    "triangle_up":                      "🔼",   # x6
    "equals":                           "🟰",   # x6
    "bear":                             "🐻",   # x6
    "fish":                             "🐟",   # x6
    "goat":                             "🐐",   # x6
    "ogre":                             "👹",   # x5
    "fox":                              "🦊",   # x5
    "diamond_blue":                     "🔷",   # x5
    "adhesive_bandage":                 "🩹",   # x5
    "scroll":                           "📜",   # x5
    "person":                           "👤",   # x5
    "slot_machine":                     "🎰",   # x5
    "weather_showers":                  "🌦",   # x5
    "rocket":                           "🚀",   # x5
    "chipmunk":                         "🐿",   # x5
    "dollar":                           "💲",   # x4
    "duck":                             "🦆",   # x4
    "sports_medal":                     "🏅",   # x4
    "upwards_black_arrow":              "⬆",   # x4
    "stopwatch":                        "⏱",   # x4
    "glowing_star":                     "🌟",   # x4
    "adult":                            "🧑",   # x4
    "hammer_and_wrench":                "🛠",   # x4
    "firecracker":                      "🧨",   # x4
    "toolbox":                          "🧰",   # x4
    "four_leaf_clover":                 "🍀",   # x4
    "books":                            "📚",   # x4
    "broom":                            "🧹",   # x4
    "recycle":                          "♻",   # x4
    "bird":                             "🐦",   # x4
    "rooster":                          "🐓",   # x4
    "lizard":                           "🦎",   # x4
    "seal":                             "🦭",   # x4
    "shark":                            "🦈",   # x4
    "skull_and_crossbones":             "☠",   # x3
    "bank":                             "🏦",   # x3
    "bread":                            "🍞",   # x3
    "second_place_medal":               "🥈",   # x3
    "third_place_medal":                "🥉",   # x3
    "cheering_megaphone":               "📣",   # x3
    "runner":                           "🏃",   # x3
    "dash":                             "💨",   # x3
    "anger":                            "💢",   # x3
    "square_white":                     "⬜",   # x3
    "globe_with_meridians":             "🌐",   # x3
    "circle_black":                     "⚫",   # x3
    "group":                            "👥",   # x3
    "hourglass_with_flowing_sand":      "⏳",   # x3
    "clipboard":                        "📋",   # x3
    "banknote_with_dollar_sign":        "💵",   # x3
    "money_with_wings":                 "💸",   # x3
    "search":                           "🔍",   # x3
    "badger":                           "🦡",   # x3
    "boar":                             "🐗",   # x3
    "turtle":                           "🐢",   # x3
    "crocodile":                        "🐊",   # x3
    "squid":                            "🦑",   # x3
    "high_voltage_sign":                "⚡",   # x3
    "milky_way":                        "🌌",   # x3
    "calendar":                         "📅",   # x2
    "waving_black_flag":                "🏴",   # x2
    "ballot_box":                       "🗳",   # x2
    "anchor":                           "⚓",   # x2
    "compass":                          "🧭",   # x2
    "wilted_flower":                    "🥀",   # x2
    "plus":                             "➕",   # x2
    "telescope":                        "🔭",   # x2
    "skull":                            "💀",   # x2
    "mailbox":                          "📬",   # x2
    "triangle_down":                    "🔽",   # x2
    "circle_white":                     "⚪",   # x2
    "raised_hand_with_fingers_splayed": "🖐",   # x2
    "victory_hand":                     "✌",   # x2
    "seedling":                         "🌱",   # x2
    "memo":                             "📝",   # x2
    "crossed_swords":                   "⚔",   # x2
    "stop_square":                      "⏹",   # x2
    "x_mark":                           "✖",   # x2
    "sleeping_symbol":                  "💤",   # x2
    "black_question_mark_ornament":     "❓",   # x2
    "rabbit":                           "🐇",   # x2
    "owl":                              "🦉",   # x2
    "cat":                              "🐈",   # x2
    "scorpion":                         "🦂",   # x2
    "whale":                            "🐋",   # x2
    "bison":                            "🦬",   # x2
    "monkey":                           "🐒",   # x2
    "orangutan":                        "🦧",   # x2
    "dodo":                             "🦤",   # x2
    "dog":                              "🐕",   # x2
    "flamingo":                         "🦩",   # x2
    "blowfish":                         "🐡",   # x2
    "ox":                               "🐂",   # x2
    "cyclone":                          "🌀",   # x2
    "spider_web":                       "🕸",   # x2
    "moon_new":                         "🌑",   # x2
    "dragon":                           "🐉",   # x2
    "wood":                             "🪵",   # x2
    "statue":                           "🗿",   # x2
    "horse_head":                       "🐴",   # x2
    "shooting_star":                    "🌠",   # x2
    "baguette_bread":                   "🥖",   # x1
    "notebook":                         "📓",   # x1
    "diving_mask":                      "🤿",   # x1
    "clapper_board":                    "🎬",   # x1
    "face_sweat":                       "😰",   # x1
    "fist_punch":                       "👊",   # x1
    "leg":                              "🦵",   # x1
    "face_triumph":                     "😤",   # x1
    "cherries":                         "🍒",   # x1
    "lemon":                            "🍋",   # x1
    "bell":                             "🔔",   # x1
    "video_game":                       "🎮",   # x1
    "robot_face":                       "🤖",   # x1
    "bug":                              "🐛",   # x1
    "search_alt":                       "🔎",   # x1
    "chart_with_downwards_trend":       "📉",   # x1
    "open_file_folder":                 "📂",   # x1
    "square_black":                     "⬛",   # x1
    "rat":                              "🐀",   # x1
    "skunk":                            "🦨",   # x1
    "raccoon":                          "🦝",   # x1
    "otter":                            "🦦",   # x1
    "moose":                            "🫎",   # x1
    "mouse":                            "🐭",   # x1
    "lobster":                          "🦞",   # x1
    "dolphin":                          "🐬",   # x1
    "pig":                              "🐖",   # x1
    "hedgehog":                         "🦔",   # x1
    "tiger":                            "🐅",   # x1
    "kangaroo":                         "🦘",   # x1
    "spiral_shell":                     "🐚",   # x1
    "shrimp":                           "🦐",   # x1
    "peacock":                          "🦚",   # x1
    "panda":                            "🐼",   # x1
    "palms_up":                         "🤲",   # x1
    "boomerang":                        "🪃",   # x1
    "knife":                            "🔪",   # x1
    "dagger":                           "🗡",   # x1
    "syringe":                          "💉",   # x1
    "rain_cloud":                       "🌧",   # x1
    "sun":                              "☀",   # x1
    "evergreen_tree":                   "🌲",   # x1
    "herb":                             "🌿",   # x1
    "national_park":                    "🏞",   # x1
    "drop_of_blood":                    "🩸",   # x1
    "speaker":                          "🔊",   # x1
    "tent":                             "⛺",   # x1
    "feather":                          "🪶",   # x1
    "door":                             "🚪",   # x1
    "water_wave":                       "🌊",   # x1
    "person_climbing":                  "🧗",   # x1
    "footprints":                       "👣",   # x1
    "levitate":                         "🕴",   # x1
    "safety_vest":                      "🦺",   # x1
    "palm_down":                        "🫳",   # x1
    "sauropod":                         "🦕",   # x1
    "horse":                            "🐎",   # x1
    "vampire":                          "🧛",   # x1
    "lion":                             "🦁",   # x1
    "dog_alt":                          "🐶",   # x1
    "octopus":                          "🐙",   # x1
    "merperson":                        "🧜",   # x1
    "female":                           "♀",   # x1
    "snowflake":                        "❄",   # x1
    "dragon_head":                      "🐲",   # x1
    "zombie":                           "🧟",   # x1
    "crystal_ball":                     "🔮",   # x1
    "ghost":                            "👻",   # x1
    "pushpin":                          "📌",   # x1
    "nut_and_bolt":                     "🔩",   # x1
    "yellow_heart":                     "💛",   # x1
    "radio_button":                     "🔘",   # x1
    "moon_full":                        "🌕",   # x1
    "pill":                             "💊",   # x1
    "microscope":                       "🔬",   # x1
    "battery":                          "🔋",   # x1
    "hole":                             "🕳",   # x1
    "circle_purple":                    "🟣",   # x1
    "bomb":                             "💣",   # x1
    "hiking_boot":                      "🥾",   # x1
    "bicycle":                          "🚲",   # x1
    "racing_motorcycle":                "🏍",   # x1
    "canoe":                            "🛶",   # x1
    "helicopter":                       "🚁",   # x1
    "pickup_truck":                     "🛻",   # x1
    "alarm_clock":                      "⏰",   # x1
    "helmet":                           "⛑",   # x1

    # ── Playing cards (blackjack / high-low) — key = "<suit>_<rank>" ──
    # rank: 2..10 | jack | queen | king | ace   ·   NOTE: clubs_queen not yet uploaded.
    "spades_2":     "<:spades_2:1547399097521283112>",
    "spades_3":     "<:spades_3:1547399101186973716>",
    "spades_4":     "<:spades_4:1547399103229730867>",
    "spades_5":     "<:spades_5:1547399104508854392>",
    "spades_6":     "<:spades_6:1547399105884463200>",
    "spades_7":     "<:spades_7:1547399109114069062>",
    "spades_8":     "<:spades_8:1547399110187950191>",
    "spades_9":     "<:spades_9:1547399112394145912>",
    "spades_10":    "<:spades_10:1547399115069988884>",
    "spades_jack":  "<:spades_jack:1547399000540586014>",
    "spades_queen": "<:spades_queen:1547399002994245703>",
    "spades_king":  "<:spades_king:1547399001865986160>",
    "spades_ace":   "<:spades_ace:1547398999332356116>",
    "hearts_2":     "<:hearts_2:1547399075660431450>",
    "hearts_3":     "<:hearts_3:1547399078218834021>",
    "hearts_4":     "<:hearts_4:1547399079775047761>",
    "hearts_5":     "<:hearts_5:1547399080869888010>",
    "hearts_6":     "<:hearts_6:1547399083516371014>",
    "hearts_7":     "<:hearts_7:1547399085361995867>",
    "hearts_8":     "<:hearts_8:1547399086951374928>",
    "hearts_9":     "<:hearts_9:1547399088318713986>",
    "hearts_10":    "<:hearts_10:1547399089371619388>",
    "hearts_jack":  "<:hearts_jack:1547399091556843581>",
    "hearts_queen": "<:hearts_queen:1547399094790656070>",
    "hearts_king":  "<:hearts_king:1547399093125517392>",
    "hearts_ace":   "<:hearts_ace:1547399090550214666>",
    "diamonds_2":     "<:diamonds_2:1547399044140240998>",
    "diamonds_3":     "<:diamonds_3:1547399045394341941>",
    "diamonds_4":     "<:diamonds_4:1547399058442813501>",
    "diamonds_5":     "<:diamonds_5:1547399059617095680>",
    "diamonds_6":     "<:diamonds_6:1547399062628737044>",
    "diamonds_7":     "<:diamonds_7:1547399063614267465>",
    "diamonds_8":     "<:diamonds_8:1547399064600182787>",
    "diamonds_9":     "<:diamonds_9:1547399065875124285>",
    "diamonds_10":    "<:diamonds_10:1547399066827235349>",
    "diamonds_jack":  "<:diamonds_jack:1547399069587079198>",
    "diamonds_queen": "<:diamonds_queen:1547399074372657245>",
    "diamonds_king":  "<:diamonds_king:1547399072292540416>",
    "diamonds_ace":   "<:diamonds_ace:1547399068257489018>",
    "clubs_2":     "<:clubs_2:1547399017841958933>",
    "clubs_3":     "<:clubs_3:1547399020622913566>",
    "clubs_4":     "<:clubs_4:1547399021902037043>",
    "clubs_5":     "<:clubs_5:1547399024703963206>",
    "clubs_6":     "<:clubs_6:1547399026398339173>",
    "clubs_7":     "<:clubs_7:1547399027824394250>",
    "clubs_8":     "<:clubs_8:1547399035369951282>",
    "clubs_9":     "<:clubs_9:1547399036540289146>",
    "clubs_10":    "<:clubs_10:1547399037916028938>",
    "clubs_jack":  "<:clubs_jack:1547399040281608203>",
    "clubs_queen": "<:clubs_queen:1547399042924027904>",
    "clubs_king":  "<:clubs_king:1547399041690894336>",
    "clubs_ace":   "<:clubs_ace:1547399038947688499>",
    "card_back":   "<:cards_back:1547402118879772835>",   # 🂠 blackjack hole card

    # ── Misc feature icons ───────────────────────────────────
    "shop":        "<:shop:1547402777909788813>",           # 🏪 / 🛒 shop headers & menu

    # ── Crate tiers (auto-wired into CRATE_TIERS[*]["emoji"]; no rare art yet) ──
    "common_crate":     "<:common_crate:1547405242046484520>",
    "uncommon_crate":   "<:uncommon_crate:1547405240687525898>",
    "rare_crate":       "<:rare_crate:1547407260043452447>",
    "epic_crate":       "<:epic_crate:1547405239542358036>",
    "legendary_crate":  "<:legendary_crate:1547405238422736998>",
    "mythic_crate":     "<:mythic_crate:1547405236925239366>",

    # ── Gemstones (decorative crate-open bonus, per rarity) ──
    "common_gemstone":    "<:common_gemstone:1547405235679395880>",
    "uncommon_gemstone":  "<:uncommon_gemstone:1547405234161057885>",
    "rare_gemstone":      "<:rare_gemstone:1547405232550453329>",
    "epic_gemstone":      "<:epic_gemstone:1547405230818459728>",
    "legendary_gemstone": "<:legendary_gemstone:1547405228050087986>",
    "mythic_gemstone":    "<:mythic_gemstone:1547405226242474014>",

    # ── Green percentage bar (10 slots · 5% resolution) ────────
    # left/middle/right join full 10%-slots into one seamless pill;
    # whole = a single full 10% slot standing alone; half_whole = a
    # single 5% slot standing alone; half_right = +5% capping off a
    # bar that already has full slots before it. See _pct_bar().
    "green_bar_left":       "<:green_bar_left:1548098249825583184>",
    "green_bar_middle":     "<:green_bar_middle:1548098251478011904>",
    "green_bar_right":      "<:green_bar_right:1548098247619387505>",
    "green_bar_whole":      "<:green_bar_whole:1548100716164419766>",
    "green_bar_half_right": "<:green_bar_half_right:1548101134294581380>",
    "blank_icon":           "<:blank_icon:1549564556555194438>",
    "green_bar_half_whole": "<:green_bar_half_whole:1548101786127306914>",

    # ── Consumable items (2026-09-28) — unicode placeholders. Name an
    # uploaded emoji exactly like one of these keys and adopt_named_emojis()
    # picks it up automatically on the next bot restart (see that function's
    # docstring) — resync_item_emojis() then refreshes ITEMS/HEALING_ITEMS'
    # cached "emoji" fields from here, since those are built once at import
    # (before the bot has fetched its emoji list) and won't see this dict's
    # in-place update on their own.
    "smoke_bomb":       "💨",
    "ammo_pouch":       "🎒",
    "camp_rations":     "🍖",
    "gift_box":         "🎁",
    "iron_plating":     "🛡️",
    "hunters_stim":     "💉",
    "signal_flare":     "🔦",
    "bloodhound_scent": "🐾",
    "scent_lure":       "🧉",
    "fresh_tracks":     "👣",
    "danger_whistle":   "📯",
    "rare_bait":        "🪱",
    "trail_map":        "🗺️",
    "weather_vane":     "🌬️",
    "forge_coal":       "⚫",
    "lucky_hammer":     "🔨",
    "war_horn":         "📣",
    "haul_wagon":       "🛒",
    "scratch_pad":      "🎫",
    "d100":             "🔮",
    "red_potion":       "❤️",
    "old_compass":      "🧭",
    "bear_trap":        "🪤",
    "grappling_hook":   "🪝",
    "seed_bag":         "🌾",
    "golden_apple":     "🍏",
    "old_lantern":      "🏮",
    "beast_skull":      "🦴",
    "skeleton_key":     "🗝️",
    "dragon_egg":       "🥚",
    "emerald_ring":     "💍",
    "ruby_amulet":      "📿",
    "bandage":          "🩹",
    "first_aid_kit":    "🧰",
    "regen_tonic":      "🧪",
}

# Uploaded 2026-09-23 (application emoji, named exactly like the key).
EMOJI.update({
    "wrench":            "<:wrench:1552532678497275994>",
    "sparkles":          "<:sparkles:1552532677297705092>",
    "slot_machine":      "<:slot_machine:1552532676169441450>",
    "siren":             "<:siren:1552532674474942474>",
    "shield":            "<:shield:1552532672923046010>",
    "party_popper":      "<:party_popper:1552532671849177148>",
    "package":           "<:package:1552532670658121808>",
    "military_medal":    "<:military_medal:1552532668825079908>",
    "label":             "<:label:1552532667314995210>",
    "impact":            "<:impact:1552532665486540861>",
    "heart":             "<:heart:1552532664072802354>",
    "handshake":         "<:handshake:1552532662764314724>",
    "first_place_medal": "<:first_place_medal:1552532661409677342>",
    "eyes":              "<:eyes:1552532660331749376>",
    "diamond_small":     "<:diamond_small:1552532659203481751>",
})

# Animal + mythic-creature art uploaded 2026-09-25 (application emoji, named = slug of the
# animal's name; mythics are `myth_<slug>`). Wired via animal_emoji()/creature_emoji().
EMOJI.update({
# real animals
    "desert_jerboa": "<:desert_jerboa:1552881490059075584>",
    "willow_ptarmigan": "<:willow_ptarmigan:1552880548286828554>",
    "western_coyote": "<:western_coyote:1552880546743324702>",
    "virginia_opossum": "<:virginia_opossum:1552880545292099704>",
    "ural_owl": "<:ural_owl:1552880544046518303>",
    "tawny_owl": "<:tawny_owl:1552880542599356477>",
    "sun_bear": "<:sun_bear:1552880541173420042>",
    "striped_skunk": "<:striped_skunk:1552880539223068693>",
    "striped_hyena": "<:striped_hyena:1552880538338205726>",
    "striped_bass": "<:striped_bass:1552880536966533121>",
    "sand_cat": "<:sand_cat:1552880535557242961>",
    "saharan_horned_viper": "<:saharan_horned_viper:1552880534424916039>",
    "roe_deer": "<:roe_deer:1552880533107773560>",
    "ring_necked_pheasant": "<:ring_necked_pheasant:1552880531484450846>",
    "reticulated_python": "<:reticulated_python:1552880528477261854>",
    "red_kite": "<:red_kite:1552880526811996160>",
    "red_fox": "<:red_fox:1552880525411360839>",
    "red_deer": "<:red_deer:1552880524190810223>",
    "r_ppell_s_fox": "<:r_ppell_s_fox:1552880522487791709>",
    "pine_marten": "<:pine_marten:1552880520956878849>",
    "north_atlantic_humpback": "<:north_atlantic_humpback:1552880519228694558>",
    "nordic_wolverine": "<:nordic_wolverine:1552880517718999060>",
    "nordic_red_squirrel": "<:nordic_red_squirrel:1552880516120977488>",
    "mountain_reindeer": "<:mountain_reindeer:1552880514267086928>",
    "malayan_tapir": "<:malayan_tapir:1552880512945750016>",
    "brown_bear": "<:brown_bear:1552880474697900052>",
    "capercaillie": "<:capercaillie:1552880475490623639>",
    "clouded_leopard": "<:clouded_leopard:1552880477634035782>",
    "common_raccoon": "<:common_raccoon:1552880478904651886>",
    "cottontail_rabbit": "<:cottontail_rabbit:1552880480158879795>",
    "crab_eating_macaque": "<:crab_eating_macaque:1552880481731747850>",
    "deathstalker_scorpion": "<:deathstalker_scorpion:1552880483090825286>",
    "desert_monitor": "<:desert_monitor:1552880484323688458>",
    "dorcas_gazelle": "<:dorcas_gazelle:1552880485544361984>",
    "douglas_squirrel": "<:douglas_squirrel:1552880487268098068>",
    "egyptian_vulture": "<:egyptian_vulture:1552880488740552714>",
    "eurasian_badger": "<:eurasian_badger:1552880490116022362>",
    "eurasian_boar": "<:eurasian_boar:1552880491391356988>",
    "eurasian_elk": "<:eurasian_elk:1552880492737601647>",
    "eurasian_lynx": "<:eurasian_lynx:1552880494318854144>",
    "european_bison": "<:european_bison:1552880496470523985>",
    "european_hare": "<:european_hare:1552880497795932235>",
    "golden_jackal": "<:golden_jackal:1552880499641286806>",
    "grey_wolf": "<:grey_wolf:1552880503311433800>",
    "harbor_porpoise": "<:harbor_porpoise:1552880504536301699>",
    "harbor_seal": "<:harbor_seal:1552880505836273755>",
    "house_sparrow": "<:house_sparrow:1552880507182649354>",
    "japanese_serow": "<:japanese_serow:1552880508508049418>",
    "king_cobra": "<:king_cobra:1552880509808541867>",
    "leatherback_turtle": "<:leatherback_turtle:1552880511305646110>",
    "perentie": "<:perentie:1552880430544322560>",
    "pindos_bear": "<:pindos_bear:1552880431752417310>",
    "queen_conch": "<:queen_conch:1552880434092712008>",
    "red_kangaroo": "<:red_kangaroo:1552880436424867840>",
    "red_panda": "<:red_panda:1552880437532164187>",
    "saltwater_crocodile": "<:saltwater_crocodile:1552880439683977236>",
    "scarlet_ibis": "<:scarlet_ibis:1552880440879095808>",
    "southern_cassowary": "<:southern_cassowary:1552880442191913061>",
    "sunda_pangolin": "<:sunda_pangolin:1552880443567640586>",
    "syrian_brown_bear": "<:syrian_brown_bear:1552880445279047760>",
    "tibetan_brown_bear": "<:tibetan_brown_bear:1552880447288250438>",
    "wedge_tailed_eagle": "<:wedge_tailed_eagle:1552880448592543826>",
    "west_indian_manatee": "<:west_indian_manatee:1552880450328985700>",
    "wild_yak": "<:wild_yak:1552880453252288542>",
    "addax_antelope": "<:addax_antelope:1552880455320342559>",
    "alpine_marmot": "<:alpine_marmot:1552880456607731824>",
    "american_crow": "<:american_crow:1552880457891323954>",
    "atlantic_bluefin_tuna": "<:atlantic_bluefin_tuna:1552880459652931664>",
    "atlantic_cod": "<:atlantic_cod:1552880460982648882>",
    "atlantic_herring": "<:atlantic_herring:1552880462505054248>",
    "black_grouse": "<:black_grouse:1552880464857931816>",
    "black_tailed_deer": "<:black_tailed_deer:1552880467177373756>",
    "blue_lobster": "<:blue_lobster:1552880471053176832>",
    "blue_shark": "<:blue_shark:1552880472323792947>",
    "bornean_orangutan": "<:bornean_orangutan:1552880473523625994>",
    "emu": "<:emu:1552880378992394240>",
    "frilled_lizard": "<:frilled_lizard:1552880380036522025>",
    "giant_red_shrimp": "<:giant_red_shrimp:1552880381261250580>",
    "giant_squid": "<:giant_squid:1552880383736021102>",
    "grecian_boar": "<:grecian_boar:1552880385686511747>",
    "grecian_jackal": "<:grecian_jackal:1552880386894209085>",
    "grecian_wolf": "<:grecian_wolf:1553221534317805679>",
    "green_iguana": "<:green_iguana:1552880389083897877>",
    "griffon_vulture": "<:griffon_vulture:1552880390262493235>",
    "gulper_eel": "<:gulper_eel:1552880391658938398>",
    "hawksbill_turtle": "<:hawksbill_turtle:1552880392934137979>",
    "hermann_s_tortoise": "<:hermann_s_tortoise:1552880396058759219>",
    "himalayan_griffon": "<:himalayan_griffon:1552880399011545098>",
    "himalayan_marmot": "<:himalayan_marmot:1552880400643137667>",
    "himalayan_monal": "<:himalayan_monal:1552880402668986438>",
    "himalayan_snow_leopard": "<:himalayan_snow_leopard:1552880403893985330>",
    "himalayan_tahr": "<:himalayan_tahr:1552880405135499274>",
    "indochinese_tiger": "<:indochinese_tiger:1552880406599045130>",
    "inland_taipan": "<:inland_taipan:1552880407756800050>",
    "jamaican_boa": "<:jamaican_boa:1552880409052979301>",
    "kri_kri_goat": "<:kri_kri_goat:1552880410269323284>",
    "lanternfish": "<:lanternfish:1552880421954658364>",
    "mediterranean_monk_seal": "<:mediterranean_monk_seal:1552880425645641739>",
    "mediterranean_sperm_whale": "<:mediterranean_sperm_whale:1552880427423760466>",
    "olympian_eagle": "<:olympian_eagle:1552880428904611961>",
    "dingo": "<:dingo:1552880377507356732>",
    "aegean_vulture": "<:aegean_vulture:1552880339360153641>",
    "anatolian_golden_eagle": "<:anatolian_golden_eagle:1552880341046526135>",
    "anatolian_ground_squirrel": "<:anatolian_ground_squirrel:1552880342933835777>",
    "anatolian_leopard": "<:anatolian_leopard:1552880344758222979>",
    "balkan_lynx": "<:balkan_lynx:1552880346268434542>",
    "bearded_vulture": "<:bearded_vulture:1552880347954417724>",
    "bezoar_ibex": "<:bezoar_ibex:1552880349501980673>",
    "bharal": "<:bharal:1552880355890036837>",
    "blackmouth_catshark": "<:blackmouth_catshark:1552880357282414724>",
    "blue_marlin": "<:blue_marlin:1552880358679388190>",
    "bluntnose_sixgill_shark": "<:bluntnose_sixgill_shark:1552880361241976892>",
    "caracal": "<:caracal:1552880362844196885>",
    "caribbean_flamingo": "<:caribbean_flamingo:1552880364337234041>",
    "caribbean_reef_shark": "<:caribbean_reef_shark:1552880365926879383>",
    "chukar_partridge": "<:chukar_partridge:1552880367122518076>",
    "colossal_squid": "<:colossal_squid:1552880368519086141>",
    "common_fangtooth": "<:common_fangtooth:1552880370721235034>",
    "common_wombat": "<:common_wombat:1552880372037980280>",
    "cuban_crocodile": "<:cuban_crocodile:1552880373979947078>",
    "deep_sea_anglerfish": "<:deep_sea_anglerfish:1552880375863189554>",
# mythic creatures
    "myth_zombie": "<:myth_zombie:1553221180239118437>",
    "myth_yowie": "<:myth_yowie:1553221177428676679>",
    "myth_yeti": "<:myth_yeti:1553221174589132931>",
    "myth_werewolf": "<:myth_werewolf:1553221171976077372>",
    "myth_vampires": "<:myth_vampires:1553221168855777311>",
    "myth_troll": "<:myth_troll:1553221165915443211>",
    "myth_sirens": "<:myth_sirens:1553221161578668132>",
    "myth_sea_serpent_of_cape_ann": "<:myth_sea_serpent_of_cape_ann:1553221158621552801>",
    "myth_scylla": "<:myth_scylla:1553221155702312960>",
    "myth_roc": "<:myth_roc:1553221150002126888>",
    "myth_phoenix": "<:myth_phoenix:1553221147305447534>",
    "myth_nue": "<:myth_nue:1553221144314912780>",
    "myth_minotaur": "<:myth_minotaur:1553221142049718352>",
    "myth_manticore": "<:myth_manticore:1553221139080290364>",
    "myth_loch_ness_monster": "<:myth_loch_ness_monster:1553221135603073086>",
    "myth_kraken": "<:myth_kraken:1553221132851871774>",
    "myth_kelpie": "<:myth_kelpie:1553221128921817208>",
    "myth_hydra": "<:myth_hydra:1553221125797052456>",
    "myth_hippogriff": "<:myth_hippogriff:1553221121963462697>",
    "myth_harpies": "<:myth_harpies:1553221118817476618>",
    "myth_grindylow": "<:myth_grindylow:1553221115281932329>",
    "myth_griffin": "<:myth_griffin:1553221112802844752>",
    "myth_gorgon": "<:myth_gorgon:1553221110089392158>",
    "myth_garm": "<:myth_garm:1553221106817831024>",
    "myth_ammut": "<:myth_ammut:1553221076643745922>",
    "myth_bigfoot": "<:myth_bigfoot:1553221079969960016>",
    "myth_black_dog": "<:myth_black_dog:1553221082658504784>",
    "myth_bogeyman": "<:myth_bogeyman:1553221085611171891>",
    "myth_bunyip": "<:myth_bunyip:1553221087750524949>",
    "myth_cerberus": "<:myth_cerberus:1553221090468171807>",
    "myth_chimera": "<:myth_chimera:1553221093354111046>",
    "myth_chupacabra": "<:myth_chupacabra:1553221095950262364>",
    "myth_cockatrice": "<:myth_cockatrice:1553221098785603644>",
    "myth_dragon": "<:myth_dragon:1553221101553844234>",
})

# UI/icon art uploaded 2026-09-26 (application emoji; each name is an existing registry key
# that was a bare-unicode placeholder — 83 swapped to real art).
EMOJI.update({
    "milky_way": "<:milky_way:1553524213552517293>",
    "microscope": "<:microscope:1553524211937706074>",
    "levitate": "<:levitate:1553524210503254217>",
    "lemon": "<:lemon:1553524209156882502>",
    "leg": "<:leg:1553524207986417765>",
    "hole": "<:hole:1553524206795362355>",
    "high_voltage_sign": "<:high_voltage_sign:1553524205549789314>",
    "herb": "<:herb:1553524204350214176>",
    "helmet": "<:helmet:1553524203121156127>",
    "hedgehog": "<:hedgehog:1553524201539772507>",
    "hammer_and_wrench": "<:hammer_and_wrench:1553524199887212605>",
    "hammer": "<:hammer:1553524198239113276>",
    "footprints": "<:footprints:1553524196817244250>",
    "fist_punch": "<:fist_punch:1553524195227467877>",
    "firecracker": "<:firecracker:1553524193826439390>",
    "female": "<:female:1553524192320692274>",
    "face_triumph": "<:face_triumph:1553524191092019340>",
    "face_sweat": "<:face_sweat:1553524189867155567>",
    "equals": "<:equals:1553524187887304774>",
    "duck": "<:duck:1553524185106612416>",
    "drop_of_blood": "<:drop_of_blood:1553524183751991346>",
    "door": "<:door:1553524182514540686>",
    "dodo": "<:dodo:1553524181436600360>",
    "dash": "<:dash:1553524180169793616>",
    "cyclone": "<:cyclone:1553524175736676463>",
    "telescope": "<:telescope:1553524138336059523>",
    "third_place_medal": "<:third_place_medal:1553524139674050680>",
    "triangle_down": "<:triangle_down:1553524141012029572>",
    "victory_hand": "<:victory_hand:1553524142261801051>",
    "waving_black_flag": "<:waving_black_flag:1553524143461236757>",
    "weather_showers": "<:weather_showers:1553524144929247283>",
    "wilted_flower": "<:wilted_flower:1553524146498183218>",
    "wood": "<:wood:1553524148087689226>",
    "adhesive_bandage": "<:adhesive_bandage:1553524149484388474>",
    "anger": "<:anger:1553524150864453704>",
    "animal_fallback": "<:animal_fallback:1553524152487510196>",
    "baguette_bread": "<:baguette_bread:1553524153858916402>",
    "ballot_box": "<:ballot_box:1553524155801141309>",
    "bank": "<:bank:1553524157545717831>",
    "black_question_mark_ornament": "<:black_question_mark_ornament:1553524159315714108>",
    "blowfish": "<:blowfish:1553524160754491392>",
    "boomerang": "<:boomerang:1553524161954193549>",
    "bread": "<:bread:1553524163623518368>",
    "broom": "<:broom:1553524164705648731>",
    "cherries": "<:cherries:1553524165775069194>",
    "circle_black": "<:circle_black:1553524167213846588>",
    "circle_purple": "<:circle_purple:1553524168677531728>",
    "circle_white": "<:circle_white:1553524170216833085>",
    "crossed_swords": "<:crossed_swords:1553524171592695879>",
    "crystal_ball": "<:crystal_ball:1553524174222262392>",
    "pill": "<:pill:1553524100310376558>",
    "plus": "<:plus:1553524101774180374>",
    "radio_button": "<:radio_button:1553524102994600018>",
    "rain_cloud": "<:rain_cloud:1553524104315801650>",
    "raised_fist": "<:raised_fist:1553524105645654258>",
    "raised_hand_with_fingers_splayed": "<:raised_hand_with_fingers_splayed:1553524106841034932>",
    "recycle": "<:recycle:1553524108052930742>",
    "robot_face": "<:robot_face:1553524110284300338>",
    "rocket": "<:rocket:1553524112188645396>",
    "runner": "<:runner:1553524113480613998>",
    "safety_vest": "<:safety_vest:1553524114201772103>",
    "search": "<:search:1553524115359539211>",
    "search_alt": "<:search_alt:1553524117125206056>",
    "second_place_medal": "<:second_place_medal:1553524118480097442>",
    "seedling": "<:seedling:1553524120120197120>",
    "shooting_star": "<:shooting_star:1553524121483350130>",
    "skull": "<:skull:1553524122917806160>",
    "skull_and_crossbones": "<:skull_and_crossbones:1553524124314370149>",
    "sleeping_symbol": "<:sleeping_symbol:1553524125484580914>",
    "snowflake": "<:snowflake:1553524126759649350>",
    "spider_web": "<:spider_web:1553524130219950260>",
    "square_black": "<:square_black:1553524132208185354>",
    "statue": "<:statue:1553524133919465595>",
    "stop_square": "<:stop_square:1553524135827742900>",
    "sun": "<:sun:1553524136964395059>",
    "minus": "<:minus:1553524087781851186>",
    "moon_full": "<:moon_full:1553524089468092546>",
    "moon_new": "<:moon_new:1553524091275976834>",
    "nut_and_bolt": "<:nut_and_bolt:1553524092748177428>",
    "otter": "<:otter:1553524094274904136>",
    "palm_down": "<:palm_down:1553524095650504824>",
    "palms_up": "<:palms_up:1553524097038688396>",
    "person_climbing": "<:person_climbing:1553524098326601738>",
})

# Aliases — reuse existing art for icons without dedicated emoji yet.
EMOJI["world_map"]      = EMOJI["biome"]         # 🗺 the global-map globe (<:Biome:…>)
EMOJI["lottery_ticket"] = EMOJI["season_pass"]   # 🎟 lottery
EMOJI["coinflip"]       = EMOJI["coin_sample"]   # 🪙 coinflip / "sell all"
EMOJI["money_bag"]      = EMOJI["coin_sample"]   # 💰 was a bare-unicode placeholder (2026-09-22)
EMOJI["compass"]        = EMOJI["location_pin"]   # 🧭 "pick a destination" → destination pin
EMOJI["trophy"]         = EMOJI["leaderboard"]   # 🏆 trophies / records
EMOJI["book"]           = EMOJI["collection"]    # 📖 help / tutorial / stats
_EMOJI_ALIASES = {"hp": "heart"}   # alias -> source, re-pointed by adopt_named_emojis()
EMOJI["hp"]             = EMOJI["heart"]         # ❤️ player/animal HP — was genuinely undefined, unlike
                                                  # the four above (this key never existed at all, so
                                                  # every `emoji("hp")` call was silently falling back to
                                                  # its own hardcoded "❤️" default every time)

# Single-codepoint glyphs whose DEFAULT presentation is text, not emoji (❤ ⚙ 🛡 …).
# Without U+FE0F Discord renders these as a small monochrome symbol — the registry
# stored them bare, which is why the HP heart looked like plain unicode text.
_TEXT_DEFAULT_GLYPHS = set("🏕🗺🏷🎖🛡⚙❤⬆⏱⏹⛑🖐✌♀☠☀❄♻⚔✖🏞🌦🌧🕸🕴🕳🗡🛠🗳🏍🐿")
for _k, _v in list(EMOJI.items()):
    if len(_v) == 1 and _v in _TEXT_DEFAULT_GLYPHS:
        EMOJI[_k] = _v + "️"

_EMOJI_RE = re.compile(r"^<(a?):([A-Za-z0-9_]+):(\d+)>$")

# Art uploaded 2026-09-29 (nine item designs + five badges). Explicit ids so they
# work without waiting on adopt-by-name.
_UPLOADED_2026_09_29 = {
    "weather_vane": "<:weather_vane:1554685180445200424>",
    "war_horn": "<:war_horn:1554685179111669850>",
    "signal_flare": "<:signal_flare:1554685177660182548>",
    "scent_lure": "<:scent_lure:1554685175915614238>",
    "rare_bait": "<:rare_bait:1554685174585892945>",
    "haul_wagon": "<:haul_wagon:1554685173315014676>",
    "danger_whistle": "<:danger_whistle:1554685172060913776>",
    "camp_rations": "<:camp_rations:1554685170702098452>",
    "badge_recruiter": "<:badge_recruiter:1554685168911122604>",
    "badge_master_recruiter": "<:badge_master_recruiter:1554685166985941094>",
    "badge_event_fox": "<:badge_event_fox:1554685154692300880>",
    "badge_event_duck": "<:badge_event_duck:1554685152246890536>",
    "badge_event_anchor": "<:badge_event_anchor:1554685150477029566>",
    "ammo_pouch": "<:ammo_pouch:1554685148837187697>",
}
EMOJI.update(_UPLOADED_2026_09_29)

# Keys that only have a unicode placeholder but can reuse existing custom art in
# the meantime. Unlike _EMOJI_ALIASES these are FALLBACKS: the moment art named
# after the key itself is uploaded, adopt_named_emojis() replaces the borrowed one.
# key -> existing custom key to borrow from
_EMOJI_FALLBACK_ART = {
    # consumables
    "smoke_bomb": "dash", "gift_box": "gift", "iron_plating": "shield",
    "hunters_stim": "ammo_basic_tranq", "bloodhound_scent": "animal_fallback",
    "trail_map": "world_map", "forge_coal": "circle_black", "lucky_hammer": "hammer",
    "scratch_pad": "season_pass", "bandage": "adhesive_bandage",
    "first_aid_kit": "equipment", "regen_tonic": "potion_bottle",
    # UI keys
    "camping": "idle_camp", "tent": "idle_camp", "gear": "settings",
    "bar_chart": "stats", "chart_with_upwards_trend": "stats",
    "person": "profile", "adult": "profile", "group": "tribe_members",
    "dollar": "coin_sample", "banknote_with_dollar_sign": "coin_sample",
    "money_with_wings": "coin_sample", "diamond_blue": "gem",
    "test_tube": "potion_bottle", "triangle_up": "upgrade",
    "stopwatch": "clock", "hourglass_with_flowing_sand": "clock",
    "star": "sparkles", "glowing_star": "sparkles", "sports_medal": "military_medal",
    "toolbox": "equipment", "four_leaf_clover": "luck",
    "books": "collection", "notebook": "collection", "open_file_folder": "collection",
    "scroll": "quests", "cheering_megaphone": "announcement", "speaker": "announcement",
    "globe_with_meridians": "earth", "calendar": "daily", "mailbox": "mail",
    "x_mark": "cross_mark", "bell": "new_notif",
    "video_game": "badge_game_master_gold", "bug": "badge_bug_hunter",
    # mythic-fight buttons (FIGHT_ACTIONS in app.py)
    "fight_punch": "fist_punch", "fight_kick": "leg",
    "fight_taunt": "face_triumph", "fight_flee": "runner", "fight_defend": "shield", "fight_shoot": "bow",
    "look_shop": "palette", "camp_visit": "fire", "tune_tool": "hammer",
    # animals that borrow a lookalike until their own picture is uploaded (docs/art-list.md)
    "british_grey_wolf": "grey_wolf", "scandinavian_wolf": "grey_wolf", "carpathian_wolf": "grey_wolf",
    "anatolian_wolf": "grecian_wolf", "anatolian_hyena": "striped_hyena",
    "nordic_brown_bear": "brown_bear", "carpathian_bear": "brown_bear",
    "boreal_lynx": "eurasian_lynx", "carpathian_lynx": "eurasian_lynx",
    "carpathian_red_deer": "red_deer", "carpathian_boar": "eurasian_boar",
}
# Signs the owner is still drawing (docs/art-list.md): a plain emoji until a picture with this name is uploaded.
for _bk, _bv in {"crown": "👑", "team_dog": "🐕", "camp_visit": "⛺", "mythic_trail": "🗺️", "tune_tool": "🔧",
                 "look_shop": "🎨", "hunt_picture": "📷"}.items():
    EMOJI.setdefault(_bk, _bv)
# Badge keys that had no registry entry at all (SPECIAL_BADGES referenced them).
# Unicode placeholders so upload-by-name (event fox / anchor / duck, recruiter,
# master recruiter) adopts the real art on the next restart.
for _bk, _bv in {"badge_event_fox": "🦊", "badge_event_anchor": "⚓",
                 "badge_event_duck": "🦆", "badge_recruiter": "🤝",
                 "badge_master_recruiter": "🎖️"}.items():
    EMOJI.setdefault(_bk, _bv)
# The owner's pictures of 2026-12-27, by name. (New uploads are also found by their name when the bot starts.)
OWNER_ART = {k: f"<:{k}:{i}>" for k, i in {
    "anatolian_hyena": 1586819469601149131, "anatolian_wolf": 1586819471836971290, "boreal_lynx": 1586819473577607349,
    "british_grey_wolf": 1586819475360063549, "camp_visit": 1586819477671125176, "carpathian_bear": 1586819479676133386,
    "carpathian_boar": 1586819481332613252, "carpathian_lynx": 1586819483190689844,
    "carpathian_red_deer": 1586819485048774656, "carpathian_wolf": 1586819488031187044, "crown": 1586819490975449159,
    "fight_defend": 1586819499472977940, "fight_shoot": 1586819501448503347, "fresh_tracks": 1586819503830859857,
    "hunt_picture": 1586819505986871446, "look_shop": 1586819507480039465, "mythic_trail": 1586819509228937286,
    "nordic_brown_bear": 1586819511254913145, "scandinavian_wolf": 1586819513431756810, "team_dog": 1586819515797217481,
    "tune_tool": 1586819517730922659, "tribe_wolf": 1586818310455165122, "tribe_stag": 1586818308509016167,
    "tribe_serpent": 1586818306415788293, "tribe_phoenix": 1586818304465445036, "tribe_eagle": 1586818302783791204,
    "tribe_dragon": 1586818300942229655, "tribe_crown": 1586818298962518016, "tribe_boar": 1586818297209290862,
    "tribe_bear": 1586818295175057639, "souvenir_woods": 1586818293241618686, "souvenir_volcanic": 1586818291400179897,
    "souvenir_village": 1586818289563078848, "souvenir_tundra": 1586818280797118626, "souvenir_swamp": 1586818277860974624,
    "souvenir_sunken_coast": 1586818275394719765, "souvenir_small_desert": 1586818272886788198,
    "souvenir_rainbow": 1586818271032643664, "souvenir_jungle": 1586818269296205925, "souvenir_forest": 1586818267396317345,
    "souvenir_cursed_ruins": 1586818265710338058, "souvenir_celestial_peaks": 1586818263801790584,
    "souvenir_abyssal_depths": 1586818261914230844, "badge_season_newborn": 1586818259364094192,
    "badge_event_wanted": 1586818256633594028, "badge_event_tracks": 1586818254460948651,
    "badge_event_404": 1586818225226649690, "badge_event_campfire": 1586818227323936878,
    "badge_event_cartographer": 1586818229894910124, "badge_event_conquest": 1586818231866495167,
    "badge_event_fog": 1586818234194333856, "badge_event_impostor": 1586818237285531748,
    "badge_event_meteor": 1586818239244271647, "badge_event_migration": 1586818241681031530,
    "badge_event_nightwatch": 1586818243631390821, "badge_event_rampage": 1586818245300846753,
    "badge_event_relay": 1586818247242809425, "badge_event_storm": 1586818248840712214,
    "badge_event_supply": 1586818250610573573, "badge_event_tournament": 1586818252535763135,
}.items()}
EMOJI.update({k: v for k, v in OWNER_ART.items() if not k.startswith(("tribe_", "souvenir_"))})      # those two: app.resync_own_art
_FALLBACK_IN_USE: set = set()
for _k, _src in _EMOJI_FALLBACK_ART.items():
    _cur, _new = EMOJI.get(_k, ""), EMOJI.get(_src, "")
    if _new.startswith("<") and not _cur.startswith("<"):
        EMOJI[_k] = _new
        _FALLBACK_IN_USE.add(_k)


def adopt_named_emojis(available: dict[str, str]) -> list[str]:
    """Auto-activate art by NAME. ``available`` maps an uploaded emoji's name to its
    ``<:name:id>`` string (application + server emojis). Any registry key that is
    still a plain-unicode placeholder and has an uploaded emoji of the same name is
    switched to it — so finishing an icon is just "upload it named like the key",
    then restart; no id copy-paste. Returns the keys adopted."""
    adopted = []
    for key, val in list(EMOJI.items()):
        if val.startswith("<") and key not in _FALLBACK_IN_USE:
            continue
        cand = available.get(key)
        if cand and _EMOJI_RE.match(cand):
            EMOJI[key] = cand
            _FALLBACK_IN_USE.discard(key)
            adopted.append(key)
    # aliases that were copied by value at import time
    for alias, src in _EMOJI_ALIASES.items():
        if not EMOJI.get(alias, "<").startswith("<") and EMOJI.get(src, "").startswith("<"):
            EMOJI[alias] = EMOJI[src]
            adopted.append(alias)
    return adopted

def emoji(key: str) -> str:
    """The `<:name:id>` / unicode string for a registry key (or '' if unknown)."""
    return EMOJI.get(key, "")

def emoji_partial(key: str) -> dict:
    """The `{'name', 'id', 'animated'}` form for a component payload's `emoji`
    field. Accepts a registry key OR a raw `<:name:id>` / unicode string."""
    s = EMOJI.get(key, key) or ""
    m = _EMOJI_RE.match(s)
    if m:
        return {"name": m.group(2), "id": m.group(3), "animated": bool(m.group(1))}
    # A single unicode emoji is a valid component `emoji` field; anything longer
    # (a leftover registry key, a whole label) is not — omit it.
    if s and len(s) <= 8 and not s.isascii():
        return {"name": s}
    return {}

_CARD_SUITS = {"♠": "spades", "♥": "hearts", "♦": "diamonds", "♣": "clubs"}
_CARD_RANKS = {"A": "ace", "J": "jack", "Q": "queen", "K": "king"}

def card_emoji(card: str) -> str:
    """Custom emoji for a card string like 'A♠' / '10♥' / 'K♣'. Falls back to the
    plain text card when the emoji isn't in the registry (e.g. the Queen of Clubs,
    not yet uploaded)."""
    if not card:
        return ""
    suit = _CARD_SUITS.get(card[-1])
    rank = _CARD_RANKS.get(card[:-1], card[:-1])
    if suit:
        e = EMOJI.get(f"{suit}_{rank}")
        if e:
            return e
    return card

# ─────────────────────────────────────────────
# TOOLS
# ─────────────────────────────────────────────

def get_tool_tier(tool_name: str) -> int:
    return TOOLS.get(tool_name, {}).get("tier", 1)

def can_hunt_biome(tool_name: str, biome: str) -> bool:
    return get_tool_tier(tool_name) >= BIOME_TOOL_TIER.get(biome, 1)

# The tools that open the last two regions can also be earned: from your first prestige on, for money instead of gems.
TOOL_MONEY_PRICE    = {"Celestial Lance": 1_000_000_000, "Dragon Cannon": 2_000_000_000}
TOOL_MONEY_PRESTIGE = 1


def get_all_tools_sorted():
    return sorted(TOOLS.items(), key=lambda x: x[1]["tier"])

def tool_needs_ammo(tool_name: str) -> bool:
    return TOOLS.get(tool_name, {}).get("ammo_type") is not None

def get_tool_ammo_type(tool_name: str) -> str | None:
    return TOOLS.get(tool_name, {}).get("ammo_type")

def tool_emoji(tool_name: str) -> str:
    """The registered custom `tool_<slug>` art if it exists, else the plain
    unicode icon baked into TOOLS[tool_name] — every tool has real custom
    art uploaded, but most display code never looked it up."""
    key = "tool_" + tool_name.lower().replace(" ", "_")
    return emoji(key) or TOOLS.get(tool_name, {}).get("emoji", "🏹")

def ammo_emoji(ammo_name: str) -> str:
    """Same idea as tool_emoji() for AMMO."""
    key = "ammo_" + ammo_name.lower().replace(" ", "_")
    return emoji(key) or AMMO.get(ammo_name, {}).get("emoji", "🔸")


# ─────────────────────────────────────────────
# AMMO
# ─────────────────────────────────────────────

def get_ammo_for_tool(tool_name: str) -> list[str]:
    atype = get_tool_ammo_type(tool_name)
    if not atype:
        return []
    return [name for name, a in AMMO.items() if a["ammo_type"] == atype]

def ammo_compatible_with_tool(ammo_name: str, tool_name: str) -> bool:
    a_type = AMMO.get(ammo_name, {}).get("ammo_type")
    t_type = TOOLS.get(tool_name, {}).get("ammo_type")
    return a_type is not None and a_type == t_type



# ─────────────────────────────────────────────
# XP CURVE  (canonical formulas — mirrors curves.py)
# ─────────────────────────────────────────────

def xp_for_level(level: int) -> int:
    """XP required to advance FROM ``level`` to ``level + 1``."""
    lvl = max(1, level)
    if lvl <= 100:
        return int(200 + (lvl ** 1.35) * 22)
    xp_at_100 = int(200 + (100 ** 1.35) * 22)
    if lvl <= 500:
        return xp_at_100 + int(((lvl - 100) ** 1.5) * 18)
    xp_at_500 = xp_at_100 + int(((500 - 100) ** 1.5) * 18)
    return xp_at_500 + int(((lvl - 500) ** 1.7) * 20)


def total_xp_to_level(target: int) -> int:
    """Cumulative XP needed to reach ``target`` from level 1."""
    return sum(xp_for_level(lvl) for lvl in range(1, target))


# ─────────────────────────────────────────────
# BIOMES
# ─────────────────────────────────────────────

BIOME_LEVELS = [
    ("village",             1),
    ("forest",             10),
    ("woods",              25),
    ("small_desert",       50),
    ("sunken_coast",      100),
    ("tundra",            150),
    ("jungle",            200),
    ("swamp",             275),
    ("volcanic_highlands",350),
    ("cursed_ruins",      450),
    ("rainbow",           600),
    ("abyssal_depths",    800),
    ("celestial_peaks",   1000),  # the same level as Prestige (Level 1,000)
]

# Built from the EMOJI registry at the top of this file — edit ids there.
BIOME_EMOJIS = {k: EMOJI[k] for k in (
    "village", "forest", "woods", "small_desert", "sunken_coast", "tundra",
    "jungle", "swamp", "volcanic_highlands", "cursed_ruins", "rainbow",
    "abyssal_depths", "celestial_peaks",
)}

BIOME_NAMES = {
    "village":             "Village",
    "forest":              "Forest",
    "woods":               "Woods",
    "small_desert":        "Small Desert",
    "sunken_coast":        "Sunken Coast",
    "tundra":              "Tundra",
    "jungle":              "Jungle",
    "swamp":               "Swamp",
    "volcanic_highlands":  "Volcanic Highlands",
    "cursed_ruins":        "Cursed Ruins",
    "rainbow":             "Rainbow Realm",
    "abyssal_depths":      "Abyssal Depths",
    "celestial_peaks":     "Celestial Peaks",
}

# ── Biomes re-themed as real places on Earth (see BIOME_REGION below). ──
# The huntable roster of each biome is region-appropriate wildlife. Old rosters
# were retired here but their ANIMAL_DATA rows are kept (orphans) so existing
# inventories / record books still price and never KeyError. The `mythic` tier
# is no longer ordinary animals — it is the MYTHIC_CREATURES boss roster.
BIOME_ANIMALS = {
    # Pacific Northwest, North America
    "village": [
        "House Sparrow", "American Crow", "Douglas Squirrel", "Cottontail Rabbit",
        "Virginia Opossum", "Striped Skunk", "Common Raccoon", "Black-Tailed Deer",
        "Red Fox", "Western Coyote",
    ],
    # The British Isles, Europe
    "forest": [
        "European Hare", "Ring-Necked Pheasant", "Eurasian Badger", "Red Deer",
        "Eurasian Boar", "Roe Deer", "Tawny Owl", "Red Kite",
        "British Grey Wolf", "Eurasian Lynx",
    ],
    # Scandinavia, Europe
    "woods": [
        "Capercaillie", "Willow Ptarmigan", "Nordic Red Squirrel", "Mountain Reindeer",
        "Pine Marten", "Eurasian Elk", "Scandinavian Wolf", "Nordic Wolverine",
        "Boreal Lynx", "Nordic Brown Bear",
    ],
    # Egypt & the Sahara, Africa
    "small_desert": [
        "Desert Jerboa", "Rüppell's Fox", "Sand Cat", "Deathstalker Scorpion",
        "Saharan Horned Viper", "Egyptian Vulture", "Dorcas Gazelle", "Desert Monitor",
        "Addax Antelope", "Striped Hyena",
    ],
    # The North Atlantic (off Cape Ann) — WATER
    "sunken_coast": [
        "Atlantic Herring", "Harbor Seal", "Atlantic Cod", "Blue Lobster",
        "Striped Bass", "Harbor Porpoise", "Atlantic Bluefin Tuna", "Blue Shark",
        "Leatherback Turtle", "North Atlantic Humpback",
    ],
    # The Carpathians, Eastern Europe
    "tundra": [
        "Alpine Marmot", "Black Grouse", "Carpathian Red Deer", "Carpathian Boar",
        "Carpathian Lynx", "Carpathian Wolf", "Carpathian Bear", "European Bison",
        "Golden Jackal", "Ural Owl",
    ],
    # Southeast Asia & Japan
    "jungle": [
        "Crab-Eating Macaque", "Reticulated Python", "Malayan Tapir", "Sun Bear",
        "Clouded Leopard", "Japanese Serow", "King Cobra", "Bornean Orangutan",
        "Sunda Pangolin", "Indochinese Tiger",
    ],
    # The Australian Outback, Oceania
    "swamp": [
        "Red Kangaroo", "Emu", "Dingo", "Frilled Lizard",
        "Saltwater Crocodile", "Perentie", "Southern Cassowary", "Wedge-Tailed Eagle",
        "Common Wombat", "Inland Taipan",
    ],
    # Anatolia, Turkey
    "volcanic_highlands": [
        "Anatolian Ground Squirrel", "Chukar Partridge", "Bezoar Ibex", "Anatolian Leopard",
        "Anatolian Wolf", "Anatolian Hyena", "Caracal", "Syrian Brown Bear",
        "Griffon Vulture", "Anatolian Golden Eagle",
    ],
    # Ancient Greece, Europe
    "cursed_ruins": [
        "Kri-Kri Goat", "Hermann's Tortoise", "Grecian Jackal", "Grecian Boar",
        "Balkan Lynx", "Grecian Wolf", "Pindos Bear", "Aegean Vulture",
        "Mediterranean Monk Seal", "Olympian Eagle",
    ],
    # The Caribbean
    "rainbow": [
        "Scarlet Ibis", "Green Iguana", "Caribbean Flamingo", "Hawksbill Turtle",
        "Jamaican Boa", "West Indian Manatee", "Cuban Crocodile", "Caribbean Reef Shark",
        "Queen Conch", "Blue Marlin",
    ],
    # The Mediterranean Deep
    "abyssal_depths": [
        "Lanternfish", "Blackmouth Catshark", "Giant Red Shrimp", "Deep-Sea Anglerfish",
        "Gulper Eel", "Mediterranean Sperm Whale", "Giant Squid", "Bluntnose Sixgill Shark",
        "Common Fangtooth", "Colossal Squid",
    ],
    # Roof of the World — the Himalayas, Asia
    "celestial_peaks": [
        "Himalayan Marmot", "Bharal", "Himalayan Tahr", "Himalayan Monal",
        "Himalayan Griffon", "Red Panda", "Wild Yak", "Bearded Vulture",
        "Himalayan Snow Leopard", "Tibetan Brown Bear",
    ],
}


# ─────────────────────────────────────────────
# ANIMALS
# ─────────────────────────────────────────────

ANIMAL_DATA = {
    # Village (2026-09-13 modest early-game bump, ~2.5x)
    "Rat":              {"value":     75, "xp": 9,   "rarity": "common",    "emoji": ""},
    "Mouse":            {"value":     60, "xp": 7,   "rarity": "common",    "emoji": ""},
    "Stray Cat":        {"value":    150, "xp": 18,  "rarity": "uncommon",  "emoji": ""},
    "Pigeon":           {"value":     50, "xp": 6,   "rarity": "common",    "emoji": ""},
    "Crow":             {"value":     90, "xp": 10,  "rarity": "common",    "emoji": ""},
    "Rabbit":           {"value":    200, "xp": 24,  "rarity": "uncommon",  "emoji": ""},
    "Fox":              {"value":    300, "xp": 36,  "rarity": "rare",      "emoji": ""},
    "Stray Dog":        {"value":    140, "xp": 16,  "rarity": "common",    "emoji": ""},
    "Squirrel":         {"value":    100, "xp": 12,  "rarity": "common",    "emoji": ""},
    "Sparrow":          {"value":     45, "xp": 5,   "rarity": "common",    "emoji": ""},
    # Forest (2026-09-13 modest early-game bump, ~1.8x)
    "Deer":             {"value":    270, "xp": 45,  "rarity": "common",    "emoji": ""},
    "Wild Boar":        {"value":    325, "xp": 54,  "rarity": "common",    "emoji": ""},
    "Wolf":             {"value":    540, "xp": 90,  "rarity": "uncommon",  "emoji": ""},
    "Bear":             {"value":    720, "xp": 120, "rarity": "rare",      "emoji": ""},
    "Elk":              {"value":    360, "xp": 60,  "rarity": "common",    "emoji": ""},
    "Lynx":             {"value":    630, "xp": 105, "rarity": "rare",      "emoji": ""},
    "Badger":           {"value":    235, "xp": 39,  "rarity": "common",    "emoji": ""},
    "Pheasant":         {"value":    200, "xp": 33,  "rarity": "common",    "emoji": ""},
    "Owl":              {"value":    400, "xp": 66,  "rarity": "uncommon",  "emoji": ""},
    "Hare":             {"value":    160, "xp": 27,  "rarity": "common",    "emoji": ""},
    # Woods
    "Moose":            {"value":    500, "xp": 150, "rarity": "uncommon",  "emoji": ""},
    "Timber Wolf":      {"value":    450, "xp": 135, "rarity": "uncommon",  "emoji": ""},
    "Black Bear":       {"value":    600, "xp": 180, "rarity": "rare",      "emoji": ""},
    "Wild Turkey":      {"value":    250, "xp": 75,  "rarity": "common",    "emoji": ""},
    "Coyote":           {"value":    300, "xp": 90,  "rarity": "common",    "emoji": ""},
    "Raccoon":          {"value":    200, "xp": 60,  "rarity": "common",    "emoji": ""},
    "Porcupine":        {"value":    220, "xp": 66,  "rarity": "common",    "emoji": ""},
    "Snapping Turtle":  {"value":    350, "xp": 105, "rarity": "uncommon",  "emoji": ""},
    "Grouse":           {"value":    210, "xp": 63,  "rarity": "common",    "emoji": ""},
    "Mink":             {"value":    400, "xp": 120, "rarity": "uncommon",  "emoji": ""},
    # Small Desert
    "Scorpion":         {"value":    500, "xp": 150, "rarity": "common",    "emoji": ""},
    "Sand Viper":       {"value":    700, "xp": 210, "rarity": "uncommon",  "emoji": ""},
    "Vulture":          {"value":    600, "xp": 180, "rarity": "common",    "emoji": ""},
    "Fennec Fox":       {"value":    800, "xp": 240, "rarity": "uncommon",  "emoji": ""},
    "Armadillo":        {"value":    550, "xp": 165, "rarity": "common",    "emoji": ""},
    "Roadrunner":       {"value":    450, "xp": 135, "rarity": "common",    "emoji": ""},
    "Lizard":           {"value":    400, "xp": 120, "rarity": "common",    "emoji": ""},
    "Camel Spider":     {"value":    750, "xp": 225, "rarity": "uncommon",  "emoji": ""},
    "Jerboa":           {"value":    500, "xp": 150, "rarity": "common",    "emoji": ""},
    # Large Desert
    "Sandstorm Serpent":{"value":  1_200, "xp": 360, "rarity": "rare",      "emoji": ""},
    "Desert Lion":      {"value":  1_500, "xp": 450, "rarity": "rare",      "emoji": ""},
    "Giant Scorpion":   {"value":  1_000, "xp": 300, "rarity": "uncommon",  "emoji": ""},
    "Dust Hyena":       {"value":    900, "xp": 270, "rarity": "uncommon",  "emoji": ""},
    "Sand Golem Crab":  {"value":  1_100, "xp": 330, "rarity": "rare",      "emoji": ""},
    "Camel":            {"value":    700, "xp": 210, "rarity": "common",    "emoji": ""},
    "Dune Stalker Wolf":{"value":  1_300, "xp": 390, "rarity": "rare",      "emoji": ""},
    "Golden Eagle":     {"value":  1_000, "xp": 300, "rarity": "uncommon",  "emoji": ""},
    "Desert Lynx":      {"value":  1_100, "xp": 330, "rarity": "rare",      "emoji": ""},
    "Mirage Phantom":   {"value":  2_000, "xp": 600, "rarity": "epic",      "emoji": ""},
    # Tundra
    "Arctic Wolf":      {"value":  1_500, "xp": 450, "rarity": "uncommon",  "emoji": ""},
    "Polar Bear":       {"value":  2_000, "xp": 600, "rarity": "rare",      "emoji": ""},
    "Snowy Owl":        {"value":  1_200, "xp": 360, "rarity": "uncommon",  "emoji": ""},
    "Reindeer":         {"value":  1_000, "xp": 300, "rarity": "common",    "emoji": ""},
    "Arctic Fox":       {"value":  1_300, "xp": 390, "rarity": "uncommon",  "emoji": ""},
    "Musk Ox":          {"value":    900, "xp": 270, "rarity": "common",    "emoji": ""},
    "Wolverine":        {"value":  1_600, "xp": 480, "rarity": "rare",      "emoji": ""},
    "Seal":             {"value":    800, "xp": 240, "rarity": "common",    "emoji": ""},
    "Walrus":           {"value":  1_100, "xp": 330, "rarity": "uncommon",  "emoji": ""},
    "Snow Leopard":     {"value":  2_500, "xp": 750, "rarity": "epic",      "emoji": ""},
    # Jungle
    "Jaguar":           {"value":  2_500, "xp": 750, "rarity": "rare",      "emoji": ""},
    "Anaconda":         {"value":  2_000, "xp": 600, "rarity": "rare",      "emoji": ""},
    "Poison Dart Frog": {"value":  1_500, "xp": 450, "rarity": "uncommon",  "emoji": ""},
    "Toucan":           {"value":  1_200, "xp": 360, "rarity": "common",    "emoji": ""},
    "Panther":          {"value":  3_000, "xp": 900, "rarity": "epic",      "emoji": ""},
    "Silverback Gorilla":{"value": 3_500, "xp": 1050, "rarity": "epic",     "emoji": ""},
    "Komodo Dragon":    {"value":  2_800, "xp": 840, "rarity": "rare",      "emoji": ""},
    "Piranha":          {"value":  1_800, "xp": 540, "rarity": "uncommon",  "emoji": ""},
    "Giant Centipede":  {"value":  2_200, "xp": 660, "rarity": "rare",      "emoji": ""},
    # Swamp
    "Alligator":        {"value":  3_000, "xp": 900, "rarity": "rare",      "emoji": ""},
    "Giant Frog":       {"value":  2_000, "xp": 600, "rarity": "uncommon",  "emoji": ""},
    "Swamp Viper":      {"value":  2_500, "xp": 750, "rarity": "rare",      "emoji": ""},
    "Mudskipper":       {"value":  1_500, "xp": 450, "rarity": "common",    "emoji": ""},
    "Black Panther":    {"value":  4_000, "xp": 1200, "rarity": "epic",     "emoji": ""},
    "Leech Hydra":      {"value":  5_000, "xp": 1500, "rarity": "epic",     "emoji": ""},
    "Bog Bear":         {"value":  3_500, "xp": 1050, "rarity": "rare",     "emoji": ""},
    "Marsh Hawk":       {"value":  2_200, "xp": 660, "rarity": "uncommon",  "emoji": ""},
    "Will-o-Wisp Serpent":{"value":6_000, "xp": 1800, "rarity": "legendary","emoji": ""},
    # Volcanic Highlands
    "Lava Lizard":      {"value":  4_000, "xp": 1200, "rarity": "uncommon", "emoji": ""},
    "Magma Boar":       {"value":  4_500, "xp": 1350, "rarity": "rare",     "emoji": ""},
    "Ember Wolf":       {"value":  5_000, "xp": 1500, "rarity": "rare",     "emoji": ""},
    "Ash Vulture":      {"value":  3_500, "xp": 1050, "rarity": "uncommon", "emoji": ""},
    "Cinder Crab":      {"value":  4_000, "xp": 1200, "rarity": "uncommon", "emoji": ""},
    "Obsidian Serpent": {"value":  6_000, "xp": 1800, "rarity": "epic",     "emoji": ""},
    "Flame Lynx":       {"value":  5_500, "xp": 1650, "rarity": "epic",     "emoji": ""},
    "Molten Golem":     {"value":  8_000, "xp": 2400, "rarity": "legendary","emoji": ""},
    "Fire Hawk":        {"value":  5_000, "xp": 1500, "rarity": "rare",     "emoji": ""},
    "Inferno Bear":     {"value":  7_000, "xp": 2100, "rarity": "epic",     "emoji": ""},
    # Cursed Ruins
    "Skeleton Archer":  {"value":  6_000, "xp": 1800, "rarity": "uncommon", "emoji": ""},
    "Shadow Wolf":      {"value":  7_000, "xp": 2100, "rarity": "rare",     "emoji": ""},
    "Bone Drake":       {"value": 10_000, "xp": 3000, "rarity": "epic",     "emoji": ""},
    "Cursed Knight":    {"value":  8_000, "xp": 2400, "rarity": "rare",     "emoji": ""},
    "Wraith Stag":      {"value":  9_000, "xp": 2700, "rarity": "epic",     "emoji": ""},
    "Plague Rat":       {"value":  5_000, "xp": 1500, "rarity": "uncommon", "emoji": ""},
    "Stone Golem":      {"value":  8_500, "xp": 2550, "rarity": "rare",     "emoji": ""},
    "Phantom Lynx":     {"value": 11_000, "xp": 3300, "rarity": "epic",     "emoji": ""},
    "Soul Serpent":     {"value": 12_000, "xp": 3600, "rarity": "legendary","emoji": ""},
    "Ancient Guardian": {"value": 15_000, "xp": 4500, "rarity": "legendary","emoji": ""},
    # Rainbow
    "Prismatic Butterfly":{"value":12_000, "xp": 3600, "rarity": "rare",    "emoji": ""},
    "Chromatic Fox":    {"value": 15_000, "xp": 4500, "rarity": "rare",     "emoji": ""},
    "Rainbow Serpent":  {"value": 18_000, "xp": 5400, "rarity": "epic",     "emoji": ""},
    "Aurora Deer":      {"value": 14_000, "xp": 4200, "rarity": "rare",     "emoji": ""},
    "Spectrum Wolf":    {"value": 20_000, "xp": 6000, "rarity": "epic",     "emoji": ""},
    "Iridescent Hawk":  {"value": 13_000, "xp": 3900, "rarity": "rare",     "emoji": ""},
    "Prism Panther":    {"value": 22_000, "xp": 6600, "rarity": "epic",     "emoji": ""},
    "Hue Shifter Frog": {"value": 16_000, "xp": 4800, "rarity": "rare",     "emoji": ""},
    "Kaleidoscope Crab":{"value": 25_000, "xp": 7500, "rarity": "legendary","emoji": ""},
    "The Living Rainbow":{"value":50_000, "xp": 15000, "rarity": "mythic",  "emoji": ""},
    # Abyssal Depths
    "Deep Sea Kraken":  {"value": 25_000, "xp": 7500, "rarity": "epic",     "emoji": ""},
    "Abyss Shark":      {"value": 20_000, "xp": 6000, "rarity": "rare",     "emoji": ""},
    "Shadow Eel":       {"value": 18_000, "xp": 5400, "rarity": "rare",     "emoji": ""},
    "Void Manta":       {"value": 22_000, "xp": 6600, "rarity": "epic",     "emoji": ""},
    "Leviathan Crab":   {"value": 28_000, "xp": 8400, "rarity": "epic",     "emoji": ""},
    "Bioluminescent Jellyfish":{"value":15_000,"xp":4500,"rarity":"rare",   "emoji": ""},
    "Depth Stalker":    {"value": 24_000, "xp": 7200, "rarity": "epic",     "emoji": ""},
    "Abyssal Serpent":  {"value": 30_000, "xp": 9000, "rarity": "legendary","emoji": ""},
    "Trench Golem":     {"value": 35_000, "xp": 10500, "rarity": "legendary","emoji": ""},
    "Darkness Whale":   {"value": 50_000, "xp": 15000, "rarity": "mythic",  "emoji": ""},
    # Celestial Peaks
    "Storm Eagle":      {"value": 40_000, "xp": 12000, "rarity": "epic",    "emoji": ""},
    "Cloud Serpent":    {"value": 45_000, "xp": 13500, "rarity": "epic",    "emoji": ""},
    "Thunder Elk":      {"value": 35_000, "xp": 10500, "rarity": "rare",    "emoji": ""},
    "Sky Leviathan":    {"value": 60_000, "xp": 18000, "rarity": "legendary","emoji": ""},
    "Divine Wolf":      {"value": 55_000, "xp": 16500, "rarity": "legendary","emoji": ""},
    "Astral Panther":   {"value": 65_000, "xp": 19500, "rarity": "legendary","emoji": ""},
    "Heavenly Dragon":  {"value": 80_000, "xp": 24000, "rarity": "mythic",  "emoji": ""},
    "Celestial Bear":   {"value": 50_000, "xp": 15000, "rarity": "legendary","emoji": ""},
    "Void Phoenix":     {"value": 90_000, "xp": 27000, "rarity": "mythic",  "emoji": ""},
    "The Eternal Hunter":{"value":150_000,"xp": 45000, "rarity": "mythic",  "emoji": ""},

    # ═══════════════════════════════════════════════════════════════════
    # EARTH ROSTERS — region-appropriate wildlife for the re-themed biomes.
    # (The blocks above are retired but kept so old saves still price.)
    # ═══════════════════════════════════════════════════════════════════
    # Pacific Northwest · village (2026-09-15 modest bump, ~2.5x — the actual
    # roster BIOME_ANIMALS["village"] draws from; the "retired" generic-named
    # block far above was never hit by real hunts, so an earlier pass at
    # this same rebalance landed on dead entries and had zero live effect)
    "House Sparrow":        {"value":     45, "xp": 5,   "rarity": "common",    "emoji": "🐦"},
    "American Crow":        {"value":     90, "xp": 10,  "rarity": "common",    "emoji": "🐦‍⬛"},
    "Douglas Squirrel":     {"value":    100, "xp": 12,  "rarity": "common",    "emoji": "🐿️"},
    "Cottontail Rabbit":    {"value":    140, "xp": 16,  "rarity": "common",    "emoji": "🐇"},
    "Virginia Opossum":     {"value":    120, "xp": 14,  "rarity": "common",    "emoji": "🐀"},
    "Striped Skunk":        {"value":    165, "xp": 19,  "rarity": "common",    "emoji": "🦨"},
    "Common Raccoon":       {"value":    215, "xp": 25,  "rarity": "uncommon",  "emoji": "🦝"},
    "Black-Tailed Deer":    {"value":    250, "xp": 30,  "rarity": "common",    "emoji": "🦌"},
    "Red Fox":              {"value":    290, "xp": 34,  "rarity": "uncommon",  "emoji": "🦊"},
    "Western Coyote":       {"value":    325, "xp": 39,  "rarity": "rare",      "emoji": "🐺"},
    # The British Isles · forest (2026-09-15 modest bump, ~1.8x)
    "European Hare":        {"value":    160, "xp": 27,  "rarity": "common",    "emoji": "🐇"},
    "Ring-Necked Pheasant": {"value":    200, "xp": 33,  "rarity": "common",    "emoji": "🐓"},
    "Eurasian Badger":      {"value":    245, "xp": 40,  "rarity": "common",    "emoji": "🦡"},
    "Red Deer":             {"value":    290, "xp": 48,  "rarity": "common",    "emoji": "🦌"},
    "Eurasian Boar":        {"value":    335, "xp": 55,  "rarity": "common",    "emoji": "🐗"},
    "Roe Deer":             {"value":    360, "xp": 60,  "rarity": "common",    "emoji": "🦌"},
    "Tawny Owl":            {"value":    415, "xp": 69,  "rarity": "uncommon",  "emoji": "🦉"},
    "Red Kite":             {"value":    505, "xp": 84,  "rarity": "uncommon",  "emoji": "🦅"},
    "British Grey Wolf":    {"value":    610, "xp": 102, "rarity": "rare",      "emoji": "🐺"},
    "Eurasian Lynx":        {"value":    720, "xp": 120, "rarity": "rare",      "emoji": "🐆"},
    # Scandinavia · woods
    "Capercaillie":         {"value":    275, "xp": 63,  "rarity": "common",    "emoji": "🐓"},
    "Willow Ptarmigan":     {"value":    310, "xp": 72,  "rarity": "common",    "emoji": "🐦"},
    "Nordic Red Squirrel":  {"value":    285, "xp": 66,  "rarity": "common",    "emoji": "🐿️"},
    "Mountain Reindeer":    {"value":    390, "xp": 90,  "rarity": "common",    "emoji": "🦌"},
    "Pine Marten":          {"value":    520, "xp": 120, "rarity": "uncommon",  "emoji": "🦦"},
    "Eurasian Elk":         {"value":    675, "xp": 156, "rarity": "uncommon",  "emoji": "🫎"},
    "Scandinavian Wolf":    {"value":    495, "xp": 114, "rarity": "uncommon",  "emoji": "🐺"},
    "Nordic Wolverine":     {"value":    600, "xp": 138, "rarity": "uncommon",  "emoji": "🦡"},
    "Boreal Lynx":          {"value":    560, "xp": 129, "rarity": "rare",      "emoji": "🐆"},
    "Nordic Brown Bear":    {"value":    780, "xp": 180, "rarity": "rare",      "emoji": "🐻"},
    # Egypt & the Sahara · small_desert
    "Desert Jerboa":        {"value":    400, "xp": 120, "rarity": "common",    "emoji": "🐭"},
    "Rüppell's Fox":        {"value":    460, "xp": 138, "rarity": "common",    "emoji": "🦊"},
    "Sand Cat":             {"value":    560, "xp": 168, "rarity": "uncommon",  "emoji": "🐈"},
    "Deathstalker Scorpion":{"value":    520, "xp": 156, "rarity": "common",    "emoji": "🦂"},
    "Saharan Horned Viper": {"value":    640, "xp": 192, "rarity": "uncommon",  "emoji": "🐍"},
    "Egyptian Vulture":     {"value":    600, "xp": 180, "rarity": "common",    "emoji": "🦅"},
    "Dorcas Gazelle":       {"value":    560, "xp": 168, "rarity": "common",    "emoji": "🦌"},
    "Desert Monitor":       {"value":    720, "xp": 216, "rarity": "uncommon",  "emoji": "🦎"},
    "Addax Antelope":       {"value":    680, "xp": 204, "rarity": "uncommon",  "emoji": "🦌"},
    "Striped Hyena":        {"value":    800, "xp": 240, "rarity": "rare",      "emoji": "🐺"},
    # The North Atlantic (Sunken Coast) · sunken_coast — WATER
    "Atlantic Herring":     {"value":    700, "xp": 210, "rarity": "common",    "emoji": "🐟"},
    "Harbor Seal":          {"value":    900, "xp": 270, "rarity": "common",    "emoji": "🦭"},
    "Atlantic Cod":         {"value":    820, "xp": 246, "rarity": "common",    "emoji": "🐟"},
    "Blue Lobster":         {"value":  1_100, "xp": 330, "rarity": "uncommon",  "emoji": "🦞"},
    "Striped Bass":         {"value":  1_000, "xp": 300, "rarity": "common",    "emoji": "🐟"},
    "Harbor Porpoise":      {"value":  1_300, "xp": 390, "rarity": "uncommon",  "emoji": "🐬"},
    "Atlantic Bluefin Tuna":{"value":  1_600, "xp": 480, "rarity": "rare",      "emoji": "🐟"},
    "Blue Shark":           {"value":  1_400, "xp": 420, "rarity": "uncommon",  "emoji": "🦈"},
    "Leatherback Turtle":   {"value":  1_500, "xp": 450, "rarity": "rare",      "emoji": "🐢"},
    "North Atlantic Humpback":{"value":2_000, "xp": 600, "rarity": "epic",      "emoji": "🐋"},
    # The Carpathians · tundra
    "Alpine Marmot":        {"value":    900, "xp": 270, "rarity": "common",    "emoji": "🐿️"},
    "Black Grouse":         {"value":  1_000, "xp": 300, "rarity": "common",    "emoji": "🐓"},
    "Carpathian Red Deer":  {"value":  1_200, "xp": 360, "rarity": "common",    "emoji": "🦌"},
    "Carpathian Boar":      {"value":  1_100, "xp": 330, "rarity": "common",    "emoji": "🐗"},
    "Carpathian Lynx":      {"value":  1_600, "xp": 480, "rarity": "rare",      "emoji": "🐆"},
    "Carpathian Wolf":      {"value":  1_500, "xp": 450, "rarity": "uncommon",  "emoji": "🐺"},
    "Carpathian Bear":      {"value":  2_000, "xp": 600, "rarity": "rare",      "emoji": "🐻"},
    "European Bison":       {"value":  2_500, "xp": 750, "rarity": "epic",      "emoji": "🦬"},
    "Golden Jackal":        {"value":  1_000, "xp": 300, "rarity": "common",    "emoji": "🐺"},
    "Ural Owl":             {"value":  1_300, "xp": 390, "rarity": "uncommon",  "emoji": "🦉"},
    # Southeast Asia & Japan · jungle
    "Crab-Eating Macaque":  {"value":  1_200, "xp": 360, "rarity": "common",    "emoji": "🐒"},
    "Reticulated Python":   {"value":  2_000, "xp": 600, "rarity": "rare",      "emoji": "🐍"},
    "Malayan Tapir":        {"value":  1_800, "xp": 540, "rarity": "uncommon",  "emoji": "🐖"},
    "Sun Bear":             {"value":  2_200, "xp": 660, "rarity": "rare",      "emoji": "🐻"},
    "Clouded Leopard":      {"value":  2_800, "xp": 840, "rarity": "rare",      "emoji": "🐆"},
    "Japanese Serow":       {"value":  1_500, "xp": 450, "rarity": "common",    "emoji": "🐐"},
    "King Cobra":           {"value":  2_400, "xp": 720, "rarity": "rare",      "emoji": "🐍"},
    "Bornean Orangutan":    {"value":  3_200, "xp": 960, "rarity": "epic",      "emoji": "🦧"},
    "Sunda Pangolin":       {"value":  1_600, "xp": 480, "rarity": "uncommon",  "emoji": "🦔"},
    "Indochinese Tiger":    {"value":  3_500, "xp": 1050, "rarity": "epic",     "emoji": "🐅"},
    # The Australian Outback · swamp
    "Red Kangaroo":         {"value":  1_600, "xp": 480, "rarity": "common",    "emoji": "🦘"},
    "Emu":                  {"value":  1_800, "xp": 540, "rarity": "common",    "emoji": "🦤"},
    "Dingo":                {"value":  2_200, "xp": 660, "rarity": "uncommon",  "emoji": "🐕"},
    "Frilled Lizard":       {"value":  1_500, "xp": 450, "rarity": "common",    "emoji": "🦎"},
    "Saltwater Crocodile":  {"value":  4_500, "xp": 1350, "rarity": "epic",     "emoji": "🐊"},
    "Perentie":             {"value":  2_800, "xp": 840, "rarity": "rare",      "emoji": "🦎"},
    "Southern Cassowary":   {"value":  3_500, "xp": 1050, "rarity": "rare",     "emoji": "🦤"},
    "Wedge-Tailed Eagle":   {"value":  3_000, "xp": 900, "rarity": "rare",      "emoji": "🦅"},
    "Common Wombat":        {"value":  2_000, "xp": 600, "rarity": "uncommon",  "emoji": "🦡"},
    "Inland Taipan":        {"value":  6_000, "xp": 1800, "rarity": "legendary","emoji": "🐍"},
    # Anatolia, Turkey · volcanic_highlands   (values ×0.9 — 2026-09-07 economy pass)
    "Anatolian Ground Squirrel":{"value":  3_150, "xp": 945, "rarity": "common",    "emoji": "🐿️"},
    "Chukar Partridge":     {"value":  3_420, "xp": 1026, "rarity": "common",    "emoji": "🐦"},
    "Bezoar Ibex":          {"value":  4_050, "xp": 1215, "rarity": "uncommon",  "emoji": "🐐"},
    "Anatolian Leopard":    {"value":  6_300, "xp": 1890, "rarity": "epic",      "emoji": "🐆"},
    "Anatolian Wolf":       {"value":  4_500, "xp": 1350, "rarity": "rare",      "emoji": "🐺"},
    "Anatolian Hyena":      {"value":  4_320, "xp": 1296, "rarity": "uncommon",  "emoji": "🐺"},
    "Caracal":              {"value":  4_950, "xp": 1485, "rarity": "rare",      "emoji": "🐈"},
    "Syrian Brown Bear":    {"value":  5_850, "xp": 1755, "rarity": "epic",      "emoji": "🐻"},
    "Griffon Vulture":      {"value":  4_680, "xp": 1404, "rarity": "rare",      "emoji": "🦅"},
    "Anatolian Golden Eagle":{"value": 7_200, "xp": 2160, "rarity": "legendary", "emoji": "🦅"},
    # Ancient Greece · cursed_ruins   (values ×0.8 — 2026-09-07 economy pass)
    "Kri-Kri Goat":         {"value":  4_000, "xp": 1200, "rarity": "common",    "emoji": "🐐"},
    "Hermann's Tortoise":   {"value":  4_400, "xp": 1320, "rarity": "common",    "emoji": "🐢"},
    "Grecian Jackal":       {"value":  4_800, "xp": 1440, "rarity": "uncommon",  "emoji": "🐺"},
    "Grecian Boar":         {"value":  5_600, "xp": 1680, "rarity": "uncommon",  "emoji": "🐗"},
    "Balkan Lynx":          {"value":  9_600, "xp": 2880, "rarity": "epic",      "emoji": "🐆"},
    "Grecian Wolf":         {"value":  7_200, "xp": 2160, "rarity": "rare",      "emoji": "🐺"},
    "Pindos Bear":          {"value":  8_800, "xp": 2640, "rarity": "epic",      "emoji": "🐻"},
    "Aegean Vulture":       {"value":  6_400, "xp": 1920, "rarity": "rare",      "emoji": "🦅"},
    "Mediterranean Monk Seal":{"value": 8_000,"xp": 2400, "rarity": "rare",      "emoji": "🦭"},
    "Olympian Eagle":       {"value": 12_000, "xp": 3600, "rarity": "legendary", "emoji": "🦅"},
    # The Caribbean · rainbow   (values ×0.7 — 2026-09-07 economy pass)
    "Scarlet Ibis":         {"value":  8_400, "xp": 2520, "rarity": "rare",      "emoji": "🦩"},
    "Green Iguana":         {"value":  9_100, "xp": 2730, "rarity": "rare",      "emoji": "🦎"},
    "Caribbean Flamingo":   {"value":  9_800, "xp": 2940, "rarity": "rare",      "emoji": "🦩"},
    "Hawksbill Turtle":     {"value": 12_600, "xp": 3780, "rarity": "epic",      "emoji": "🐢"},
    "Jamaican Boa":         {"value": 11_200, "xp": 3360, "rarity": "rare",      "emoji": "🐍"},
    "West Indian Manatee":  {"value": 15_400, "xp": 4620, "rarity": "epic",      "emoji": "🦭"},
    "Cuban Crocodile":      {"value": 17_500, "xp": 5250, "rarity": "legendary", "emoji": "🐊"},
    "Caribbean Reef Shark": {"value": 14_000, "xp": 4200, "rarity": "epic",      "emoji": "🦈"},
    "Queen Conch":          {"value": 10_500, "xp": 3150, "rarity": "rare",      "emoji": "🐚"},
    "Blue Marlin":          {"value": 35_000, "xp": 10500, "rarity": "legendary","emoji": "🐟"},
    # The Mediterranean Deep · abyssal_depths   (values ×0.7 — 2026-09-07 economy pass)
    "Lanternfish":          {"value": 10_500, "xp": 3150, "rarity": "rare",      "emoji": "🐟"},
    "Blackmouth Catshark":  {"value": 12_600, "xp": 3780, "rarity": "rare",      "emoji": "🦈"},
    "Giant Red Shrimp":     {"value": 11_200, "xp": 3360, "rarity": "rare",      "emoji": "🦐"},
    "Deep-Sea Anglerfish":  {"value": 15_400, "xp": 4620, "rarity": "epic",      "emoji": "🐡"},
    "Gulper Eel":           {"value": 16_800, "xp": 5040, "rarity": "epic",      "emoji": "🐍"},
    "Mediterranean Sperm Whale":{"value":24_500,"xp": 7350,"rarity":"legendary", "emoji": "🐋"},
    "Giant Squid":          {"value": 28_000, "xp": 8400, "rarity": "legendary","emoji": "🦑"},
    "Bluntnose Sixgill Shark":{"value":19_600,"xp": 5880, "rarity": "epic",      "emoji": "🦈"},
    "Common Fangtooth":     {"value": 14_000, "xp": 4200, "rarity": "epic",      "emoji": "🐡"},
    "Colossal Squid":       {"value": 35_000, "xp": 10500, "rarity": "legendary","emoji": "🦑"},
    # Roof of the World — the Himalayas · celestial_peaks   (values ×0.5 — 2026-09-07 economy pass)
    "Himalayan Marmot":     {"value": 17_500, "xp": 5250, "rarity": "rare",     "emoji": "🐿️"},
    "Bharal":               {"value": 20_000, "xp": 6000, "rarity": "rare",     "emoji": "🐐"},
    "Himalayan Tahr":       {"value": 22_500, "xp": 6750, "rarity": "epic",     "emoji": "🐐"},
    "Himalayan Monal":      {"value": 21_000, "xp": 6300, "rarity": "epic",     "emoji": "🦚"},
    "Himalayan Griffon":    {"value": 25_000, "xp": 7500, "rarity": "epic",     "emoji": "🦅"},
    "Red Panda":            {"value": 24_000, "xp": 7200, "rarity": "epic",     "emoji": "🐼"},
    "Wild Yak":             {"value": 30_000, "xp": 9000, "rarity": "legendary","emoji": "🐂"},
    "Bearded Vulture":      {"value": 27_500, "xp": 8250, "rarity": "legendary","emoji": "🦅"},
    "Himalayan Snow Leopard":{"value":45_000, "xp": 13500, "rarity": "legendary","emoji": "🐆"},
    "Tibetan Brown Bear":   {"value": 75_000, "xp": 22500, "rarity": "legendary","emoji": "🐻"},
}

# Rare animals sell for far more than common ones, so the cheapest rare of a region beats an average perfect common.
# Only the money: XP stays. The last three regions have no commons, so their step is smaller. Crates, bet limits, camp
# and quests read the values below, so they follow by themselves.
RARE_VALUE_X     = 2.2
RARE_VALUE_X_TOP = 1.5
RARE_TOP_BIOMES  = ("rainbow", "abyssal_depths", "celestial_peaks")
for _b, _roster in BIOME_ANIMALS.items():
    for _a in _roster:
        if ANIMAL_DATA[_a]["rarity"] in ("rare", "epic", "legendary"):
            ANIMAL_DATA[_a]["value"] = round(ANIMAL_DATA[_a]["value"] * (RARE_VALUE_X_TOP if _b in RARE_TOP_BIOMES else RARE_VALUE_X))

# Fallback icon for any animal whose own "emoji" is blank (currently all of them),
# so inventory / profile / record lines don't render a gap where an icon belongs.
ANIMAL_EMOJI = EMOJI["animal_fallback"]


# ─────────────────────────────────────────────
# EMOJIS / ICONS
# ─────────────────────────────────────────────

# All built from the EMOJI registry at the top of this file — edit ids there.
UPGRADE_EMOJI = EMOJI["upgrade"]

RARITY_KEYS = ("common", "uncommon", "rare", "epic", "legendary", "mythic")
RARITY_ICONS = {r: EMOJI[f"rarity_{r}"] for r in RARITY_KEYS}
# The one color table for rarity: cards, crates and the pictures all read it. Every color has a contrast of 3:1 or
# more on Discord's dark (#2B2D31) and light (#FFFFFF) cards, and the six stay apart for color-blind eyes. The sign
# and the word (rarity_text) always stand next to the color, so the color is never the only hint.
RARITY_RGB = {"common": 0x8D95AA, "uncommon": 0x039F62, "rare": 0x3D98EE,
              "epic": 0x9C64AC, "legendary": 0xCF7103, "mythic": 0xFD5A7A}
RARITY_WORDS = {r: r.capitalize() for r in RARITY_KEYS}

def rarity_text(rarity: str) -> str:
    """The one way to write a rarity: its sign, then its word."""
    return f"{RARITY_ICONS.get(rarity, '')} {RARITY_WORDS.get(rarity, str(rarity).capitalize())}".strip()

# A "shard" is just the rarity icon; a "crystal" has its own art.
SHARD_ICONS   = dict(RARITY_ICONS)
CRYSTAL_ICONS = {r: EMOJI[f"crystal_{r}"] for r in RARITY_KEYS}

TRIBE_EMOJIS = {
    "members":  EMOJI["tribe_members"], "kick":     EMOJI["tribe_kick"],
    "invite":   EMOJI["tribe_invite"],  "ban":      EMOJI["tribe_ban"],
    "leave":    EMOJI["tribe_leave"],   "leader":   EMOJI["tribe_leader"],
    "officer":  EMOJI["tribe_officer"], "tribe":    EMOJI["tribe"],
    "demote":   EMOJI["tribe_demote"],  "set_desc": EMOJI["tribe_set_desc"],
    "xp":       EMOJI["xp"],            "levels":   EMOJI["levels"],
    "sell_boost": EMOJI["sell_boost"],  "xp_boost": EMOJI["xp_boost"],
    "luck_boost": EMOJI["luck_boost"],  "stats":    EMOJI["stats"],
    "luck":     EMOJI["luck"],
}

USER_EMOJIS = {
    "profile":  EMOJI["profile"],   "stats":      EMOJI["stats"],
    "xp":       EMOJI["xp"],        "levels":     EMOJI["levels"],
    "sell_boost": EMOJI["sell_boost"], "xp_boost": EMOJI["xp_boost"],
    "luck_boost": EMOJI["luck_boost"], "luck":     EMOJI["luck"],
    "biome":    EMOJI["biome"],     "cooldown":   EMOJI["cooldown"],
    "level_up": EMOJI["level_up"],
}


# ─────────────────────────────────────────────
# TOOLS
# ─────────────────────────────────────────────

# Level needed to BUY a tool. Empty since 2026-10-11: players asked to spend their money as they earn it, so
# tools are gated by price alone again (biomes still need their level). Add entries to bring a gate back.
TOOL_MIN_LEVEL: dict[str, int] = {}


def tool_min_level(name: str) -> int:
    return int(TOOL_MIN_LEVEL.get(name, 1))


TOOLS = {
    "Bare Hands": {
        "description": "No tool. Everyone starts here.",
        "tier": 1, "price": 0, "currency": "money",
        "boost_luck": 0, "boost_xp": 0,
        "emoji": "🤲",
        "multi_catch": 1,
        "ammo_type": None,
    },
    "Slingshot": {
        "description": "A crude sling for small game.",
        "tier": 2, "price": 500, "currency": "money",
        "boost_luck": 1, "boost_xp": 1,
        "emoji": "🪃",
        "multi_catch": 1,
        "ammo_type": None,
    },
    "Hunting Knife": {
        "description": "A sharp blade for close encounters.",
        "tier": 3, "price": 2_000, "currency": "money",
        "boost_luck": 2, "boost_xp": 2,
        "emoji": "🔪",
        "multi_catch": 1,
        "ammo_type": None,
    },
    "Spear": {
        "description": "A wooden spear with a bone tip.",
        "tier": 4, "price": 8_000, "currency": "money",
        "boost_luck": 3, "boost_xp": 3,
        "emoji": "🗡️",
        "multi_catch": 1,
        "ammo_type": None,
    },
    "Shortbow": {
        "description": "A basic bow for forest hunting.",
        "tier": 5, "price": 25_000, "currency": "money",
        "boost_luck": 4, "boost_xp": 5,
        "emoji": "🏹",
        "multi_catch": 2,
        "ammo_type": "arrow",
    },
    "Longbow": {
        "description": "Greater range and precision.",
        "tier": 6, "price": 80_000, "currency": "money",
        "boost_luck": 5, "boost_xp": 6,
        "emoji": "🏹",
        "multi_catch": 2,
        "ammo_type": "arrow",
    },
    "Crossbow": {
        "description": "Mechanical precision for tough prey.",
        "tier": 7, "price": 250_000, "currency": "money",
        "boost_luck": 6, "boost_xp": 8,
        "emoji": "🎯",
        "multi_catch": 2,
        "ammo_type": "bolt",
    },
    "Musket": {
        "description": "A flintlock for serious hunters.",
        "tier": 8, "price": 750_000, "currency": "money",
        "boost_luck": 7, "boost_xp": 10,
        "emoji": "🔫",
        "multi_catch": 2,
        "ammo_type": "bullet",
    },
    "Hunting Rifle": {
        "description": "A bolt-action rifle for big game.",
        "tier": 9, "price": 2_000_000, "currency": "money",
        "boost_luck": 9, "boost_xp": 12,
        "emoji": "🔫",
        "multi_catch": 3,
        "ammo_type": "bullet",
    },
    "Shotgun": {
        "description": "Devastating at close range.",
        "tier": 10, "price": 5_000_000, "currency": "money",
        "boost_luck": 10, "boost_xp": 14,
        "emoji": "🔫",
        "multi_catch": 3,
        "ammo_type": "bullet",
    },
    "Sniper Rifle": {
        "description": "Long-range precision firearm.",
        "tier": 11, "price": 10_000_000, "currency": "money",
        "boost_luck": 12, "boost_xp": 16,
        "emoji": "🎯",
        "multi_catch": 3,
        "ammo_type": "bullet",
    },
    "Tranq Gun": {
        "description": "Sedates prey, raising rare catch chance.",
        "tier": 12, "price": 25_000_000, "currency": "money",
        "boost_luck": 15, "boost_xp": 18,
        "emoji": "💉",
        "multi_catch": 3,
        "ammo_type": "tranq_dart",
    },
    "Plasma Caster": {
        "description": "Energy weapon from a distant future.",
        "tier": 13, "price": 50_000_000, "currency": "money",
        "boost_luck": 18, "boost_xp": 22,
        "emoji": "⚡",
        "multi_catch": 4,
        "ammo_type": "energy_cell",
    },
    "Gravity Trap": {
        "description": "A field device that bends space to capture prey.",
        "tier": 14, "price": 100_000_000, "currency": "money",
        "boost_luck": 22, "boost_xp": 26,
        "emoji": "🌀",
        "multi_catch": 4,
        "ammo_type": "energy_cell",
    },
    "Soul Snare": {
        "description": "Ethereal chains that bind cursed beasts.",
        "tier": 15, "price": 250, "currency": "gems",
        "boost_luck": 26, "boost_xp": 30,
        "emoji": "🕸️",
        "multi_catch": 4,
        "ammo_type": "soul_shard",
    },
    "Void Bow": {
        "description": "An abyssal bow that fires arrows of darkness.",
        "tier": 16, "price": 350, "currency": "gems",
        "boost_luck": 30, "boost_xp": 35,
        "emoji": "🌑",
        "multi_catch": 4,
        "ammo_type": "soul_shard",
    },
    "Celestial Lance": {
        "description": "Forged from starlight and ancient prayers.",
        "tier": 17, "price": 500, "currency": "gems",
        "boost_luck": 35, "boost_xp": 40,
        "emoji": "✨",
        "multi_catch": 5,
        "ammo_type": "cosmic_round",
    },
    "Mythic Net": {
        "description": "A legendary net woven from mythic threads.",
        "tier": 18, "price": 700, "currency": "gems",
        "boost_luck": 40, "boost_xp": 46,
        "emoji": "🕸️",
        "multi_catch": 5,
        "ammo_type": "cosmic_round",
    },
    "Dragon Cannon": {
        "description": "A cannon powered by dragonfire.",
        "tier": 19, "price": 1_000, "currency": "gems",
        "boost_luck": 46, "boost_xp": 52,
        "emoji": "🐉",
        "multi_catch": 5,
        "ammo_type": "cosmic_round",
    },
    "Cosmic RPG": {
        "description": "The ultimate weapon — fires concentrated star energy.",
        "tier": 20, "price": 1_500, "currency": "gems",
        "boost_luck": 55, "boost_xp": 60,
        "emoji": "🚀",
        "multi_catch": 6,
        "ammo_type": "cosmic_round",
    },
    "Nuke Launcher": {
        "description": "LAUNCHES NUKES — BADA-BOOM!",
        "tier": 100, "price": 25_000, "currency": "gems",
        "boost_luck": 1_000, "boost_xp": 1_000,
        "emoji": "💥",
        "multi_catch": 10,
        "ammo_type": "nuke_only",
    },
}

# What a tool multiplies the MONEY of every hunted animal by (never XP, never the camp). Each tool earns more than the one
# before it, best coin ammo bought and paid, with no sell boost and with +500% (tests/test_better_pay.py checks this).
# The number drops where a tool starts to catch one more animal, so players are shown money per hunt, never this number.
TOOL_PAY = {
    "Bare Hands": 1.00, "Slingshot": 1.20, "Hunting Knife": 1.40, "Spear": 1.70,
    "Shortbow": 1.25, "Longbow": 1.35, "Crossbow": 1.30, "Musket": 1.56,
    "Hunting Rifle": 1.25, "Shotgun": 1.35, "Sniper Rifle": 1.45, "Tranq Gun": 1.95,
    "Plasma Caster": 1.42, "Gravity Trap": 1.50, "Soul Snare": 1.58, "Void Bow": 1.65,
    "Celestial Lance": 1.40, "Mythic Net": 1.50, "Dragon Cannon": 1.60, "Cosmic RPG": 1.50,
    "Nuke Launcher": 1.08,
}


def tool_pay(tool_name: str) -> float:
    return TOOL_PAY.get(tool_name, 1.0)


BIOME_TOOL_TIER = {
    "village":             1,
    "forest":              2,
    "woods":               3,
    "small_desert":        4,
    "sunken_coast":        5,
    "tundra":              6,
    "jungle":              7,
    "swamp":               8,
    "volcanic_highlands": 10,
    "cursed_ruins":       13,
    "rainbow":            15,
    "abyssal_depths":     17,
    "celestial_peaks":    19,
}


# ─────────────────────────────────────────────
# GEAR ROLES  ·  a stronger weapon is not a better one for every job
# ─────────────────────────────────────────────
# Tier still sets raw power, luck and XP. A tool's ROLE decides where it is the right pick, and the gaps are
# deliberately big — each role is clearly best at one job and clearly worse at another:
#   quiet    — tracking: far fewer spooks, less noise, much likelier to get the drop on an animal. Hits light.
#   power    — dangerous animal fights: hits half again as hard. Loud and clumsy on a trail.
#   capture  — collection goals, and ONLY collection goals: it lures the species a quest or your journal is
#              missing, helps a Perfect Catch quest along and finds more in collection events. None of it pays
#              when there is nothing to collect, so it never out-earns an ordinary tool. Hits light.
#   hauler   — loot: many more crate drops. Slow and heavy: weak in a fight, a bit clumsy on a trail.
#   slayer   — mythicals: meets them far more often and hits them very hard in a mythic fight. Weaker against
#              ordinary animals, and not subtle on the trail.
#   balanced — a little of everything, best at nothing.
TOOL_ROLES = {
    "Bare Hands":     "balanced",
    "Slingshot":      "quiet",
    "Hunting Knife":  "quiet",
    "Spear":          "slayer",
    "Shortbow":       "hauler",
    "Longbow":        "quiet",
    "Crossbow":       "capture",
    "Musket":         "power",
    "Hunting Rifle":  "hauler",
    "Shotgun":        "power",
    "Sniper Rifle":   "quiet",
    "Tranq Gun":      "capture",
    "Plasma Caster":  "power",
    "Gravity Trap":   "hauler",
    "Soul Snare":     "capture",
    "Void Bow":       "quiet",
    "Celestial Lance": "power",
    "Mythic Net":     "slayer",
    "Dragon Cannon":  "slayer",
    "Cosmic RPG":     "balanced",
    "Nuke Launcher":  "power",
}

# track_risk: % added to every non-Inspect tracking move · noise: swamp noise per step · ambush: + chance to get
# the drop on an animal · dmg: damage vs animals (and the base for mythics) · myth_dmg: extra on top vs mythicals ·
# myth_enc: x chance a hunt meets a mythical · crate: x chance a hunt drops a crate · capture_pp / lure /
# find_mult: the collection perks above.
ROLE_INFO = {
    "quiet": {
        "label": "Quiet", "emoji": "🤫",
        "track_risk": -15, "noise": -1, "ambush": 0.20, "dmg": 0.75, "myth_dmg": 1.0, "myth_enc": 1.0, "crate": 1.0,
        "capture_pp": 0.0, "lure": 0.0, "find_mult": 1.0,
        "blurb": "Fight damage -25%. On a trail -15% risk. In fights, a 20% better chance that you see the animal first (it starts with less HP).",
    },
    "power": {
        "label": "Strong", "emoji": "💥",
        "track_risk": 10, "noise": 2, "ambush": 0.0, "dmg": 1.5, "myth_dmg": 1.0, "myth_enc": 1.0, "crate": 1.0,
        "capture_pp": 0.0, "lure": 0.0, "find_mult": 1.0,
        "blurb": "Loud: +10% risk on a trail. Fight damage +50%.",
    },
    "capture": {
        "label": "Capture", "emoji": "🕸️",
        "track_risk": 0, "noise": 0, "ambush": 0.0, "dmg": 0.75, "myth_dmg": 1.0, "myth_enc": 1.0, "crate": 1.0,
        "capture_pp": 0.12, "lure": 0.35, "find_mult": 1.4,
        "blurb": "Fight damage -25%. Finds quest animals and new species more often (35%), +40% event finds. +12% chance for a Perfect Catch while you have a quest for it.",
    },
    "hauler": {
        "label": "Crate finder", "emoji": "🎒",
        "track_risk": 5, "noise": 1, "ambush": 0.0, "dmg": 0.75, "myth_dmg": 1.0, "myth_enc": 1.0, "crate": 1.6,
        "capture_pp": 0.0, "lure": 0.0, "find_mult": 1.0,
        "blurb": "Fight damage -25%, +5% risk on a trail. You find 60% more crates.",
    },
    "slayer": {
        "label": "Slayer", "emoji": "🐉",
        "track_risk": 4, "noise": 1, "ambush": 0.0, "dmg": 0.9, "myth_dmg": 1.9, "myth_enc": 1.4, "crate": 1.0,
        "capture_pp": 0.0, "lure": 0.0, "find_mult": 1.0,
        "blurb": "Animal fight damage -10%, +4% risk on a trail. You meet 40% more Mythicals and do 90% more damage to them.",
    },
    "balanced": {
        "label": "Balanced", "emoji": "⚖️",
        "track_risk": 0, "noise": 0, "ambush": 0.0, "dmg": 1.0, "myth_dmg": 1.0, "myth_enc": 1.0, "crate": 1.0,
        "capture_pp": 0.03, "lure": 0.0, "find_mult": 1.1,
        "blurb": "Good at everything. +10% event finds. +3% chance for a Perfect Catch while you have a quest for it.",
    },
}


# What the shop says about the first tools, without numbers. Same perks as "blurb". The strong side comes last.
ROLE_PLAIN = {
    "quiet":    "Not the strongest in fights, but fewer animals run away from you.",
    "power":    "A bit loud, but it hits much harder in fights.",
    "capture":  "Not the strongest in fights, but good for quests and new species.",
    "hauler":   "Not the strongest in fights, but it finds more crates.",
    "slayer":   "The best against Mythicals (monsters). You also meet more of them.",
    "balanced": "Good at everything.",
}
ROLE_PLAIN_MAX_TIER = 7


def tool_shop_blurb(tool_name: str) -> str:
    role = tool_role(tool_name)
    return ROLE_PLAIN[role] if TOOLS[tool_name]["tier"] <= ROLE_PLAIN_MAX_TIER else ROLE_INFO[role]["blurb"]


TOOL_POWER_MAX = max(t["tier"] for t in TOOLS.values() if t["tier"] < 100)


def tool_stats(tool_name: str) -> str:
    """The one line about a tool's numbers, the same before and after buying it. Power is the tool's tier."""
    t = TOOLS[tool_name]
    n = t.get("multi_catch", 1)
    return (f"Luck +{t['boost_luck']}%, XP +{t['boost_xp']}%, Power {t['tier']}" + (f" of {TOOL_POWER_MAX}" if t["tier"] <= TOOL_POWER_MAX else "")
            + (f", {n} animals a hunt" if n > 1 else ""))


def tool_role(tool_name: str) -> str:
    return TOOL_ROLES.get(tool_name, "balanced")


def tool_role_info(tool_name: str) -> dict:
    return ROLE_INFO[tool_role(tool_name)]


# ─────────────────────────────────────────────
# BIOMES ON EARTH  ·  location + world-map position
# ─────────────────────────────────────────────
# Biomes keep their fantasy names; each is also a real place on Earth.
# map_x is 0–100, left→right on the world map, and drives travel time
# (opposite edges ≈ TRAVEL_MAX_MIN apart). map_image is a hosted URL,
# empty until the art is uploaded.  WORLD_MAP_URL is the overview image.
#
# WORLD_MAP_URL is only a seed: app.py keeps a fresh copy at runtime (the
# Discord CDN signature expires) via the /attachments/refresh-urls endpoint
# and persists it in runtime_state.json — see world_map_url() there.

WORLD_MAP_URL = "https://cdn.discordapp.com/attachments/1505452596834467850/1546352341635039262/world_map.png?ex=6a9f7858&is=6a9e26d8&hm=8b111466048d8655881cdc959377a45b8cae8fc56914c75173d0587394767003"

BIOME_REGION = {
    "village":            {"region": "The Pacific Northwest",  "continent": "North America", "map_x":  6, "map_image": ""},
    "forest":             {"region": "The British Isles",      "continent": "Europe",        "map_x": 43, "map_image": ""},
    "woods":              {"region": "Scandinavia",            "continent": "Europe",        "map_x": 50, "map_image": ""},
    "small_desert":       {"region": "Egypt & the Sahara",     "continent": "Africa",        "map_x": 54, "map_image": ""},
    "sunken_coast":       {"region": "The North Atlantic",     "continent": "Atlantic Ocean","map_x": 27, "map_image": ""},
    "tundra":             {"region": "The Transylvanian Alps",       "continent": "Europe",        "map_x": 57, "map_image": ""},
    "jungle":             {"region": "Southeast Asia & Japan",       "continent": "Asia",          "map_x": 85, "map_image": ""},
    "swamp":              {"region": "Southeast Australian Wetlands", "continent": "Oceania",       "map_x": 92, "map_image": ""},
    "volcanic_highlands": {"region": "Anatolia",               "continent": "Asia",          "map_x": 58, "map_image": ""},
    "cursed_ruins":       {"region": "Ancient Greece",         "continent": "Europe",        "map_x": 55, "map_image": ""},
    "rainbow":            {"region": "The Caribbean",          "continent": "North America", "map_x": 20, "map_image": ""},
    "abyssal_depths":     {"region": "The Mediterranean Deep", "continent": "Europe",        "map_x": 53, "map_image": ""},
    "celestial_peaks":    {"region": "The Himalayas",          "continent": "Asia",          "map_x": 70, "map_image": ""},
}

def biome_region(biome: str) -> dict:
    return BIOME_REGION.get(biome, {"region": BIOME_NAMES.get(biome, biome),
                                    "continent": "", "map_x": 50, "map_image": ""})

def biome_location_line(biome: str) -> str:
    r = biome_region(biome)
    tail = f", {r['continent']}" if r.get("continent") else ""
    return f"{r['region']}{tail}"


# ─────────────────────────────────────────────
# GLOBAL SIGHHTING — clue flavor
# ─────────────────────────────────────────────
# One of these is picked at random each time the tracker's clue count updates,
# so the in-progress announcement reads like an unfolding investigation
# instead of a bare counter ticking up.
SIGHTING_CLUE_FLAVORS = [
    "Massive claw marks were found beside the river.",
    "A hunter's trail camera caught only a blur and two glowing eyes.",
    "Something dragged a full-grown animal carcass a hundred yards uphill.",
    "Trees at head height show fresh gouges no known animal could leave.",
    "Local hunters report an unfamiliar call echoing after dark.",
    "A patch of undergrowth was flattened as if something enormous rested there.",
    "Footprints were found, then vanished mid-stride.",
    "Something knocked over a supply cache and left no other trace.",
    "A low growl was picked up on someone's voice memo. Nobody wants to share it.",
    "Fresh tracks circle back on themselves — whatever it is, it's watching.",
]

# ─────────────────────────────────────────────
# WORLD CONDITIONS  ·  Idle Hunter V2, Phase 6
# ─────────────────────────────────────────────
# A rotating per-region weather/wildlife state. A few biomes are "enhanced" at
# any moment (see the rotation task in app.py); the rest are Normal. Every
# multiplier defaults to 1.0 — only list the ones a condition actually changes.
# Kept deliberately small; grow it once the loop is proven.
WORLD_CONDITIONS = {
    "heavy_rain": {
        "name": "Heavy Rain", "emoji": EMOJI["rain_cloud"], "duration": 4 * 3600,
        "rare_mult": 1.15, "myth_mult": 1.05,
        "blurb": "Tracks set deep in the mud and scent hangs low. Perfect Catches come a little more often (+15%) and Mythicals are slightly likelier.",
    },
    "migration": {
        "name": "Migration", "emoji": "🦌", "duration": 4 * 3600,
        "rare_mult": 1.30,
        "blurb": "The herds are moving through in numbers. Perfect Catches come much more often (+30%) — it does not change which species appear.",
    },
    "strange_tracks": {
        "name": "Strange Tracks", "emoji": "🐾", "duration": 3 * 3600,
        "myth_mult": 1.35,
        "blurb": "Prints that don't match anything in the guide. Mythical encounters are +35% likelier here.",
    },
    "trading_boom": {
        "name": "Trading Boom", "emoji": EMOJI["coin_sample"], "duration": 3 * 3600,
        "sell_mult": 1.15,
        "blurb": "Buyers are paying over the odds. Animals you catch while hunting here are worth +15% (Idle Camp hauls are not affected).",
    },
    "clear_skies": {
        "name": "Clear Skies", "emoji": EMOJI["sun"], "duration": 3 * 3600,
        "xp_mult": 1.15,
        "blurb": "Perfect visibility and easy going. Every hunt here gives +15% XP.",
    },
    "predators_stirring": {
        "name": "Predators Stirring", "emoji": "🐺", "duration": 3 * 3600,
        "myth_mult": 1.20, "rare_mult": 1.08,
        "blurb": "The big animals are restless and bold. Mythicals are likelier (+20%) and Perfect Catches come slightly more often (+8%).",
    },
    "aurora": {
        "name": "Aurora", "emoji": EMOJI["milky_way"], "duration": 3 * 3600,
        "rare_mult": 1.12, "xp_mult": 1.10,
        "blurb": "Lights in the sky and animals acting strange beneath them. Perfect Catches +12% more often and +10% hunt XP.",
    },
}

# How many regions carry a (non-Normal) condition at once.
WORLD_CONDITION_SLOTS = 3
# Post-world-condition hard caps so stacking luck + event + condition can't
# trivialise rarity.
MYTH_ENCOUNTER_MAX_WORLD = 0.075
RARE_CATCH_MAX_WORLD     = 0.45


# ─────────────────────────────────────────────
# TRACKING  ·  Idle Hunter V2, Phase 11-15
# ─────────────────────────────────────────────
# A mythic roll no longer drops you straight into the fight — first you TRACK the
# creature over 2-4 decisions. `risk` is the base % chance the creature spooks (a
# mistake); `progress` is trail points gained on a clean choice. Two mistakes and
# it's gone. A clean track buys you an edge in the fight that follows.
#
# The base numbers are only the starting point. What is in front of you (the scene),
# the region you are in (BIOME_RULES) and the gear in your hands (TOOL_ROLES) each
# move them — see app.py's _track_action_stats.
TRACKING_ACTIONS = {
    "follow":  {"label": "Follow the trail", "emoji": "🐾", "risk": 12, "progress": 2},
    "observe": {"label": "Inspect the sign", "emoji": EMOJI["telescope"], "risk": 0,  "progress": 1},
    "flank":   {"label": "Sneak around",     "emoji": "🌲", "risk": 22, "progress": 3},
    "push":    {"label": "Rush in",          "emoji": EMOJI["high_voltage_sign"], "risk": 40, "progress": 4},
}

# A trail is only "found" once you have this share of the goal; Inspecting alone (+1 a step) cannot
# get there on a long trail before the track goes cold TRACK_EXTRA_STEPS steps past the planned length.
TRACK_MIN_PROGRESS_FRAC = 0.6
TRACK_EXTRA_STEPS = 3

# Reading the scene. The favored move for the scene on screen is safer and gains a point more;
# a move the scene punishes is riskier and gains a point less. Clues are right TRACK_CLUE_RELIABILITY
# of the time — otherwise the ground is deceiving you: the obvious move earns nothing extra and
# a different one was actually best. A scene that misleads often (not always) shows a "doubt" line.
TRACK_FAV_RISK        = 30
TRACK_FAV_PROGRESS    = 1
TRACK_BAD_RISK        = 25
TRACK_BAD_PROGRESS    = 1
TRACK_CLUE_RELIABILITY = 0.8
TRACK_DOUBT_IF_MISLED  = 0.6      # chance the "doubt" line shows when the clue is misleading ...
TRACK_DOUBT_IF_TRUE    = 0.15     # ... and when it is not (so the tell is useful, never certain)
TRACK_DOUBT_LINES = [
    "Something about this sign sits oddly with you.",
    "It's all a little too tidy.",
    "You can't shake the feeling you're missing something.",
    "The sign is clear — but the quiet around it is wrong.",
]
TRACK_SQUALL_RISK = 10            # rainbow region: a squall makes every move but waiting this much riskier

# Each scene: what you SEE (`text`), what a good tracker would INFER (`hint`), the move it favors (`fav`)
# and the move(s) it punishes (`bad`). Every action is favored by three scenes.
TRACKING_SCENES = [
    {"key": "mud",       "title": "🟤 Muddy Footprints",
     "text": "The ground is soft and wet. Every print is sharp-edged — heel depth, toe splay, even a drag mark where something heavy shifted its weight.",
     "hint": "Soft ground keeps a print for hours, and these are readable.",
     "fav": "observe", "bad": ["push"]},
    {"key": "camp",      "title": "⛺ A Wrecked Camp",
     "text": "A tent torn open, a cold fire, gear thrown wide. The tracks lead away from it, unbothered.",
     "hint": "Whatever happened here left a story on the ground — and nothing suggests it is watching.",
     "fav": "observe", "bad": ["push"]},
    {"key": "feathers",  "title": "🪶 Scattered Feathers",
     "text": "A kill site, picked clean and abandoned. The trail continues, heavier now.",
     "hint": "A fed predator moves slowly. The sign is fresh and easy to read — there is no hurry.",
     "fav": "observe", "bad": ["push"]},
    {"key": "clearing",  "title": "🌾 An Exposed Clearing",
     "text": "The trees open onto flat, bare ground with no cover for fifty meters. The trail crosses it in a straight line, and the far edge is in shadow.",
     "hint": "Anything watching from that shadow would see you the whole way across.",
     "fav": "flank", "bad": ["follow", "push"]},
    {"key": "river",     "title": "🏞️ A River Crossing",
     "text": "The trail meets fast water and picks up again on the far bank. It waded straight across.",
     "hint": "The current is loud and cold; keep low and wide and the water covers you.",
     "fav": "flank", "bad": ["push"]},
    {"key": "sound",     "title": "🔊 Movement Ahead",
     "text": "Brush shifts a hundred meters out. No wind. It knows the woods better than you do.",
     "hint": "It is close enough to hear you coming straight at it.",
     "fav": "flank", "bad": ["follow"]},
    {"key": "fading",    "title": "🍂 A Fading Trail",
     "text": "Hard, dry ground. The prints thin to scuffs, then to a few pressed blades of grass. A breeze is already lifting the last of the scent.",
     "hint": "In an hour there will be nothing left to follow.",
     "fav": "push", "bad": ["observe"]},
    {"key": "blood",     "title": f"{EMOJI['drop_of_blood']} A Blood Trail",
     "text": "Dark spots on the leaves — not yours, not fresh prey. Something is hurt, or something ate well.",
     "hint": "A wounded animal tires fast and does not run far — but it will not stay hurt forever.",
     "fav": "push", "bad": ["observe"]},
    {"key": "scratches", "title": f"{EMOJI['wood']} Claw Marks",
     "text": "Gouges in the bark, far higher than they have any right to be. You're close.",
     "hint": "A territory marker. It knows this ground, and it will slip away if you hesitate.",
     "fav": "push", "bad": ["observe"]},
    {"key": "prints",    "title": "🐾 Deep Prints",
     "text": "The tracks press deep and fresh into the ground, spaced wide. It was moving, and not long ago.",
     "hint": "Fresh, steady and unhurried — it has not noticed it is being followed.",
     "fav": "follow", "bad": ["observe"]},
    {"key": "branches",  "title": f"{EMOJI['herb']} Broken Branches",
     "text": "Green wood snapped at shoulder height. Whatever came through was tall and in no hurry to go around.",
     "hint": "A straight, careless path. It is not hiding where it goes.",
     "fav": "follow", "bad": ["push"]},
    {"key": "ridge",     "title": "⛰️ A Game Trail",
     "text": "A narrow path along a ridge, worn smooth by many animals. The prints keep to it and never wander.",
     "hint": "A well-used route — easy to keep pace on, awkward to leave.",
     "fav": "follow", "bad": ["flank"]},
]

# minutes a tracking sequence stays open before it's abandoned
TRACKING_EXPIRE_MIN = 20


# ─────────────────────────────────────────────
# BIOME RULES  ·  every region plays differently
# ─────────────────────────────────────────────
# One rule per region, and it changes decisions rather than numbers: where the same move is
# safe in one place and costly in another. `track` shapes the approach to a mythic creature
# (the multi-step tracking sequence); `fight` shapes dangerous-animal encounters there.
# `blurb` / `fight_blurb` are what players read. Keys understood by app.py:
#   track:  risk{action:±%}  progress{action:±n}  extra_steps  step_hp{action|"*":hp}  mistake_hp
#           forgive  misread(p)  observe_steadies  noise(threshold)  warmth(start)+warmth_cost+frost_hp
#           investigate  squall(p)
#   fight:  ambush(+p)  flee_strike(±p)  turn_hp(after_turn, hp)  loud_hit(p)
BIOME_RULES = {
    "village": {
        "name": "Familiar Ground",
        "blurb": "There is a lot of noise here, so your first mistake on a trail does not count.",
        "track": {"forgive": 1},
    },
    "forest": {
        "name": "Thick Cover",
        "blurb": "Plants hide you here. On a trail, **Sneak around** is safer (-10% risk). **Rush in** is not (+6% risk).",
        "fight": {"ambush": 0.10},
        "fight_blurb": "You can hide here: a 10% better chance that you see the animal first. Then it starts with less HP.",
        "track": {"risk": {"flank": -10, "push": 6}},
    },
    "woods": {
        "name": "Clear Footprints",
        "blurb": "You see every footprint here. When you follow an animal, press **Inspect**: it helps you more here than in other regions.",
        "fight": {"ambush": 0.06},
        "fight_blurb": "It is quiet here: a 6% better chance that you see the animal first. Then it starts with less HP.",
        "track": {"progress": {"observe": 1}},
    },
    "small_desert": {
        "name": "Mirage",
        "blurb": "The heat makes it hard to see: 40% of the clues on a trail are wrong. After Inspect, the next clue is always right.",
        "fight": {"turn_hp": (3, 2)},
        "fight_blurb": "It is very hot: from round 3 of a fight you lose 2 HP every round.",
        "track": {"misread": 0.4, "observe_steadies": True},
    },
    "sunken_coast": {
        "name": "Rising Tide",
        "blurb": "The sea washes footprints away: you have one step less to finish a trail.",
        "fight": {"flee_strike": -0.15},
        "fight_blurb": "Open sand: when you flee, you get hit less often (-15%).",
        "track": {"extra_steps": -1},
    },
    "tundra": {
        "name": "Bitter Cold",
        "blurb": "Every step on a trail makes you colder. Sneak around and Inspect count double. When you have no warmth left, each step costs 6 HP.",
        "fight": {"turn_hp": (2, 3)},
        "fight_blurb": "It is very cold: from round 2 of a fight you lose 3 HP every round.",
        "track": {"warmth": 4, "warmth_cost": {"follow": 1, "observe": 2, "flank": 2, "push": 1}, "frost_hp": 6},
    },
    "jungle": {
        "name": "Heavy Scent",
        "blurb": "Animals are easy to smell here. On a trail, Follow gives one extra point, but rushing is loud (+12% risk).",
        "fight": {"flee_strike": 0.15, "ambush": 0.04},
        "fight_blurb": "A 4% better chance that you see the animal first. But when you flee you get hit more often (+15%).",
        "track": {"progress": {"follow": 1}, "risk": {"push": 12}},
    },
    "swamp": {
        "name": "Noisy Water",
        "blurb": "Every step in the water makes noise (rushing makes 2, Inspect makes it less). At 3 noise something bites you. Quiet tools help, loud tools make it worse.",
        "fight": {"loud_hit": 0.30},
        "fight_blurb": "A Power Attack is loud: 3 times out of 10 a second animal comes and hits you too.",
        "track": {"noise": 3},
    },
    "volcanic_highlands": {
        "name": "Ember Heat",
        "blurb": "It is very hot: every step on a trail costs 3 HP, and Inspect costs 7.",
        "fight": {"turn_hp": (1, 2)},
        "fight_blurb": "It is very hot: you lose 2 HP every round of a fight.",
        "track": {"step_hp": {"*": 3, "observe": 7}},
    },
    "cursed_ruins": {
        "name": "Strange Markings",
        "blurb": "You can Investigate strange stones, two times on each trail. You find a shorter way (+3 points), nothing, or a trap that costs HP.",
        "track": {"investigate": True},
    },
    "rainbow": {
        "name": "Fickle Squalls",
        "blurb": "Storms come and go. In a storm every move on a trail has +10% risk, only Inspect is safe.",
        "track": {"squall": 0.3},
    },
    "abyssal_depths": {
        "name": "Crushing Dark",
        "blurb": "It is deep and dark: every mistake on a trail also costs 10 HP.",
        "track": {"mistake_hp": 10},
    },
    "celestial_peaks": {
        "name": "Thin Air",
        "blurb": "You see far here, so every clue on a trail is right. But the air is thin: rushing costs 8 HP and sneaking around costs 4.",
        "track": {"misread": 0.0, "step_hp": {"push": 8, "flank": 4}},
    },
}


# Explore Mode map art — application emoji uploaded for the on-foot map (fetched from the CDN and layered by the
# renderer: grass is the bottom layer). "huntress" will be added alongside "hunter" when that art exists.
# ── Explore map art + what each prop DOES (from the asset pack; every effect is automatic, no extra buttons) ──
# id -> application emoji. The id is category__biome__object; the emoji name is the first 32 characters of it.
# landmark__tundra__frozen_pond has no emoji yet: it is drawn procedurally until one is added here.
EXPLORE_ASSET_ART = {
    "discovery__shared__deer_rabbit_squirrel_gathering": "<:discovery__shared__deer_rabbit_s:1559429205148827750>",
    "discovery__shared__red_berry_patch": "<:discovery__shared__red_berry_pat:1559429210504953936>",
    "discovery__shared__fox_supply_stash": "<:discovery__shared__fox_supply_st:1559429206738210837>",
    "discovery__shared__golden_pawprint_trail": "<:discovery__shared__golden_pawpri:1559429207983915038>",
    "discovery__shared__abandoned_tent_campsite": "<:discovery__shared__abandoned_ten:1559429203139498024>",
    "discovery__shared__wildflower_clearing": "<:discovery__shared__wildflower_cl:1559429211939405834>",
    "discovery__shared__purple_rune_monument": "<:discovery__shared__purple_rune_m:1559429209057796218>",
    "discovery__shared__abandoned_supply_bag": "<:discovery__shared__abandoned_sup:1559429201097134120>",
    "landmark__abyssal_depths__glowing_anemone_cluster": "<:landmark__abyssal_depths__glowin:1559429010004508773>",
    "landmark__abyssal_depths__luminous_coral": "<:landmark__abyssal_depths__lumino:1559429011405275168>",
    "hazard__abyssal_depths__hydrothermal_vent": "<:hazard__abyssal_depths__hydrothe:1559429310748692582>",
    "landmark__celestial_peaks__cloud_rock_spires": "<:landmark__celestial_peaks__cloud:1559429012856774686>",
    "landmark__celestial_peaks__floating_crystal_island": "<:landmark__celestial_peaks__float:1559429014316384326>",
    "landmark__celestial_peaks__star_crystal_cluster": "<:landmark__celestial_peaks__star_:1559429015591460906>",
    "landmark__cursed_ruins__fallen_column": "<:landmark__cursed_ruins__fallen_c:1559429017298280488>",
    "landmark__cursed_ruins__stone_rubble": "<:landmark__cursed_ruins__stone_ru:1559429020356050954>",
    "landmark__cursed_ruins__ruined_stone_arch": "<:landmark__cursed_ruins__ruined_s:1559429018783186964>",
    "hazard__desert__flowering_cactus": "<:hazard__desert__flowering_cactus:1559429312019566613>",
    "landmark__desert__sand_dune": "<:landmark__desert__sand_dune:1559428992254091396>",
    "landmark__desert__sandstone_arch": "<:landmark__desert__sandstone_arch:1559428993290211349>",
    "obstacle__desert__layered_sandstone_boulder": "<:obstacle__desert__layered_sandst:1559429052585082890>",
    "obstacle__forest__mossy_boulder": "<:obstacle__forest__mossy_boulder:1559429053860020324>",
    "obstacle__forest__oak_tree": "<:obstacle__forest__oak_tree:1559429055076499486>",
    "landmark__jungle__giant_fern": "<:landmark__jungle__giant_fern:1559428994959409253>",
    "obstacle__jungle__palm_tree": "<:obstacle__jungle__palm_tree:1559429056297046037>",
    "landmark__rainbow__pastel_crystal_cluster": "<:landmark__rainbow__pastel_crysta:1559428996536606780>",
    "landmark__rainbow__rainbow_canopy_tree": "<:landmark__rainbow__rainbow_canop:1559428998012870716>",
    "landmark__sunken_coast__boat_wreck": "<:landmark__sunken_coast__boat_wre:1559428999070097429>",
    "landmark__sunken_coast__broken_wooden_jetty": "<:landmark__sunken_coast__broken_w:1559429000781234176>",
    "obstacle__sunken_coast__driftwood_log": "<:obstacle__sunken_coast__driftwoo:1559429057312063539>",
    "obstacle__sunken_coast__jagged_sea_stack": "<:obstacle__sunken_coast__jagged_s:1559429058675220510>",
    "landmark__sunken_coast__rocky_tide_pool": "<:landmark__sunken_coast__rocky_ti:1559429001947127929>",
    "obstacle__swamp__mangrove_roots": "<:obstacle__swamp__mangrove_roots:1559429060075978752>",
    "hazard__swamp__muddy_pond": "<:hazard__swamp__muddy_pond:1559429313219264612>",
    "landmark__swamp__cattail_reeds": "<:landmark__swamp__cattail_reeds:1559429003083915334>",
    "obstacle__swamp__twisted_moss_tree": "<:obstacle__swamp__twisted_moss_tr:1559429061346861056>",
    "landmark__tundra__frozen_ice_arch": "<:landmark__tundra__frozen_ice_arc:1559429004354789467>",
    "obstacle__tundra__blue_ice_boulder": "<:obstacle__tundra__blue_ice_bould:1559429062584303656>",
    "obstacle__tundra__snow_pine": "<:obstacle__tundra__snow_pine:1559429063532220466>",
    "hazard__tundra__deep_snowdrift": "<:hazard__tundra__deep_snowdrift:1559429314309525604>",
    "landmark__village__flowering_bush": "<:landmark__village__flowering_bus:1559429007404044438>",
    "obstacle__village__maple_tree": "<:obstacle__village__maple_tree:1559429064719081522>",
    "hazard__volcano__glowing_basalt_rock": "<:hazard__volcano__glowing_basalt_:1559429316809597018>",
    "hazard__volcano__active_volcano": "<:hazard__volcano__active_volcano:1559429315593113600>",
    "hazard__volcano__steam_vent": "<:hazard__volcano__steam_vent:1559429318105636864>",
    "obstacle__woods__dark_fir_tree": "<:obstacle__woods__dark_fir_tree:1559429066233352262>",
    "landmark__woods__mushroom_log": "<:landmark__woods__mushroom_log:1559429008796422246>",
    "ground__abyssal_depths__dark_seabed": "<:ground__abyssal_depths__dark_sea:1559429260337356851>",
    "ground__celestial_peaks__starry_stone": "<:ground__celestial_peaks__starry_:1559429262392557691>",
    "ground__cursed_ruins__mossy_paving": "<:ground__cursed_ruins__mossy_pavi:1559429263919419462>",
    "ground__desert__golden_sand": "<:ground__desert__golden_sand:1559429265261600902>",
    "ground__dirt__brown_dirt": "<:ground__dirt__brown_dirt:1559429266469556347>",
    "ground__forest__leafy_floor": "<:ground__forest__leafy_floor:1559429268012924969>",
    "ground__jungle__damp_leaf_floor": "<:ground__jungle__damp_leaf_floor:1559429269766152192>",
    "ground__lava__molten_lava": "<:ground__lava__molten_lava:1559429271158657074>",
    "ground__rainbow__pastel_grass": "<:ground__rainbow__pastel_grass:1559429272362287125>",
    "ground__sunken_coast__wet_beach_sand": "<:ground__sunken_coast__wet_beach_:1559429273897533481>",
    "ground__swamp__muddy_ground": "<:ground__swamp__muddy_ground:1559429275482988574>",
    "ground__tundra__snow_ice_ground": "<:ground__tundra__snow_ice_ground:1559429276795928606>",
    "ground__village__meadow_grass": "<:ground__village__meadow_grass:1559429278670790716>",
    "ground__volcano__cracked_basalt": "<:ground__volcano__cracked_basalt:1559429280109437008>",
    "ground__water__blue_water": "<:ground__water__blue_water:1559429281430503434>",
    "ground__woods__pine_needle_floor": "<:ground__woods__pine_needle_floor:1559429282684477461>",
}

# trig: enter (walk onto it) · bump (walk into a blocked tile) · approach (end a step next to a blocked tile)
# eff: none/bump · damage(hp) · heal(hp) · push_back(tiles,hp) · slide(tiles) · reveal(radius_tiles) · loot(pool)
#      collection(stamp) · cover · spawn_group(max_animals) · block   (once = once per placed prop per expedition)
EXPLORE_PROPS = {
    "discovery__shared__deer_rabbit_squirrel_gathering": dict(biome="shared", cat="discovery", walk=True, trig="enter", eff="spawn_group", par={"max_animals": 3}, once=True, name="deer rabbit squirrel gathering"),
    "discovery__shared__red_berry_patch": dict(biome="shared", cat="discovery", walk=True, trig="enter", eff="heal", par={"hp": 5}, once=True, name="red berry patch"),
    "discovery__shared__fox_supply_stash": dict(biome="shared", cat="discovery", walk=True, trig="enter", eff="loot", par={"pool": "small_supplies"}, once=True, name="fox supply stash"),
    "discovery__shared__golden_pawprint_trail": dict(biome="shared", cat="discovery", walk=True, trig="enter", eff="reveal", par={"radius_tiles": 4}, once=True, name="golden pawprint trail"),
    "discovery__shared__abandoned_tent_campsite": dict(biome="shared", cat="discovery", walk=True, trig="enter", eff="loot", par={"pool": "small_supplies"}, once=True, name="abandoned tent campsite"),
    "discovery__shared__wildflower_clearing": dict(biome="shared", cat="discovery", walk=True, trig="enter", eff="collection", par={"stamp": "wildflower_clearing"}, once=True, name="wildflower clearing"),
    "discovery__shared__purple_rune_monument": dict(biome="shared", cat="discovery", walk=False, trig="approach", eff="collection", par={"stamp": "rune_monument"}, once=True, name="purple rune monument"),
    "discovery__shared__abandoned_supply_bag": dict(biome="shared", cat="discovery", walk=True, trig="enter", eff="loot", par={"pool": "compatible_basic_ammo"}, once=True, name="abandoned supply bag"),
    "landmark__abyssal_depths__glowing_anemone_cluster": dict(biome="abyssal_depths", cat="landmark", walk=True, trig="enter", eff="cover", par={}, once=False, name="glowing anemone cluster"),
    "landmark__abyssal_depths__luminous_coral": dict(biome="abyssal_depths", cat="landmark", walk=True, trig="enter", eff="reveal", par={"radius_tiles": 3}, once=True, name="luminous coral"),
    "hazard__abyssal_depths__hydrothermal_vent": dict(biome="abyssal_depths", cat="hazard", walk=True, trig="enter", eff="push_back", par={"tiles": 1, "hp": 2}, once=False, name="hydrothermal vent"),
    "landmark__celestial_peaks__cloud_rock_spires": dict(biome="celestial_peaks", cat="landmark", walk=False, trig="approach", eff="collection", par={"stamp": "cloud_spires"}, once=True, name="cloud rock spires"),
    "landmark__celestial_peaks__floating_crystal_island": dict(biome="celestial_peaks", cat="landmark", walk=False, trig="approach", eff="collection", par={"stamp": "floating_crystal"}, once=True, name="floating crystal island"),
    "landmark__celestial_peaks__star_crystal_cluster": dict(biome="celestial_peaks", cat="landmark", walk=False, trig="bump", eff="heal", par={"hp": 3}, once=True, name="star crystal cluster"),
    "landmark__cursed_ruins__fallen_column": dict(biome="cursed_ruins", cat="landmark", walk=False, trig="bump", eff="reveal", par={"radius_tiles": 2}, once=True, name="fallen column"),
    "landmark__cursed_ruins__stone_rubble": dict(biome="cursed_ruins", cat="landmark", walk=False, trig="bump", eff="loot", par={"pool": "small_cash"}, once=True, name="stone rubble"),
    "landmark__cursed_ruins__ruined_stone_arch": dict(biome="cursed_ruins", cat="landmark", walk=True, trig="enter", eff="collection", par={"stamp": "ruined_arch"}, once=True, name="ruined stone arch"),
    "hazard__desert__flowering_cactus": dict(biome="small_desert", cat="hazard", walk=False, trig="bump", eff="damage", par={"hp": 1}, once=False, name="flowering cactus"),
    "landmark__desert__sand_dune": dict(biome="small_desert", cat="landmark", walk=True, trig="enter", eff="push_back", par={"tiles": 1, "hp": 0}, once=False, name="sand dune"),
    "landmark__desert__sandstone_arch": dict(biome="small_desert", cat="landmark", walk=False, trig="bump", eff="reveal", par={"radius_tiles": 3}, once=True, name="sandstone arch"),
    "obstacle__desert__layered_sandstone_boulder": dict(biome="small_desert", cat="obstacle", walk=False, trig="bump", eff="bump", par={}, once=False, name="layered sandstone boulder"),
    "obstacle__forest__mossy_boulder": dict(biome="forest", cat="obstacle", walk=False, trig="bump", eff="bump", par={}, once=False, name="mossy boulder"),
    "obstacle__forest__oak_tree": dict(biome="forest", cat="obstacle", walk=False, trig="bump", eff="bump", par={}, once=False, name="oak tree"),
    "landmark__jungle__giant_fern": dict(biome="jungle", cat="landmark", walk=True, trig="enter", eff="cover", par={}, once=False, name="giant fern"),
    "obstacle__jungle__palm_tree": dict(biome="jungle", cat="obstacle", walk=False, trig="bump", eff="bump", par={}, once=False, name="palm tree"),
    "landmark__rainbow__pastel_crystal_cluster": dict(biome="rainbow", cat="landmark", walk=False, trig="bump", eff="reveal", par={"radius_tiles": 3}, once=True, name="pastel crystal cluster"),
    "landmark__rainbow__rainbow_canopy_tree": dict(biome="rainbow", cat="landmark", walk=False, trig="approach", eff="collection", par={"stamp": "rainbow_tree"}, once=True, name="rainbow canopy tree"),
    "landmark__sunken_coast__boat_wreck": dict(biome="sunken_coast", cat="landmark", walk=True, trig="enter", eff="loot", par={"pool": "small_supplies"}, once=True, name="boat wreck"),
    "landmark__sunken_coast__broken_wooden_jetty": dict(biome="sunken_coast", cat="landmark", walk=True, trig="enter", eff="loot", par={"pool": "small_supplies"}, once=True, name="broken wooden jetty"),
    "obstacle__sunken_coast__driftwood_log": dict(biome="sunken_coast", cat="obstacle", walk=False, trig="bump", eff="bump", par={}, once=False, name="driftwood log"),
    "obstacle__sunken_coast__jagged_sea_stack": dict(biome="sunken_coast", cat="obstacle", walk=False, trig="bump", eff="bump", par={}, once=False, name="jagged sea stack"),
    "landmark__sunken_coast__rocky_tide_pool": dict(biome="sunken_coast", cat="landmark", walk=True, trig="enter", eff="collection", par={"stamp": "tide_pool"}, once=True, name="rocky tide pool"),
    "obstacle__swamp__mangrove_roots": dict(biome="swamp", cat="obstacle", walk=False, trig="bump", eff="bump", par={}, once=False, name="mangrove roots"),
    "hazard__swamp__muddy_pond": dict(biome="swamp", cat="hazard", walk=True, trig="enter", eff="push_back", par={"tiles": 1, "hp": 0}, once=False, name="muddy pond"),
    "landmark__swamp__cattail_reeds": dict(biome="swamp", cat="landmark", walk=True, trig="enter", eff="cover", par={}, once=False, name="cattail reeds"),
    "obstacle__swamp__twisted_moss_tree": dict(biome="swamp", cat="obstacle", walk=False, trig="bump", eff="bump", par={}, once=False, name="twisted moss tree"),
    "landmark__tundra__frozen_pond": dict(biome="tundra", cat="landmark", walk=True, trig="enter", eff="slide", par={"tiles": 1}, once=False, name="frozen pond"),
    "landmark__tundra__frozen_ice_arch": dict(biome="tundra", cat="landmark", walk=True, trig="enter", eff="slide", par={"tiles": 1}, once=False, name="frozen ice arch"),
    "obstacle__tundra__blue_ice_boulder": dict(biome="tundra", cat="obstacle", walk=False, trig="bump", eff="bump", par={}, once=False, name="blue ice boulder"),
    "obstacle__tundra__snow_pine": dict(biome="tundra", cat="obstacle", walk=False, trig="bump", eff="bump", par={}, once=False, name="snow pine"),
    "hazard__tundra__deep_snowdrift": dict(biome="tundra", cat="hazard", walk=True, trig="enter", eff="push_back", par={"tiles": 1, "hp": 1}, once=False, name="deep snowdrift"),
    "landmark__village__flowering_bush": dict(biome="village", cat="landmark", walk=True, trig="enter", eff="cover", par={}, once=False, name="flowering bush"),
    "obstacle__village__maple_tree": dict(biome="village", cat="obstacle", walk=False, trig="bump", eff="bump", par={}, once=False, name="maple tree"),
    "hazard__volcano__glowing_basalt_rock": dict(biome="volcanic_highlands", cat="hazard", walk=False, trig="bump", eff="damage", par={"hp": 2}, once=False, name="glowing basalt rock"),
    "hazard__volcano__active_volcano": dict(biome="volcanic_highlands", cat="hazard", walk=False, trig="bump", eff="damage", par={"hp": 3}, once=False, name="active volcano"),
    "hazard__volcano__steam_vent": dict(biome="volcanic_highlands", cat="hazard", walk=True, trig="enter", eff="push_back", par={"tiles": 1, "hp": 2}, once=False, name="steam vent"),
    "obstacle__woods__dark_fir_tree": dict(biome="woods", cat="obstacle", walk=False, trig="bump", eff="bump", par={}, once=False, name="dark fir tree"),
    "landmark__woods__mushroom_log": dict(biome="woods", cat="landmark", walk=False, trig="bump", eff="heal", par={"hp": 2}, once=True, name="mushroom log"),
}

# the ground texture of each region (opaque 256px squares), plus the special grounds
EXPLORE_GROUND = {
    "village": "ground__village__meadow_grass",
    "forest": "ground__forest__leafy_floor",
    "woods": "ground__woods__pine_needle_floor",
    "small_desert": "ground__desert__golden_sand",
    "sunken_coast": "ground__sunken_coast__wet_beach_sand",
    "tundra": "ground__tundra__snow_ice_ground",
    "jungle": "ground__jungle__damp_leaf_floor",
    "swamp": "ground__swamp__muddy_ground",
    "volcanic_highlands": "ground__volcano__cracked_basalt",
    "cursed_ruins": "ground__cursed_ruins__mossy_paving",
    "rainbow": "ground__rainbow__pastel_grass",
    "abyssal_depths": "ground__abyssal_depths__dark_seabed",
    "celestial_peaks": "ground__celestial_peaks__starry_stone",
}
EXPLORE_GROUND_LAVA = "ground__lava__molten_lava"      # volcanic highlands only, sparse: stepping on it costs 5 HP
EXPLORE_GROUND_WATER = "ground__water__blue_water"      # small ponds you cannot walk through
EXPLORE_GROUND_DIRT = "ground__dirt__brown_dirt"        # the worn ground under a campsite


# What turns up where. tree / stone are the ordinary blocking obstacles (a region without one borrows the other's, or is
# drawn with a plain procedural tree / boulder), bush is walkable COVER, landmark / hazard are the region's rarer scenery.
EXPLORE_BIOME_PROPS = {
    "village":            dict(tree=["obstacle__village__maple_tree"], stone=[], bush=["landmark__village__flowering_bush"], landmark=[], hazard=[]),
    "forest":             dict(tree=["obstacle__forest__oak_tree"], stone=["obstacle__forest__mossy_boulder"], bush=[], landmark=[], hazard=[]),
    "woods":              dict(tree=["obstacle__woods__dark_fir_tree"], stone=[], bush=[], landmark=["landmark__woods__mushroom_log"], hazard=[]),
    "small_desert":       dict(tree=[], stone=["obstacle__desert__layered_sandstone_boulder"], bush=[],
                               landmark=["landmark__desert__sand_dune", "landmark__desert__sandstone_arch"],
                               hazard=["hazard__desert__flowering_cactus"]),
    "sunken_coast":       dict(tree=["obstacle__sunken_coast__driftwood_log"], stone=["obstacle__sunken_coast__jagged_sea_stack"], bush=[],
                               landmark=["landmark__sunken_coast__boat_wreck", "landmark__sunken_coast__broken_wooden_jetty",
                                         "landmark__sunken_coast__rocky_tide_pool"], hazard=[]),
    "tundra":             dict(tree=["obstacle__tundra__snow_pine"], stone=["obstacle__tundra__blue_ice_boulder"], bush=[],
                               landmark=["landmark__tundra__frozen_pond", "landmark__tundra__frozen_ice_arch"],
                               hazard=["hazard__tundra__deep_snowdrift"]),
    "jungle":             dict(tree=["obstacle__jungle__palm_tree"], stone=[], bush=["landmark__jungle__giant_fern"], landmark=[], hazard=[]),
    "swamp":              dict(tree=["obstacle__swamp__twisted_moss_tree"], stone=["obstacle__swamp__mangrove_roots"],
                               bush=["landmark__swamp__cattail_reeds"], landmark=[], hazard=["hazard__swamp__muddy_pond"]),
    "volcanic_highlands": dict(tree=[], stone=[], bush=[], landmark=[],
                               hazard=["hazard__volcano__glowing_basalt_rock", "hazard__volcano__active_volcano", "hazard__volcano__steam_vent"]),
    "cursed_ruins":       dict(tree=[], stone=[], bush=[],
                               landmark=["landmark__cursed_ruins__fallen_column", "landmark__cursed_ruins__stone_rubble",
                                         "landmark__cursed_ruins__ruined_stone_arch"], hazard=[]),
    "rainbow":            dict(tree=["landmark__rainbow__rainbow_canopy_tree"], stone=[], bush=[],
                               landmark=["landmark__rainbow__pastel_crystal_cluster"], hazard=[]),
    "abyssal_depths":     dict(tree=[], stone=[], bush=["landmark__abyssal_depths__glowing_anemone_cluster"],
                               landmark=["landmark__abyssal_depths__luminous_coral"], hazard=["hazard__abyssal_depths__hydrothermal_vent"]),
    "celestial_peaks":    dict(tree=[], stone=["landmark__celestial_peaks__cloud_rock_spires"], bush=[],
                               landmark=["landmark__celestial_peaks__floating_crystal_island", "landmark__celestial_peaks__star_crystal_cluster"],
                               hazard=[]),
}
# Props that fill a whole 2x2 block of tiles. ALWAYS: only ever drawn big. SOMETIMES: a few of that region's trees grow big.
EXPLORE_BIG_ALWAYS = {"hazard__volcano__active_volcano", "landmark__sunken_coast__boat_wreck",
                      "landmark__celestial_peaks__floating_crystal_island", "landmark__rainbow__rainbow_canopy_tree",
                      "landmark__celestial_peaks__cloud_rock_spires"}
EXPLORE_BIG_SOMETIMES = {"obstacle__forest__oak_tree", "obstacle__village__maple_tree", "obstacle__jungle__palm_tree",
                         "obstacle__woods__dark_fir_tree", "obstacle__tundra__snow_pine", "obstacle__swamp__twisted_moss_tree"}
# the walk-over discoveries and what they look like
EXPLORE_KIND_ART = {
    "bag": "discovery__shared__abandoned_supply_bag", "berries": "discovery__shared__red_berry_patch",
    "camp": "discovery__shared__abandoned_tent_campsite", "clearing": "discovery__shared__wildflower_clearing",
    "gathering": "discovery__shared__deer_rabbit_squirrel_gathering", "trail": "discovery__shared__golden_pawprint_trail",
    "monument": "discovery__shared__purple_rune_monument", "stash": "discovery__shared__fox_supply_stash",
}
# every cosmetic discovery stamp there is (stamp id -> title); a stamp is earned once, ever
EXPLORE_STAMPS = {"wildflower_clearing": "Wildflower Clearing", "rune_monument": "Rune Monument", "cloud_spires": "Cloud Spires",
                  "floating_crystal": "Floating Crystal", "ruined_arch": "Ruined Arch", "rainbow_tree": "Rainbow Canopy",
                  "tide_pool": "Tide Pool"}


# ── Halloween Land (an Explore-only seasonal region): art + what every prop does ──
EXPLORE_HALLOWEEN_ART = {
    "halloween_land_pumpkin": "<:halloween_land_pumpkin:1559434358224322570>",
    "halloween_land_jack_o_lantern": "<:halloween_land_jack_o_lantern:1559434349605032006>",
    "halloween_land_pumpkin_patch": "<:halloween_land_pumpkin_patch:1559434360380465255>",
    "halloween_land_pumpkin_stack": "<:halloween_land_pumpkin_stack:1559434362112712806>",
    "halloween_land_ghost": "<:halloween_land_ghost:1559434327891124267>",
    "halloween_land_ghost_pair": "<:halloween_land_ghost_pair:1559434331565334628>",
    "halloween_land_ghost_lantern": "<:halloween_land_ghost_lantern:1559434329145479178>",
    "halloween_land_ghost_portal": "<:halloween_land_ghost_portal:1559434332697927702>",
    "halloween_land_haunted_tree": "<:halloween_land_haunted_tree:1559434346014711811>",
    "halloween_land_dead_tree": "<:halloween_land_dead_tree:1559434322472206406>",
    "halloween_land_twisted_roots": "<:halloween_land_twisted_roots:1559434374821445643>",
    "halloween_land_hanging_bat_tree": "<:halloween_land_hanging_bat_tree:1559434340910239774>",
    "halloween_land_scarecrow": "<:halloween_land_scarecrow:1559434367372107816>",
    "halloween_land_witch_broom": "<:halloween_land_witch_broom:1559434375966359573>",
    "halloween_land_witch_cauldron": "<:halloween_land_witch_cauldron:1559434377107345489>",
    "halloween_land_witch_hat": "<:halloween_land_witch_hat:1559434379036725328>",
    "halloween_land_gravestone": "<:halloween_land_gravestone:1559434338439798835>",
    "halloween_land_grave_cluster": "<:halloween_land_grave_cluster:1559434337068253204>",
    "halloween_land_open_grave": "<:halloween_land_open_grave:1559434354202255470>",
    "halloween_land_stone_coffin": "<:halloween_land_stone_coffin:1559434373332336650>",
    "halloween_land_graveyard_gate": "<:halloween_land_graveyard_gate:1559434339685507172>",
    "halloween_land_broken_fence": "<:halloween_land_broken_fence:1559434312821248130>",
    "halloween_land_crypt": "<:halloween_land_crypt:1559434317371936798>",
    "halloween_land_mausoleum": "<:halloween_land_mausoleum:1559434351098470400>",
    "halloween_land_haunted_house": "<:halloween_land_haunted_house:1559434342135242803>",
    "halloween_land_witch_hut": "<:halloween_land_witch_hut:1559434381062574220>",
    "halloween_land_abandoned_chapel": "<:halloween_land_abandoned_chapel:1559434308026892399>",
    "halloween_land_haunted_well": "<:halloween_land_haunted_well:1559434348082499594>",
    "halloween_land_giant_spiderweb": "<:halloween_land_giant_spiderweb:1559434334283239454>",
    "halloween_land_spider_nest": "<:halloween_land_spider_nest:1559434371067289650>",
    "halloween_land_bat_roost": "<:halloween_land_bat_roost:1559434310325379143>",
    "halloween_land_raven_perch": "<:halloween_land_raven_perch:1559434365497385071>",
    "halloween_land_cursed_monument": "<:halloween_land_cursed_monument:1559434320949682266>",
    "halloween_land_skull_rock": "<:halloween_land_skull_rock:1559434369976893440>",
    "halloween_land_glowing_mushrooms": "<:halloween_land_glowing_mushrooms:1559434335801839677>",
    "halloween_land_poison_swamp_pool": "<:halloween_land_poison_swamp_pool:1559434355330519142>",
    "halloween_land_bone_pile": "<:halloween_land_bone_pile:1559434311680397312>",
    "halloween_land_skeletal_hand": "<:halloween_land_skeletal_hand:1559434368727126137>",
    "halloween_land_haunted_mirror": "<:halloween_land_haunted_mirror:1559434344009830510>",
    "halloween_land_possessed_chest": "<:halloween_land_possessed_chest:1559434357020823632>",
    "halloween_land_candy_bucket": "<:halloween_land_candy_bucket:1559434314129608845>",
    "halloween_land_candy_stall": "<:halloween_land_candy_stall:1559434315597750282>",
    "halloween_land_ghost_mailbox": "<:halloween_land_ghost_mailbox:1559434330491850762>",
    "halloween_land_pumpkin_cart": "<:halloween_land_pumpkin_cart:1559434359340015626>",
    "halloween_land_purple_crystal": "<:halloween_land_purple_crystal:1559434364138553354>",
    "halloween_land_fog_bank": "<:halloween_land_fog_bank:1559434325861072936>",
    "halloween_land_cursed_fountain": "<:halloween_land_cursed_fountain:1559434319242723408>",
    "halloween_land_moon_altar": "<:halloween_land_moon_altar:1559434352482324531>",
    "halloween_land_haunted_grass_tile": "<:halloween_land_haunted_grass_til:1559434583601053786>",
    "halloween_land_graveyard_stone_tile": "<:halloween_land_graveyard_stone_t:1559434581864882186>",
    "halloween_land_pumpkin_dirt_tile": "<:halloween_land_pumpkin_dirt_tile:1559434584955953172>",
    "halloween_land_spectral_ground_tile": "<:halloween_land_spectral_ground_t:1559434586180690111>",
}
EXPLORE_HALLOWEEN_PROPS = {
    "halloween_land_pumpkin": dict(biome="halloween_land", cat="landmark", walk=False, trig="bump", eff="bump", par={}, once=False, name="pumpkin"),
    "halloween_land_jack_o_lantern": dict(biome="halloween_land", cat="landmark", walk=False, trig="approach", eff="reveal", par={"radius_tiles": 3}, once=True, name="jack o lantern"),
    "halloween_land_pumpkin_patch": dict(biome="halloween_land", cat="landmark", walk=True, trig="enter", eff="cover", par={}, once=False, name="pumpkin patch"),
    "halloween_land_pumpkin_stack": dict(biome="halloween_land", cat="landmark", walk=False, trig="bump", eff="bump", par={}, once=False, name="pumpkin stack"),
    "halloween_land_ghost": dict(biome="halloween_land", cat="landmark", walk=True, trig="enter", eff="push_back", par={"hp": 0, "tiles": 1}, once=False, name="ghost"),
    "halloween_land_ghost_pair": dict(biome="halloween_land", cat="landmark", walk=True, trig="enter", eff="push_back", par={"hp": 0, "tiles": 1}, once=False, name="ghost pair"),
    "halloween_land_ghost_lantern": dict(biome="halloween_land", cat="landmark", walk=False, trig="approach", eff="reveal", par={"radius_tiles": 3}, once=True, name="ghost lantern"),
    "halloween_land_ghost_portal": dict(biome="halloween_land", cat="landmark", walk=True, trig="enter", eff="teleport", par={"max_distance_tiles": 3}, once=True, name="ghost portal"),
    "halloween_land_haunted_tree": dict(biome="halloween_land", cat="landmark", walk=False, trig="bump", eff="push_back", par={"hp": 0, "tiles": 1}, once=False, name="haunted tree"),
    "halloween_land_dead_tree": dict(biome="halloween_land", cat="landmark", walk=False, trig="bump", eff="bump", par={}, once=False, name="dead tree"),
    "halloween_land_twisted_roots": dict(biome="halloween_land", cat="landmark", walk=True, trig="enter", eff="push_back", par={"hp": 1, "tiles": 1}, once=False, name="twisted roots"),
    "halloween_land_hanging_bat_tree": dict(biome="halloween_land", cat="landmark", walk=False, trig="approach", eff="reveal", par={"radius_tiles": 2}, once=True, name="hanging bat tree"),
    "halloween_land_scarecrow": dict(biome="halloween_land", cat="landmark", walk=False, trig="approach", eff="stamp", par={"stamp": "scarecrow"}, once=True, name="scarecrow"),
    "halloween_land_witch_broom": dict(biome="halloween_land", cat="landmark", walk=True, trig="enter", eff="push_back", par={"hp": 0, "tiles": 1}, once=False, name="witch broom"),
    "halloween_land_witch_cauldron": dict(biome="halloween_land", cat="landmark", walk=False, trig="approach", eff="heal", par={"hp": 5}, once=True, name="witch cauldron"),
    "halloween_land_witch_hat": dict(biome="halloween_land", cat="landmark", walk=True, trig="enter", eff="loot", par={"pool": "small_candy"}, once=True, name="witch hat"),
    "halloween_land_gravestone": dict(biome="halloween_land", cat="landmark", walk=False, trig="bump", eff="bump", par={}, once=False, name="gravestone"),
    "halloween_land_grave_cluster": dict(biome="halloween_land", cat="landmark", walk=False, trig="bump", eff="bump", par={}, once=False, name="grave cluster"),
    "halloween_land_open_grave": dict(biome="halloween_land", cat="landmark", walk=True, trig="enter", eff="push_back", par={"hp": 1, "tiles": 1}, once=False, name="open grave"),
    "halloween_land_stone_coffin": dict(biome="halloween_land", cat="landmark", walk=False, trig="bump", eff="bump", par={}, once=False, name="stone coffin"),
    "halloween_land_graveyard_gate": dict(biome="halloween_land", cat="landmark", walk=False, trig="bump", eff="bump", par={}, once=False, name="graveyard gate"),
    "halloween_land_broken_fence": dict(biome="halloween_land", cat="landmark", walk=False, trig="bump", eff="bump", par={}, once=False, name="broken fence"),
    "halloween_land_crypt": dict(biome="halloween_land", cat="landmark", walk=False, trig="approach", eff="stamp", par={}, once=True, name="crypt"),
    "halloween_land_mausoleum": dict(biome="halloween_land", cat="landmark", walk=False, trig="approach", eff="stamp", par={}, once=True, name="mausoleum"),
    "halloween_land_haunted_house": dict(biome="halloween_land", cat="landmark", walk=False, trig="approach", eff="loot", par={"pool": "small_candy"}, once=True, name="haunted house"),
    "halloween_land_witch_hut": dict(biome="halloween_land", cat="landmark", walk=False, trig="approach", eff="loot", par={"pool": "small_candy"}, once=True, name="witch hut"),
    "halloween_land_abandoned_chapel": dict(biome="halloween_land", cat="landmark", walk=False, trig="approach", eff="stamp", par={}, once=True, name="abandoned chapel"),
    "halloween_land_haunted_well": dict(biome="halloween_land", cat="landmark", walk=False, trig="approach", eff="heal", par={"hp": 3}, once=True, name="haunted well"),
    "halloween_land_giant_spiderweb": dict(biome="halloween_land", cat="landmark", walk=True, trig="enter", eff="push_back", par={"hp": 0, "tiles": 1}, once=False, name="giant spiderweb"),
    "halloween_land_spider_nest": dict(biome="halloween_land", cat="landmark", walk=False, trig="approach", eff="push_back", par={"hp": 0, "tiles": 1}, once=False, name="spider nest"),
    "halloween_land_bat_roost": dict(biome="halloween_land", cat="landmark", walk=False, trig="approach", eff="reveal", par={"radius_tiles": 2}, once=True, name="bat roost"),
    "halloween_land_raven_perch": dict(biome="halloween_land", cat="landmark", walk=False, trig="approach", eff="reveal", par={"radius_tiles": 2}, once=True, name="raven perch"),
    "halloween_land_cursed_monument": dict(biome="halloween_land", cat="landmark", walk=False, trig="approach", eff="stamp", par={}, once=True, name="cursed monument"),
    "halloween_land_skull_rock": dict(biome="halloween_land", cat="landmark", walk=False, trig="bump", eff="bump", par={}, once=False, name="skull rock"),
    "halloween_land_glowing_mushrooms": dict(biome="halloween_land", cat="landmark", walk=True, trig="enter", eff="heal", par={"hp": 2}, once=True, name="glowing mushrooms"),
    "halloween_land_poison_swamp_pool": dict(biome="halloween_land", cat="landmark", walk=True, trig="enter", eff="push_back", par={"hp": 2, "tiles": 1}, once=False, name="poison swamp pool"),
    "halloween_land_bone_pile": dict(biome="halloween_land", cat="landmark", walk=True, trig="enter", eff="reveal", par={"radius_tiles": 2}, once=True, name="bone pile"),
    "halloween_land_skeletal_hand": dict(biome="halloween_land", cat="landmark", walk=True, trig="enter", eff="push_back", par={"hp": 1, "tiles": 1}, once=False, name="skeletal hand"),
    "halloween_land_haunted_mirror": dict(biome="halloween_land", cat="landmark", walk=False, trig="approach", eff="stamp", par={"stamp": "ghost_reflection"}, once=True, name="haunted mirror"),
    "halloween_land_possessed_chest": dict(biome="halloween_land", cat="landmark", walk=False, trig="approach", eff="loot", par={"pool": "small_supplies"}, once=True, name="possessed chest"),
    "halloween_land_candy_bucket": dict(biome="halloween_land", cat="landmark", walk=True, trig="enter", eff="loot", par={"pool": "small_candy"}, once=True, name="candy bucket"),
    "halloween_land_candy_stall": dict(biome="halloween_land", cat="landmark", walk=False, trig="approach", eff="loot", par={"pool": "small_candy"}, once=True, name="candy stall"),
    "halloween_land_ghost_mailbox": dict(biome="halloween_land", cat="landmark", walk=True, trig="enter", eff="loot", par={"pool": "small_candy"}, once=True, name="ghost mailbox"),
    "halloween_land_pumpkin_cart": dict(biome="halloween_land", cat="landmark", walk=True, trig="enter", eff="loot", par={"pool": "small_candy"}, once=True, name="pumpkin cart"),
    "halloween_land_purple_crystal": dict(biome="halloween_land", cat="landmark", walk=False, trig="approach", eff="reveal", par={"radius_tiles": 3}, once=True, name="purple crystal"),
    "halloween_land_fog_bank": dict(biome="halloween_land", cat="landmark", walk=True, trig="enter", eff="cover", par={}, once=False, name="fog bank"),
    "halloween_land_cursed_fountain": dict(biome="halloween_land", cat="landmark", walk=False, trig="approach", eff="heal", par={"hp": 3}, once=True, name="cursed fountain"),
    "halloween_land_moon_altar": dict(biome="halloween_land", cat="landmark", walk=False, trig="approach", eff="stamp", par={}, once=True, name="moon altar"),
}

HALLOWEEN_BIOME = "halloween_land"
# an Explore-only event region: the animals are your home region's (so nothing about pay changes), the land is spooky
# (opened by an admin starting the Halloween event, see app.EVENTS["halloween"]: 7 days)
HALLOWEEN_CANDY_DAILY_CAP = 40                    # candy is cosmetic and capped per day, so restarting expeditions cannot farm it
HALLOWEEN_TITLES = [(30, "Trick-or-Treater"), (100, "Candy Collector"), (250, "Pumpkin Patron")]
EXPLORE_REALM_GROUND = {HALLOWEEN_BIOME: [("halloween_land_haunted_grass_tile", 55), ("halloween_land_pumpkin_dirt_tile", 20),
                                          ("halloween_land_graveyard_stone_tile", 15), ("halloween_land_spectral_ground_tile", 10)]}
EXPLORE_PROPS.update(EXPLORE_HALLOWEEN_PROPS)
_H = "halloween_land_"
EXPLORE_BIOME_PROPS[HALLOWEEN_BIOME] = dict(
    tree=[_H + n for n in ("dead_tree", "haunted_tree", "pumpkin_stack", "hanging_bat_tree")],
    stone=[_H + n for n in ("gravestone", "grave_cluster", "stone_coffin", "skull_rock", "pumpkin", "broken_fence", "graveyard_gate")],
    bush=[_H + n for n in ("pumpkin_patch", "fog_bank")],
    landmark=[_H + n for n in ("jack_o_lantern", "ghost_lantern", "ghost_portal", "scarecrow", "witch_cauldron", "witch_hat", "crypt",
                               "mausoleum", "haunted_house", "witch_hut", "abandoned_chapel", "haunted_well", "bat_roost", "raven_perch",
                               "cursed_monument", "glowing_mushrooms", "bone_pile", "haunted_mirror", "possessed_chest", "candy_bucket",
                               "candy_stall", "ghost_mailbox", "pumpkin_cart", "purple_crystal", "cursed_fountain", "moon_altar")],
    hazard=[_H + n for n in ("ghost", "ghost_pair", "twisted_roots", "witch_broom", "open_grave", "giant_spiderweb", "spider_nest",
                             "poison_swamp_pool", "skeletal_hand")])
EXPLORE_LANDMARK_PERMILLE_BY = {HALLOWEEN_BIOME: 45}
EXPLORE_BIG_ALWAYS |= {_H + n for n in ("haunted_house", "abandoned_chapel", "mausoleum", "crypt")}
EXPLORE_BIG_SOMETIMES |= {_H + n for n in ("dead_tree", "haunted_tree")}
EXPLORE_STAMPS.update({"scarecrow": "Scarecrow", "ghost_reflection": "Ghost Reflection", _H + "crypt": "Crypt",
                       _H + "mausoleum": "Mausoleum", _H + "abandoned_chapel": "Abandoned Chapel",
                       _H + "cursed_monument": "Cursed Monument", _H + "moon_altar": "Moon Altar"})


def _explore_art() -> dict:
    art = {"hunter": "<:hunter:1559064022240854016>",
           # chests reuse the crate art: common / uncommon / rare / epic (the rarer the crate, the better the loot)
           "chest0": EMOJI.get("common_crate", ""), "chest1": EMOJI.get("uncommon_crate", ""),
           "chest2": EMOJI.get("rare_crate", ""), "chest3": EMOJI.get("epic_crate", "")}
    art.update(EXPLORE_ASSET_ART)
    art.update(EXPLORE_HALLOWEEN_ART)
    return art


# Also usable later: "huntress" (an alternative hunter sprite the renderer already looks up).
EXPLORE_ART = _explore_art()


def biome_rule(biome: str) -> dict:
    return BIOME_RULES.get(biome, {})


def biome_rule_line(biome: str) -> str:
    r = BIOME_RULES.get(biome)
    if not r:
        return ""
    return (f"**{r['name']}:** {r['blurb']} (A trail leads you to a Mythical creature.)"
            + (f" *In a fight:* {r['fight_blurb']}" if r.get("fight_blurb") else ""))


# ─────────────────────────────────────────────
# SHARE CARDS  ·  Idle Hunter V2, Phase 19-23
# ─────────────────────────────────────────────
# What is worth showing off in the channel. Common/uncommon never gets a Share
# button; rare only on a personal first; epic+ always.
SHARE_RARITY_MIN = ("epic", "legendary", "mythic")
SHARE_STORE_TTL  = 3600   # seconds a pending share stays claimable


# ─────────────────────────────────────────────
# REFERRALS  ·  Idle Hunter V2, Phase 35-39
# ─────────────────────────────────────────────
# A referred player only counts once they actually play: Level >= 25 AND
# 50 lifetime hunts. Rewards lean on cosmetics + a little gem — never big cash.
REFERRAL_QUALIFY_LEVEL = 25
REFERRAL_QUALIFY_HUNTS = 50
REFERRAL_QUALIFY_DAYS  = 2     # played on >= this many distinct UTC days (anti-alt)
REFERRAL_MIN_AGE_DAYS   = 3    # the referred account must be at least this many UTC dates old (>= ~2 full days)
REFERRAL_CODE_MAX_LEVEL = 20   # you can only enter a code while still this low

# gems both sides get the first time one of your referrals qualifies
REFERRAL_QUALIFY_GEMS = 60

# referrer's running total of QUALIFIED referrals -> milestone reward
REFERRAL_MILESTONES = {
    1:  {"title": "Trail Guide"},
    3:  {"badge": "recruiter", "gems": 50},
    5:  {"gems": 150},
    10: {"title": "Expedition Leader"},
    25: {"badge": "master_recruiter", "gems": 500},
}


# ─────────────────────────────────────────────
# SERVER-WIDE WEEKLY GOALS  ·  Idle Hunter V2, Phase 33-34
# ─────────────────────────────────────────────
# Rule 2: one hunt (or one Explore catch) = 1, whatever the tool catches, so a strong player can't fill the goal alone.
GUILD_GOAL_PER_HUNTER  = 60      # goal: this many hunts for each player who hunted in the server last week
GUILD_GOAL_MIN         = 100     # ... but at least this many
GUILD_GOAL_MAX         = 250_000
GUILD_GOAL_DAY_CAP     = 30      # hunts of one person that count per day and server
GUILD_GOAL_CONTRIB_MIN = 15      # hunts of your own here to earn the reward
GUILD_GOAL_MAX_SERVERS = 2       # servers that can pay the same player for one week
GUILD_GOAL_CONTRIB_MIN_OLD = 25  # rule 1 (counted animals): only for a week that began before the change


# ─────────────────────────────────────────────
# TRIBE EXPEDITIONS  ·  Idle Hunter V2, Phase 28-32
# ─────────────────────────────────────────────
# Built ON TOP of tribe XP. A leader/officer opens one; members vote a route;
# then normal play (hunts, myth kills, dailies) fills a shared progress bar.
# Rewards are tribe XP + cosmetics + a crate each — never a cash flood.
TRIBE_EXPEDITION_MIN_MEMBERS = 2
TRIBE_EXPEDITION_VOTE_MIN    = 15 * 60      # seconds before a route can be force-locked
TRIBE_EXPEDITION_COOLDOWN_H  = 18          # hours after one finishes before the next
TRIBE_EXPEDITIONS = {
    "abandoned_temple": {
        "name": "The Abandoned Temple", "emoji": EMOJI["statue"], "hours": 8,
        "blurb": "A temple swallowed by jungle. Nobody who mapped it came back with the map.",
        "routes": {
            "gate":    {"label": "The Front Gate", "emoji": EMOJI["door"],
                        "desc": "Direct and defended. Steady progress, fair reward.",
                        "goal_mult": 1.00, "xp": 900, "crate": "Rare Crate",
                        "title": "Temple-Breaker"},
            "tunnels": {"label": "The Flooded Tunnels", "emoji": "🌊",
                        "desc": "Longer, nastier, richer. Best rewards if you finish.",
                        "goal_mult": 1.35, "xp": 1500, "crate": "Epic Crate",
                        "title": "Deep Delver"},
            "cliffs":  {"label": "The Cliff Path", "emoji": EMOJI["person_climbing"],
                        "desc": "Exposed and slow, but you see everything coming.",
                        "goal_mult": 1.15, "xp": 1100, "crate": "Rare Crate",
                        "title": "Cliffwalker"},
        },
    },
    "great_migration": {
        "name": "Follow the Great Migration", "emoji": "🦬", "hours": 6,
        "blurb": "The herds are crossing three regions. Shadow them and take what the land gives.",
        "routes": {
            "front":  {"label": "Run With the Front", "emoji": EMOJI["runner"],
                       "desc": "Fast and first to everything. Standard haul.",
                       "goal_mult": 1.00, "xp": 800, "crate": "Rare Crate",
                       "title": "Herd-Runner"},
            "flank":  {"label": "Work the Flanks", "emoji": "🐺",
                       "desc": "Where the predators are — and the prizes.",
                       "goal_mult": 1.25, "xp": 1300, "crate": "Epic Crate",
                       "title": "Flankmaster"},
            "rear":   {"label": "Sweep the Rear", "emoji": "🧹",
                       "desc": "Slow going, but nothing gets past you.",
                       "goal_mult": 1.10, "xp": 1000, "crate": "Rare Crate"},
        },
    },
}
# shared-progress goal = base * members * route goal_mult
TRIBE_EXPEDITION_GOAL_PER_MEMBER = 60
# what each kind of action adds to expedition progress
TRIBE_EXPEDITION_POINTS = {"hunt": 1, "catch": 1, "myth_kill": 25, "daily": 8, "quest": 5}


# ─────────────────────────────────────────────
# MYTHICAL CREATURES  ·  the mythic tier / boss roster
# ─────────────────────────────────────────────
# These REPLACE ordinary mythic-rarity animals. They are never caught by a
# normal hunt or the idle camp — they appear only as a rare boss encounter in
# run_hunt (KILL or RUN). A kill pays the bounty + xp and drops the unique
# `drop` item; a failed kill costs the hunter 40% of their cash. They can be
# met and killed again; drops stack.
#
# Card fields mirror a field-guide entry (see the look-up in /guide):
#   aka · height · description · call · diet · behavior · blurb (funny one-liner)
# `fallback_emoji` shows until a custom "creature_<slug>" emoji is uploaded.

MYTHIC_CREATURES = {
    # ── The Pacific Northwest (village) ──────────────────────────
    "Bigfoot": {
        "aka": "Sasquatch", "biome": "village", "rarity": "mythic",
        "height": "6–10 ft (1.8–3 m)",
        "description": "Cone-headed, russet-furred, built like a linebacker",
        "call": "Wood-knocks and long echoing whoops",
        "diet": "Berries, roots and salmon — and coolers left unattended",
        "behavior": "Painfully shy; lobs rocks and logs when cornered",
        "blurb": "Four hundred kilos of forest recluse that has never once held still for a camera.",
        "value": 553, "xp": 415, "drop": "Matted Fur Tuft", "drop_value": 829,
        "fallback_emoji": "👣",
    },
    "Bogeyman": {
        "aka": "The Boogeyman", "biome": "village", "rarity": "mythic",
        "height": "Whatever fits under the bed",
        "description": "No fixed shape — shadow, draught, and bad intent",
        "call": "The creak of a closet door at 3 a.m.",
        "diet": "Fear, mostly; the occasional misbehaving child",
        "behavior": "Hides in the dark; gone the instant the light comes on",
        "blurb": "Legally distinct in every country, structurally identical everywhere: it's the thing in the closet.",
        "value": 553, "xp": 415, "drop": "Jar of Closet Shadow", "drop_value": 829,
        "fallback_emoji": "🕴️",
    },
    # ── The British Isles (forest) ──────────────────────────────
    "Black Dog": {
        "aka": "Black Shuck", "biome": "forest", "rarity": "mythic",
        "height": "Calf-sized, pony-sized on a bad night",
        "description": "Shaggy black hound with a single saucer eye of fire",
        "call": "Padding footsteps with no dog attached",
        "diet": "Doesn't seem to need to eat — which is worse",
        "behavior": "Haunts lonely roads and churchyards; to see it is a death omen",
        "blurb": "England's least reassuring stray. Do not whistle for it.",
        "value": 1704, "xp": 1278, "drop": "Ember-Eye Coal", "drop_value": 2556,
        "fallback_emoji": "🐕‍🦺",
    },
    "Grindylow": {
        "aka": "The Bog Bogie", "biome": "forest", "rarity": "mythic",
        "height": "Child-sized and horribly long-armed",
        "description": "Green, scaly, clawed, with fingers that go on forever",
        "call": "A gurgle from just under the surface",
        "diet": "Anything that leans too far over the water — children preferred",
        "behavior": "Cannot leave its pond; its reach is exactly the length of its arms",
        "blurb": "Yorkshire's reason not to play near the fen. Still works on kids today.",
        "value": 1704, "xp": 1278, "drop": "Webbed Claw", "drop_value": 2556,
        "fallback_emoji": "🫳",
    },
    "Loch Ness Monster": {
        "aka": "Nessie", "biome": "forest", "rarity": "mythic",
        "height": "20–40 ft, long-necked",
        "description": "Small head, long neck, humped back — a plesiosaur that missed the memo",
        "call": "A ripple, a wake, and nothing else",
        "diet": "Salmon, presumably; nobody has watched it eat",
        "behavior": "Surfaces for a photo just blurry enough, then gone for a decade",
        "blurb": "Scotland's most bankable tourist. Employed since 1933, never once clocked in properly.",
        "value": 1704, "xp": 1278, "drop": "Loch Silt Sample", "drop_value": 2556,
        "fallback_emoji": "🦕",
    },
    "Kelpie": {
        "aka": "The Water Horse", "biome": "forest", "rarity": "mythic",
        "height": "A tall, handsome black stallion",
        "description": "A perfect pony by the riverbank — weeds in its mane, hide like glue",
        "call": "A whinny that carries too far",
        "diet": "Riders — it drowns them and keeps what's left",
        "behavior": "Offers a ride; once you're on, you cannot get off",
        "blurb": "Scotland's warning about accepting lifts from strangers, even four-legged ones.",
        "value": 1704, "xp": 1278, "drop": "Dripping Bridle", "drop_value": 2556,
        "fallback_emoji": "🐎",
    },
    # ── Scandinavia (woods) ────────────────────────────────────
    "Troll": {
        "aka": "The Rock-Dweller", "biome": "woods", "rarity": "mythic",
        "height": "8–20 ft of lumpy granite",
        "description": "Big, ugly, mossy, with a nose you could hang a coat on",
        "call": "A slow booming grumble",
        "diet": "Goats, travelers, the odd lost knight",
        "behavior": "Guards bridges and caves; loses track of time and turns to stone at sunrise",
        "blurb": "Scandinavia's original bridge toll. Slow, strong, and allergic to dawn.",
        "value": 3008, "xp": 2256, "drop": "Petrified Troll Nose", "drop_value": 4512,
        "fallback_emoji": "🗿",
    },
    "Garm": {
        "aka": "The Hound of Hel", "biome": "woods", "rarity": "mythic",
        "height": "Bear-sized, blood-caked",
        "description": "A monstrous hound, chest matted red, chained at a cave mouth",
        "call": "A baying that means the world is ending",
        "diet": "The dead — and anyone who arrives early",
        "behavior": "Bound at Gnipahellir until Ragnarök, then slips the chain and takes a god with it",
        "blurb": "Norse mythology's guard dog. Fights the god of war to a double knockout, on schedule.",
        "value": 3008, "xp": 2256, "drop": "Broken Hel-Chain Link", "drop_value": 4512,
        "fallback_emoji": "🐺",
    },
    # ── Egypt & the Sahara (small_desert) ──────────────────────
    "Ammut": {
        "aka": "Devourer of the Dead", "biome": "small_desert", "rarity": "mythic",
        "height": "Lion-shouldered, hippo-hipped",
        "description": "Crocodile head, lion forequarters, hippo hindquarters — Egypt's three worst bites on one body",
        "call": "The click of the scales tipping",
        "diet": "The hearts of the unworthy, weighed and found wanting",
        "behavior": "Waits by the scales of Ma'at; never hunts — the guilty are brought to her",
        "blurb": "Ancient Egypt's answer to 'what if the afterlife had a woodchipper.'",
        "value": 4752, "xp": 3564, "drop": "Weighing-Scale Feather", "drop_value": 7128,
        "fallback_emoji": "🐊",
    },
    "Roc": {
        "aka": "The Elephant Bird", "biome": "small_desert", "rarity": "mythic",
        "height": "Wingspan measured in ships",
        "description": "A bird of prey so large it blots the sun; talons like grapnels",
        "call": "A scream heard a valley away",
        "diet": "Elephants, carried off two at a time to feed the chicks",
        "behavior": "Nests on desert crags; dive-bombs anything snack-sized, i.e. you",
        "blurb": "Sinbad's ride, Marco Polo's tall tale, and the reason you don't picnic in the open.",
        "value": 4752, "xp": 3564, "drop": "Grapnel Talon", "drop_value": 7128,
        "fallback_emoji": "🦅",
    },
    # ── The North Atlantic — Sunken Coast (sunken_coast) ───────
    "Sea Serpent of Cape Ann": {
        "aka": "The Gloucester Serpent", "biome": "sunken_coast", "rarity": "mythic",
        "height": "60–100 ft, thick as a barrel",
        "description": "Dark humped coils like a string of buoys; a horse-like head held high",
        "call": "The slap of coils on a flat sea",
        "diet": "Herring and mackerel, whole schools at a gulp",
        "behavior": "Surfaces in summer, tolerates crowds of gawkers, dives without warning",
        "blurb": "Seen every day off Gloucester in August 1817. The town has awaited a rematch ever since.",
        "value": 9856, "xp": 7392, "drop": "Barrel-Thick Scale", "drop_value": 14784,
        "fallback_emoji": "🐍",
    },
    "Kraken": {
        "aka": "The Island-That-Isn't", "biome": "sunken_coast", "rarity": "mythic",
        "height": "A mile of arms, they say",
        "description": "A cephalopod the size of a headland; its back mistaken for an island",
        "call": "A groan felt in the hull before it's heard",
        "diet": "Whales, ships, entire crews",
        "behavior": "Rises to feed, then sinks — and the whirlpool it leaves finishes the job",
        "blurb": "Norwegian sailors' worst day at the office, scaled up until it stopped being funny.",
        "value": 9856, "xp": 7392, "drop": "Kraken Ink Vial", "drop_value": 14784,
        "fallback_emoji": "🦑",
    },
    # ── The Carpathians (tundra) ──────────────────────────────
    "Vampires": {
        "aka": "The Nosferatu", "biome": "tundra", "rarity": "mythic",
        "height": "Human, unnaturally still",
        "description": "Pale, cold, immaculate, with a smile that shows too much tooth",
        "call": "No footsteps, no reflection, no warning",
        "diet": "Blood, fresh, from the neck",
        "behavior": "Sleeps by day in its own soil; charming until it isn't; hates garlic, mirrors and stakes",
        "blurb": "Transylvania's most successful export. Undead, well-dressed, still doing dinner parties.",
        "value": 11280, "xp": 8460, "drop": "Coffin Nail", "drop_value": 16920,
        "fallback_emoji": "🧛",
    },
    "Werewolf": {
        "aka": "The Lycanthrope", "biome": "tundra", "rarity": "mythic",
        "height": "7 ft on the hind legs",
        "description": "A man-shaped wolf, or a wolf-shaped man, depending on the moon",
        "call": "A howl that starts human and doesn't finish that way",
        "diet": "Livestock, then people, then regret in the morning",
        "behavior": "Transforms at the full moon, keeps no memory; only silver stops it",
        "blurb": "Russia's countryside problem three nights a month. The other 27, he's fine, probably.",
        "value": 11280, "xp": 8460, "drop": "Silver-Burned Fang", "drop_value": 16920,
        "fallback_emoji": "🐺",
    },
    # ── Southeast Asia & Japan (jungle) ───────────────────────
    "Manticore": {
        "aka": "The Man-Eater", "biome": "jungle", "rarity": "mythic",
        "height": "Lion-sized, tail extra",
        "description": "A blood-red lion's body, a man's face with three rows of teeth, a scorpion tail that fires spines",
        "call": "A voice like a trumpet crossed with a pan-pipe",
        "diet": "People, whole — it leaves no bones, no clothes, nothing",
        "behavior": "Stalks jungle trails; looses a volley of tail-spines, then closes in",
        "blurb": "The Persian bestiary's overachiever: it eats the evidence.",
        "value": 17760, "xp": 13320, "drop": "Barbed Tail-Spine", "drop_value": 26640,
        "fallback_emoji": "🦂",
    },
    "Nue": {
        "aka": "The Night Chimera", "biome": "jungle", "rarity": "mythic",
        "height": "Small, wrong in every proportion",
        "description": "A monkey's face, a tanuki's body, a tiger's legs and a snake for a tail",
        "call": "An eerie 'hyoo-hyoo' whistle like a scaly thrush",
        "diet": "Bad dreams and the health of emperors",
        "behavior": "Arrives as a black cloud over the palace at night; brings sickness and dread until shot down",
        "blurb": "The Tale of the Heike's boss fight. Ugly, unlucky, and gone by morning.",
        "value": 17760, "xp": 13320, "drop": "Black-Cloud Wisp", "drop_value": 26640,
        "fallback_emoji": "🐒",
    },
    # ── The Australian Outback (swamp) ────────────────────────
    "Bunyip": {
        "aka": "The Waterhole Devil", "biome": "swamp", "rarity": "mythic",
        "height": "Seal-to-bullock, depending who ran",
        "description": "Shaggy or scaled, with flippers, tusks, sometimes a dog's face, sometimes horns",
        "call": "A booming roar rolling out of the billabong at night",
        "diet": "Anything that comes to the water to drink",
        "behavior": "Lurks in swamps, creeks and waterholes; drags prey under",
        "blurb": "Aboriginal Australia's very good reason not to camp by that particular billabong.",
        "value": 23120, "xp": 17340, "drop": "Billabong Tusk", "drop_value": 34680,
        "fallback_emoji": "🦭",
    },
    "Yowie": {
        "aka": "The Great Hairy Man", "biome": "swamp", "rarity": "mythic",
        "height": "5 ft, or a towering 10 ft — two sizes reported",
        "description": "Ape-shaped, black or brown fur, big fangs, and a smell that arrives first",
        "call": "A guttural roar and heavy footfalls in the scrub",
        "diet": "Roots, fruit and small game; raids camps for the rest",
        "behavior": "Shadows bushwalkers, keeps to ridgelines and thick timber, melts away when watched",
        "blurb": "Australia's Bigfoot, with worse PR and better camouflage.",
        "value": 23120, "xp": 17340, "drop": "Coarse Yowie Hair", "drop_value": 34680,
        "fallback_emoji": "🦧",
    },
    # ── Anatolia (volcanic_highlands) ─────────────────────────
    "Chimera": {
        "aka": "The Lycian Terror", "biome": "volcanic_highlands", "rarity": "mythic",
        "height": "Lion-sized and then some",
        "description": "A lion in front, a goat rising from the spine, a live serpent for a tail — all breathing fire",
        "call": "Three throats, one roar",
        "diet": "Livestock and villages, scorched then eaten",
        "behavior": "Ravages the highlands from the air; brought down only from horseback, from above",
        "blurb": "The monster so strange its name became the word for 'monster made of other monsters.'",
        "value": 38736, "xp": 29052, "drop": "Fire-Gland Sac", "drop_value": 58104,
        "fallback_emoji": "🦁",
    },
    "Cockatrice": {
        "aka": "The Basilisk's Cousin", "biome": "volcanic_highlands", "rarity": "mythic",
        "height": "Rooster-sized, all attitude",
        "description": "A cockerel's body, a dragon's tail, and a stare that kills",
        "call": "A crow that is the last thing you hear",
        "diet": "Small game; mostly it kills for the room",
        "behavior": "Hatched from a cock's egg; slays with a glance or a touch; a weasel or a cock's crow undoes it",
        "blurb": "Medieval Europe's proof that you should never let a rooster near an egg.",
        "value": 38736, "xp": 29052, "drop": "Petrifying Eye", "drop_value": 58104,
        "fallback_emoji": "🐓",
    },
    # ── Ancient Greece (cursed_ruins) ─────────────────────────
    "Minotaur": {
        "aka": "The Bull of Minos", "biome": "cursed_ruins", "rarity": "mythic",
        "height": "7 ft, all shoulders",
        "description": "A man's body under a bull's head, and a temper to match",
        "call": "A bellow that echoes down stone corridors",
        "diet": "Athenian tribute, seven youths and seven maidens at a time",
        "behavior": "Prowls the Labyrinth; cannot find its own way out, and neither can you",
        "blurb": "Crete's home-improvement disaster: they built a maze so good the monster got lost in it too.",
        "value": 56640, "xp": 42480, "drop": "Bronze Nose-Ring", "drop_value": 84960,
        "fallback_emoji": "🐂",
    },
    "Hydra": {
        "aka": "The Lernaean Serpent", "biome": "cursed_ruins", "rarity": "mythic",
        "height": "Nine heads on nine necks, low and wide",
        "description": "A swamp serpent whose stumps sprout two heads for every one you take",
        "call": "Nine hisses, slightly out of sync",
        "diet": "Cattle, travelers, whole search parties",
        "behavior": "Guards the spring at Lerna; cut a head, get two back; only fire seals the stump",
        "blurb": "The reason 'just deal with it directly' is bad advice. Bring a torch.",
        "value": 56640, "xp": 42480, "drop": "Immortal Head Tooth", "drop_value": 84960,
        "fallback_emoji": "🐉",
    },
    "Cerberus": {
        "aka": "The Hound of Hades", "biome": "cursed_ruins", "rarity": "mythic",
        "height": "Three heads at chest height",
        "description": "A giant three-headed dog with a serpent tail and a mane of snakes",
        "call": "Three-part howling, no harmony",
        "diet": "The living who try to leave; the dead who try to sneak back",
        "behavior": "Guards the gate of the Underworld — everyone in, no one out, unless you know the trick with honey-cakes",
        "blurb": "The only dog where 'who's a good boy' has to be answered three times.",
        "value": 56640, "xp": 42480, "drop": "Snake-Mane Scale", "drop_value": 84960,
        "fallback_emoji": "🐶",
    },
    "Gorgon": {
        "aka": "Medusa", "biome": "cursed_ruins", "rarity": "mythic",
        "height": "Human, with a very bad hair day",
        "description": "A woman with living snakes for hair and a gaze that turns flesh to stone",
        "call": "The dry rustle of a hundred small snakes",
        "diet": "Doesn't need to; her garden of statues never complains",
        "behavior": "Lairs in a ruined temple ringed by stone figures; only a mirrored shield lets you look",
        "blurb": "Greek myth's argument for good eye-contact etiquette. Look away. Look away NOW.",
        "value": 56640, "xp": 42480, "drop": "Stone-Gaze Lens", "drop_value": 84960,
        "fallback_emoji": "🐍",
    },
    "Harpies": {
        "aka": "The Snatchers", "biome": "cursed_ruins", "rarity": "mythic",
        "height": "Human-sized, mostly wing",
        "description": "Vulture bodies with the faces of starving women; filthy, fast, foul-smelling",
        "call": "A shriek and a downdraft",
        "diet": "Your dinner, snatched mid-bite; whatever they leave, they spoil",
        "behavior": "Swoop in packs, steal the food, ruin the table, and are gone",
        "blurb": "The reason Phineus never finished a meal. Bring more sandwiches than you need.",
        "value": 56640, "xp": 42480, "drop": "Reeking Wing-Feather", "drop_value": 84960,
        "fallback_emoji": "🦅",
    },
    # ── The Mediterranean Deep (abyssal_depths) ───────────────
    "Scylla": {
        "aka": "The Rock of Messina", "biome": "abyssal_depths", "rarity": "mythic",
        "height": "Six necks, each ending badly",
        "description": "A woman to the waist, then six long-necked dog-headed serpents and twelve groping feet",
        "call": "Barking, from six mouths, echoing off the cliff",
        "diet": "Six sailors per passing ship — one per head",
        "behavior": "Wedged in a cliff cave opposite the whirlpool Charybdis; you steer toward her to dodge something worse",
        "blurb": "Half of the original rock-and-a-hard-place. The hard place has teeth.",
        "value": 150080, "xp": 112560, "drop": "Six-Fanged Collar", "drop_value": 225120,
        "fallback_emoji": "🐙",
    },
    "Sirens": {
        "aka": "The Singers", "biome": "abyssal_depths", "rarity": "mythic",
        "height": "Bird-bodied, woman-voiced",
        "description": "Feathered from the waist down, perched on a reef of old shipwrecks and older bones",
        "call": "A song you will steer straight into the rocks to hear more of",
        "diet": "Sailors — once the ships have done the hard part",
        "behavior": "Sing from island rocks; the only defense is wax in the ears or ropes on the mast",
        "blurb": "The Mediterranean's original earworm. Ten out of ten, would not survive again.",
        "value": 150080, "xp": 112560, "drop": "Bone-Reef Lyre String", "drop_value": 225120,
        "fallback_emoji": "🧜‍♀️",
    },
    # ── Roof of the World — the Himalayas (celestial_peaks) ────
    "Yeti": {
        "aka": "The Abominable Snowman", "biome": "celestial_peaks", "rarity": "mythic",
        "height": "7–10 ft, hunched",
        "description": "White-to-rust shaggy fur, a conical skull, feet that leave craters in the snow",
        "call": "A high whistling cry carried on the wind",
        "diet": "Blue sheep, yak and marmots — and it is said to hold a grudge against yaks",
        "behavior": "Keeps above the tree line; crosses glaciers at dusk; leaves the only evidence anyone agrees on — the tracks",
        "blurb": "The Himalayas' worst-kept secret, best-kept footprint.",
        "value": 246000, "xp": 184500, "drop": "Frost-Matted Pelt", "drop_value": 369000,
        "fallback_emoji": "❄️",
    },
    "Dragon": {
        "aka": "The Great Wyrm", "biome": "celestial_peaks", "rarity": "mythic",
        "height": "Wings that shade a village",
        "description": "Armored scales, a furnace throat, and eyes that have watched dynasties rise and fall",
        "call": "A roar, then a rising heat you feel before you hear",
        "diet": "Cattle by the herd, knights by the lance-load, gold by the hoard (it doesn't eat the gold, it just likes it)",
        "behavior": "Sleeps for centuries on its treasure; wakes furious; negotiates poorly",
        "blurb": "Europe hunts it, Asia prays to it, everyone agrees you don't want it annoyed.",
        "value": 246000, "xp": 184500, "drop": "Bottle of Dragon Breath", "drop_value": 369000,
        "fallback_emoji": "🐲",
    },
    "Phoenix": {
        "aka": "The Firebird", "biome": "celestial_peaks", "rarity": "mythic",
        "height": "Eagle-sized, sun-bright",
        "description": "Plumage of red and gold lit from within; trails embers",
        "call": "A song the old accounts say the sun-god himself stops to hear",
        "diet": "Frankincense, cardamom and sunlight — nothing that bleeds",
        "behavior": "Every five centuries builds a nest of spice, burns, and climbs newborn from its own ash",
        "blurb": "The only creature on this list with a retirement plan that actually works.",
        "value": 246000, "xp": 184500, "drop": "Everburning Ember", "drop_value": 369000,
        "fallback_emoji": "🔥",
    },
    "Griffin": {
        "aka": "The Gold-Guardian", "biome": "celestial_peaks", "rarity": "mythic",
        "height": "Lion-bodied, eagle-winged, bigger than either",
        "description": "An eagle's head, wings and foretalons on the body of a lion",
        "call": "A scream that opens like an eagle's and closes like a lion's",
        "diet": "Wild horses — it has a famous, ancient grudge against them",
        "behavior": "Nests on peaks lined with gold it has dug up; attacks anything near the hoard",
        "blurb": "Half eagle, half lion, entirely done with you touching its stuff.",
        "value": 246000, "xp": 184500, "drop": "Gold-Threaded Feather", "drop_value": 369000,
        "fallback_emoji": "🦅",
    },
    "Hippogriff": {
        "aka": "The Tamed Impossible", "biome": "celestial_peaks", "rarity": "mythic",
        "height": "Horse-bodied, with an eight-foot wingspan",
        "description": "An eagle's head and wings on the hindquarters of a horse — foal of a griffin and a mare",
        "call": "A whinny that breaks into a shriek",
        "diet": "Grazes like a horse; hunts like a raptor when hungry",
        "behavior": "Wary but tameable — the rarest mount in the world, if you can get a saddle on one",
        "blurb": "Proof that a griffin and a horse, against all odds and all instinct, once got along.",
        "value": 246000, "xp": 184500, "drop": "Primary Flight Quill", "drop_value": 369000,
        "fallback_emoji": "🐴",
    },
    # ── The Caribbean (rainbow) ──────────────────────────────
    "Zombie": {
        "aka": "The Undying", "biome": "rainbow", "rarity": "mythic",
        "height": "Human, give or take a slouch",
        "description": "Gray-skinned, hollow-eyed, moving like it forgot how joints work",
        "call": "A low, wet groan",
        "diet": "Whatever's still moving",
        "behavior": "Shambles toward warmth and noise; does not tire, does not stop",
        "blurb": "Haiti's original, since heavily franchised. Still the market leader in slow-motion menace.",
        "value": 114800, "xp": 86100, "drop": "Vial of Grave Dust", "drop_value": 172200,
        "fallback_emoji": "🧟",
    },
    "Chupacabra": {
        "aka": "The Goat-Sucker", "biome": "rainbow", "rarity": "mythic",
        "height": "3–4 ft at the shoulder",
        "description": "Spiny-backed dog-reptile with glowing red eyes",
        "call": "A hiss that raises every hair you own",
        "diet": "Livestock blood, drained through two neat punctures",
        "behavior": "Strikes at night, leaves the carcass, takes only the blood",
        "blurb": "A 1990s Puerto Rican folk panic that landed a merch deal and never left.",
        "value": 114800, "xp": 86100, "drop": "Hollow Fang", "drop_value": 172200,
        "fallback_emoji": "🐐",
    },
}

# ── Cash-bounty rescale (2026-09-09) ────────────────────────────
# `value` (the cash paid on a fight win) is retuned so the Celestial Peaks
# roster pays a 20M base; every other biome keeps its relative shape, scaled by
# the same factor. `xp` and `drop_value` (the sellable trophy) are untouched.
MYTH_BOUNTY_PEAKS_BASE = 20_000_000
_myth_top_value = max(c["value"] for c in MYTHIC_CREATURES.values())   # celestial_peaks
_myth_bounty_scale = MYTH_BOUNTY_PEAKS_BASE / _myth_top_value
for _c in MYTHIC_CREATURES.values():
    _c["value"] = int(round(_c["value"] * _myth_bounty_scale / 100.0)) * 100

# biome key -> [creature names]  (every biome key present, each list ≥ 1)
BIOME_MYTHS: dict[str, list[str]] = {}
for _cname, _cdata in MYTHIC_CREATURES.items():
    BIOME_MYTHS.setdefault(_cdata["biome"], []).append(_cname)

# drop item name -> (creature name, drop_value)  — for trophy pricing / lookups
# NOTE: drop_value now only feeds flavor text (e.g. "from X") — trophies stopped
# being sellable in the 2026-09-16 Collection rework; see TROPHY_EFFECTS below.
MYTH_DROPS = {c["drop"]: (n, c["drop_value"]) for n, c in MYTHIC_CREATURES.items()}

# ─────────────────────────────────────────────
# TROPHY EFFECTS  ·  Trophy Cabinet (2026-09-16 Collection rework)
# ─────────────────────────────────────────────
# One passive effect per mythic creature's trophy. Equipping a trophy (up to
# TROPHY_SLOT_THRESHOLDS-many at once, unlocked by unique-trophy count) grants
# its effect via app.py's trophy_effect_value()/trophy_proc() helpers — this
# dict is pure data, the actual mechanical hooks live at each relevant system
# (combat, tracking, travel, idle camp, hunt) in app.py.
# `value` is either a percentage / percentage-point / flat amount depending on
# `effect_key` — see the matching hook site in app.py for exactly how it's used.
TROPHY_SLOT_THRESHOLDS = [1, 5, 15]   # unique trophies needed to unlock slot 1/2/3

TROPHY_EFFECTS = {
    "Matted Fur Tuft":         {"creature": "Bigfoot",                  "effect_key": "tracking_success_pct",         "value": 8,
                                 "desc": "+8% success on Mythical tracking choices"},
    "Jar of Closet Shadow":    {"creature": "Bogeyman",                 "effect_key": "tracking_mistake_ignore_pct",  "value": 20,
                                 "desc": "20% chance a tracking mistake is ignored"},
    "Ember-Eye Coal":          {"creature": "Black Dog",                "effect_key": "xp_low_hp_pct",                "value": 6,
                                 "desc": "+6% XP while below 50% HP"},
    "Webbed Claw":             {"creature": "Grindylow",                "effect_key": "perfect_catch_pp",             "value": 3,
                                 "desc": "+3 percentage points to Perfect Catch chance"},
    "Loch Silt Sample":        {"creature": "Loch Ness Monster",        "effect_key": "crate_drop_pp",                "value": 2,
                                 "desc": "+2% chance of a finished crate on each hunt"},
    "Dripping Bridle":         {"creature": "Kelpie",                   "effect_key": "travel_time_pct",              "value": 12,
                                 "desc": "Travel time -12%"},
    "Petrified Troll Nose":    {"creature": "Troll",                    "effect_key": "hp_regen_pct",                 "value": 20,
                                 "desc": "HP regeneration +20%"},
    "Broken Hel-Chain Link":   {"creature": "Garm",                     "effect_key": "myth_loss_pct",                "value": 25,
                                 "desc": "Mythical KO money loss -25%"},
    "Weighing-Scale Feather":  {"creature": "Ammut",                    "effect_key": "sell_pct",                     "value": 6,
                                 "desc": "Sell value +6%"},
    "Grapnel Talon":           {"creature": "Roc",                      "effect_key": "combat_accuracy_pct",          "value": 6,
                                 "desc": "In Mythical fights: combat accuracy +6%"},
    "Barrel-Thick Scale":      {"creature": "Sea Serpent of Cape Ann",  "effect_key": "incoming_dmg_pct",             "value": 8,
                                 "desc": "In Mythical fights: incoming damage -8%"},
    "Kraken Ink Vial":         {"creature": "Kraken",                   "effect_key": "sighting_double_clue_pct",     "value": 15,
                                 "desc": "15% chance a Global Sighting clue counts twice"},
    "Coffin Nail":             {"creature": "Vampires",                 "effect_key": "hunt_hp_restore",              "value": 3,
                                 "desc": "Restore 3 HP after a successful hunt (at most once every 15 s)"},
    "Silver-Burned Fang":      {"creature": "Werewolf",                 "effect_key": "myth_dmg_pct",                 "value": 10,
                                 "desc": "Damage against Mythicals +10%"},
    "Barbed Tail-Spine":       {"creature": "Manticore",                "effect_key": "punch_kick_accuracy_pct",      "value": 10,
                                 "desc": "In Mythical fights: Power Attack accuracy +10%"},
    "Black-Cloud Wisp":        {"creature": "Nue",                      "effect_key": "luck_world_condition_pct",     "value": 8,
                                 "desc": "+8% Luck during world conditions"},
    "Billabong Tusk":          {"creature": "Bunyip",                   "effect_key": "camp_capacity_pct",            "value": 20,
                                 "desc": "Hunting Camp capacity +20%"},
    "Coarse Yowie Hair":       {"creature": "Yowie",                    "effect_key": "camp_production_pct",          "value": 10,
                                 "desc": "Hunting Camp production +10%"},
    "Fire-Gland Sac":          {"creature": "Chimera",                  "effect_key": "first_hit_bonus_dmg",          "value": 10,
                                 "desc": "In Mythical fights: your first successful hit deals +10 bonus damage"},
    "Petrifying Eye":          {"creature": "Cockatrice",               "effect_key": "enemy_skip_pct",               "value": 8,
                                 "desc": "In Mythical fights: 8% chance the enemy skips its next attack"},
    "Bronze Nose-Ring":        {"creature": "Minotaur",                 "effect_key": "tracking_extra_mistake",       "value": 1,
                                 "desc": "+1 allowed mistake during Mythical tracking"},
    "Immortal Head Tooth":     {"creature": "Hydra",                    "effect_key": "hydra_survive_daily",          "value": 1,
                                 "desc": "In Mythical fights: once/day, a lethal hit leaves you at 1 HP instead"},
    "Snake-Mane Scale":        {"creature": "Cerberus",                 "effect_key": "max_hp_bonus",                 "value": 15,
                                 "desc": "Maximum HP +15"},
    "Stone-Gaze Lens":         {"creature": "Gorgon",                   "effect_key": "tracking_reveal_risk",         "value": 1,
                                 "desc": "Marks the riskiest choice during each tracking step"},
    "Reeking Wing-Feather":    {"creature": "Harpies",                  "effect_key": "hunt_cooldown_reduction",      "value": 0.35,
                                 "desc": "Hunt cooldown -0.35 sec"},
    "Six-Fanged Collar":       {"creature": "Scylla",                   "effect_key": "double_hit_pct",               "value": 8,
                                 "desc": "In Mythical fights: 8% chance a successful attack hits twice"},
    "Bone-Reef Lyre String":   {"creature": "Sirens",                   "effect_key": "myth_flee_pct",                "value": 20,
                                 "desc": "Flee success against Mythicals +20%"},
    "Frost-Matted Pelt":       {"creature": "Yeti",                     "effect_key": "first_enemy_hit_reduction_pct","value": 50,
                                 "desc": "In Mythical fights: the first enemy hit deals 50% less damage"},
    "Bottle of Dragon Breath": {"creature": "Dragon",                   "effect_key": "burn_on_hit",                  "value": 1,
                                 "desc": "In Mythical fights: your first hit applies burn for bonus damage over 3 turns"},
    "Everburning Ember":       {"creature": "Phoenix",                  "effect_key": "phoenix_revive_daily",         "value": 30,
                                 "desc": "In Mythical fights: once/day, a lethal hit leaves you at 30 HP and the fight goes on"},
    "Gold-Threaded Feather":   {"creature": "Griffin",                  "effect_key": "luck_pct",                     "value": 6,
                                 "desc": "+6% Luck"},
    "Primary Flight Quill":    {"creature": "Hippogriff",               "effect_key": "travel_instant_pct",           "value": 10,
                                 "desc": "10% chance travel completes instantly"},
    "Vial of Grave Dust":      {"creature": "Zombie",                   "effect_key": "ammo_save_pct",                "value": 12,
                                 "desc": "12% chance ammunition isn't consumed on a hunt"},
    "Hollow Fang":             {"creature": "Chupacabra",               "effect_key": "perfect_catch_hp_restore",     "value": 6,
                                 "desc": "Perfect Catches restore 6 HP (at most once every 10 s)"},
}

def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")

def creature_emoji(name: str) -> str:
    c = MYTHIC_CREATURES.get(name, {})
    slug = _slug(name)
    return EMOJI.get(f"creature_{slug}") or EMOJI.get(f"myth_{slug}") or c.get("fallback_emoji", EMOJI["crystal_ball"])

def trophy_emoji(name: str) -> str:
    """Custom emoji for a trophy/drop item name (see TROPHY_EFFECTS), falling
    back to the generic trophy icon when no dedicated art exists yet."""
    return EMOJI.get(f"trophy_{_slug(name)}") or EMOJI["trophy"]


# ─────────────────────────────────────────────
# TROPHY USE  ·  consumable timed effects (2026-09-27)
# ─────────────────────────────────────────────
# Using a trophy consumes one copy and switches its effect on for a while —
# longer for creatures from harder biomes: village 1h … celestial peaks 24h.
# Using one that's already running adds its duration again, up to the max.
TROPHY_MAX_ACTIVE_HOURS = 24
# Trophy self-healing is rate-limited so it tops up between fights instead of replacing healing items
# (3 HP a hunt every ~3 s was up to 60 HP/min against 4 HP/min of normal regen).
TROPHY_HEAL_COOLDOWN_S = {"hunt_hp_restore": 15, "perfect_catch_hp_restore": 10}
# Using the same timed-boost item again extends the running boost (up to this long) instead of adding a second copy.
TEMP_BOOST_MAX_MINUTES = 360

def trophy_duration_hours(trophy: str) -> int:
    creature = TROPHY_EFFECTS.get(trophy, {}).get("creature", "")
    tier = BIOME_TOOL_TIER.get(MYTHIC_CREATURES.get(creature, {}).get("biome", ""), 1)
    top = max(BIOME_TOOL_TIER.values())
    hours = 1 + (tier - 1) * (TROPHY_MAX_ACTIVE_HOURS - 1) / max(1, top - 1)
    return max(1, min(TROPHY_MAX_ACTIVE_HOURS, round(hours)))


# ─────────────────────────────────────────────
# PLAYER MARKET  (2026-09-27)
# ─────────────────────────────────────────────
MARKET_TAX            = 0.05             # of every sale, burned (removed from the economy)
MARKET_MAX_LISTINGS   = 10               # active listings per seller
MARKET_LISTING_HOURS  = 72               # unsold listings return to the seller after this
MARKET_PRICE_CAP_X    = 10               # highest price each = this × the item's fair value (app.market_price_cap)
MARKET_MIN_LEVEL      = 10               # to sell — keeps fresh alt accounts from funnelling loot
MARKET_MIN_AGE_DAYS   = 3


# ─────────────────────────────────────────────
# AMMO
# ─────────────────────────────────────────────

AMMO = {
    # ── ARROWS (Shortbow, Longbow) ──────────────────────────────
    "Wooden Arrow": {
        "ammo_type": "arrow",
        "description": "Basic fletched arrow. Steady but unremarkable.",
        "emoji": "🪵",
        "price": 10, "currency": "money",
        "boost_luck": 5, "boost_sell": 0, "boost_xp": 8,
    },
    "Iron Arrow": {
        "ammo_type": "arrow",
        "description": "Reinforced iron tip for better accuracy.",
        "emoji": "⚙️",
        "price": 30, "currency": "money",
        "boost_luck": 12, "boost_sell": 0, "boost_xp": 18,
    },
    "Enchanted Arrow": {
        "ammo_type": "arrow",
        "description": "Magically guided — rarely misses its mark.",
        "emoji": "✨",
        "price": 100, "currency": "money",
        "boost_luck": 30, "boost_sell": 0, "boost_xp": 40,
    },
    "Phantom Arrow": {
        "ammo_type": "arrow",
        "description": "Passes through walls and seeks rare prey.",
        "emoji": "👻",
        "price": 10, "currency": "gems",
        "boost_luck": 50, "boost_sell": 0, "boost_xp": 50,
    },
    # ── BOLTS (Crossbow) ────────────────────────────────────────
    "Crude Bolt": {
        "ammo_type": "bolt",
        "description": "Hastily carved bolt. Functional at best.",
        "emoji": "📌",
        "price": 25, "currency": "money",
        "boost_luck": 5, "boost_sell": 8, "boost_xp": 0,
    },
    "Steel Bolt": {
        "ammo_type": "bolt",
        "description": "Hardened steel tip for piercing tough hides.",
        "emoji": "🔩",
        "price": 75, "currency": "money",
        "boost_luck": 15, "boost_sell": 20, "boost_xp": 0,
    },
    "Gilded Bolt": {
        "ammo_type": "bolt",
        "description": "Gold-tipped bolt — prey fetches a higher price.",
        "emoji": "💛",
        "price": 200, "currency": "money",
        "boost_luck": 32, "boost_sell": 40, "boost_xp": 0,
    },
    "Venom Bolt": {
        "ammo_type": "bolt",
        "description": "Coated in rare venom that preserves pelt quality.",
        "emoji": "🐍",
        "price": 16, "currency": "gems",
        "boost_luck": 50, "boost_sell": 50, "boost_xp": 0,
    },
    # ── BULLETS (Musket, Hunting Rifle, Shotgun, Sniper Rifle) ──
    "Lead Ball": {
        "ammo_type": "bullet",
        "description": "Old-fashioned lead round. Gets the job done.",
        "emoji": "⚫",
        "price": 50, "currency": "money",
        "boost_luck": 0, "boost_sell": 8, "boost_xp": 5,
    },
    "Hollow Point": {
        "ammo_type": "bullet",
        "description": "Expands on impact — maximizes sell yield.",
        "emoji": "🔘",
        "price": 150, "currency": "money",
        "boost_luck": 0, "boost_sell": 22, "boost_xp": 12,
    },
    "Silver Bullet": {
        "ammo_type": "bullet",
        "description": "Mythically potent — effective against rare prey.",
        "emoji": "🌕",
        "price": 400, "currency": "money",
        "boost_luck": 10, "boost_sell": 38, "boost_xp": 30,
    },
    "Void Round": {
        "ammo_type": "bullet",
        "description": "Infused with dark matter — hunters fear nothing.",
        "emoji": "🌑",
        "price": 24, "currency": "gems",
        "boost_luck": 20, "boost_sell": 50, "boost_xp": 45,
    },
    # ── TRANQ DARTS (Tranq Gun) ─────────────────────────────────
    "Basic Tranq": {
        "ammo_type": "tranq_dart",
        "description": "Standard sedative — increases rare catch chance.",
        "emoji": "💊",
        "price": 95, "currency": "money",
        "boost_luck": 20, "boost_sell": 0, "boost_xp": 0,
    },
    "Potent Tranq": {
        "ammo_type": "tranq_dart",
        "description": "Heavy sedative — prey stays calm and valuable.",
        "emoji": "🧪",
        "price": 240, "currency": "money",
        "boost_luck": 30, "boost_sell": 0, "boost_xp": 0,
    },
    "Exotic Serum": {
        "ammo_type": "tranq_dart",
        "description": "Rare compound that draws out legendary creatures.",
        "emoji": "🔬",
        "price": 485, "currency": "money",
        "boost_luck": 40, "boost_sell": 0, "boost_xp": 0,
    },
    "Void Serum": {
        "ammo_type": "tranq_dart",
        "description": "Cosmic formula — almost guarantees rare catches.",
        "emoji": "🌌",
        "price": 32, "currency": "gems",
        "boost_luck": 50, "boost_sell": 0, "boost_xp": 0,
    },
    # ── ENERGY CELLS (Plasma Caster, Gravity Trap) ──────────────
    "Charged Cell": {
        "ammo_type": "energy_cell",
        "description": "Standard power cell. Efficient energy output.",
        "emoji": "🔋",
        "price": 140, "currency": "money",
        "boost_luck": 0, "boost_sell": 10, "boost_xp": 15,
    },
    "Overcharged Cell": {
        "ammo_type": "energy_cell",
        "description": "Overloaded cell — boosts scan range and XP gain.",
        "emoji": "⚡",
        "price": 355, "currency": "money",
        "boost_luck": 0, "boost_sell": 22, "boost_xp": 28,
    },
    "Plasma Core": {
        "ammo_type": "energy_cell",
        "description": "Condensed plasma — dramatically amplifies output.",
        "emoji": "🌟",
        "price": 710, "currency": "money",
        "boost_luck": 5, "boost_sell": 35, "boost_xp": 40,
    },
    "Singularity Cell": {
        "ammo_type": "energy_cell",
        "description": "A micro black hole — warps reality around prey.",
        "emoji": "🕳️",
        "price": 44, "currency": "gems",
        "boost_luck": 10, "boost_sell": 50, "boost_xp": 50,
    },
    # ── SOUL SHARDS (Soul Snare, Void Bow) ──────────────────────
    "Fractured Shard": {
        "ammo_type": "soul_shard",
        "description": "A cracked soul fragment — modest all-round boost.",
        "emoji": "💎",
        "price": 285, "currency": "money",
        "boost_luck": 8, "boost_sell": 8, "boost_xp": 8,
    },
    "Pure Shard": {
        "ammo_type": "soul_shard",
        "description": "A cleansed shard — balanced enhancement.",
        "emoji": "🔷",
        "price": 720, "currency": "money",
        "boost_luck": 18, "boost_sell": 18, "boost_xp": 18,
    },
    "Void Shard": {
        "ammo_type": "soul_shard",
        "description": "Dark matter crystallised — powerful all-round.",
        "emoji": "🟣",
        "price": 1_435, "currency": "money",
        "boost_luck": 32, "boost_sell": 32, "boost_xp": 32,
    },
    "Eternal Shard": {
        "ammo_type": "soul_shard",
        "description": "A shard from beyond — near-mythical enhancement.",
        "emoji": "🌠",
        "price": 60, "currency": "gems",
        "boost_luck": 48, "boost_sell": 48, "boost_xp": 48,
    },
    # ── COSMIC ROUNDS (Celestial Lance, Mythic Net, Dragon Cannon, Cosmic RPG) ──
    "Star Slug": {
        "ammo_type": "cosmic_round",
        "description": "Forged from meteorite — exceptional all-round power.",
        "emoji": "🌠",
        "price": 375, "currency": "money",
        "boost_luck": 10, "boost_sell": 10, "boost_xp": 10,
    },
    "Nebula Round": {
        "ammo_type": "cosmic_round",
        "description": "Compressed nebula gas — hunter becomes unstoppable.",
        "emoji": "🌌",
        "price": 940, "currency": "money",
        "boost_luck": 22, "boost_sell": 22, "boost_xp": 22,
    },
    "Celestial Core": {
        "ammo_type": "cosmic_round",
        "description": "Pure divine energy — bends fate in the hunter's favor.",
        "emoji": "✨",
        "price": 1_875, "currency": "money",
        "boost_luck": 38, "boost_sell": 38, "boost_xp": 38,
    },
    "Eternal Cosmos": {
        "ammo_type": "cosmic_round",
        "description": "The universe condensed — absolute peak performance.",
        "emoji": "🌀",
        "price": 80, "currency": "gems",
        "boost_luck": 50, "boost_sell": 50, "boost_xp": 50,
    },
    # ── NUKES (Nuke Launcher) ────────────────────────────────────
    "Nuke": {
        "ammo_type": "nuke_only",
        "description": "NUKE goes BADA-BOOM",
        "emoji": "💣",
        "price": 500, "currency": "gems",
        "boost_luck": 0, "boost_sell": 1_000, "boost_xp": 0,
    },
}

# Map ammo_type → compatible tool names (for shop display)
AMMO_TYPE_TOOLS: dict[str, list[str]] = {}
for _tname, _tdata in TOOLS.items():
    _at = _tdata.get("ammo_type")
    if _at:
        AMMO_TYPE_TOOLS.setdefault(_at, []).append(_tname)

AMMO_TYPE_LABELS = {
    "arrow":        "Arrows",
    "bolt":         "Bolts",
    "bullet":       "Bullets",
    "tranq_dart":   "Tranq Darts",
    "energy_cell":  "Energy Cells",
    "soul_shard":   "Soul Shards",
    "cosmic_round": "Cosmic Rounds",
    "nuke_only":    "Nukes",
}

AMMO_MAX_STACK = 9_999


# ── Wire tool / ammo icons from the EMOJI registry (single source of truth) ──
# TOOLS and AMMO carry an inline unicode "emoji" as a fallback; when a matching
# custom emoji exists in EMOJI (key = "tool_"/"ammo_" + name, spaces→underscores)
# it wins. Edit the id in the EMOJI dict at the top of this file, nowhere else.
for _tname in TOOLS:
    _ekey = "tool_" + _tname.lower().replace(" ", "_")
    if EMOJI.get(_ekey):
        TOOLS[_tname]["emoji"] = EMOJI[_ekey]

for _aname in AMMO:
    _ekey = "ammo_" + _aname.lower().replace(" ", "_")
    if EMOJI.get(_ekey):
        AMMO[_aname]["emoji"] = EMOJI[_ekey]


# ─────────────────────────────────────────────
# VEHICLES
# ─────────────────────────────────────────────

VEHICLES = {
    "Trail Boots":   {"emoji": "🥾", "tier":  1, "boost_cd": 0.3, "boost_luck":  0, "price":      500, "currency": "money", "description": "A reliable pair of boots. Slightly faster."},
    "Bicycle":       {"emoji": "🚲", "tier":  2, "boost_cd": 0.5, "boost_luck":  0, "price":    5_000, "currency": "money", "description": "Pedal your way to prey."},
    "Dirt Bike":     {"emoji": "🏍️", "tier":  3, "boost_cd": 0.7, "boost_luck":  0, "price":   25_000, "currency": "money", "description": "Off-road and fast."},
    "Pickup Truck":  {"emoji": "🚗", "tier":  4, "boost_cd": 1.0, "boost_luck":  0, "price":  100_000, "currency": "money", "description": "Reliable workhorse."},
    "4x4 Offroader": {"emoji": "🚙", "tier":  5, "boost_cd": 1.3, "boost_luck":  5, "price":  500_000, "currency": "money", "description": "Conquers any terrain."},
    "Rowboat":       {"emoji": "🛶", "tier":  6, "boost_cd": 1.5, "boost_luck":  5, "price":1_000_000, "currency": "money", "description": "Silent on the water."},
    "Helicopter":    {"emoji": "🚁", "tier":  7, "boost_cd": 1.7, "boost_luck":  0, "price":5_000_000, "currency": "money", "description": "Scout from above."},
    "Horse":         {"emoji": "🐴", "tier":  8, "boost_cd": 1.9, "boost_luck": 10, "price":10_000_000,"currency": "money", "description": "A hunter's best friend."},
    "Military Jeep": {"emoji": "🛻", "tier":  9, "boost_cd": 2.1, "boost_luck":  0, "price": 25_000_000, "currency": "money", "description": "Built for the toughest hunts."},
    "Hovercraft":    {"emoji": "🚀", "tier": 10, "boost_cd": 2.4, "boost_luck": 15, "price": 60_000_000, "currency": "money", "description": "Endgame speed machine."},
}

# Same wiring convention as TOOLS/AMMO above — a matching EMOJI["vehicle_<name>"]
# key wins over the inline unicode fallback.
for _vname in VEHICLES:
    _ekey = "vehicle_" + _vname.lower().replace(" ", "_")
    if EMOJI.get(_ekey):
        VEHICLES[_vname]["emoji"] = EMOJI[_ekey]


# ─────────────────────────────────────────────
# HUNTING CRATES
# ─────────────────────────────────────────────

import math as _math
import random as _random

# Crafting / material economy
# ── Hunt catch → materials (rolled per catch, of the caught animal's rarity) ──
# ── Gambling limits & house edge ─────────────────────────────────────────────
# Both still pay 2x — the house edge is in the ODDS, not the payout.
COINFLIP_PAYOUT        = 2.0
COINFLIP_WIN_CHANCE    = 0.475            # 47.5% x 2 = 95% return
RPS_PAYOUT             = 2.0              # ties refund the stake
RPS_ODDS               = (31, 33, 36)     # win / tie / lose weights -> 0.31*2 + 0.33*1 = 95% return
GAMBLE_BET_PER_SCALE   = 250    # max bet = this many 'x' (crate_value_scale) ...
GAMBLE_BET_FLOOR       = 5_000  # ... never below this ...
GAMBLE_BET_WEALTH_PCT  = 0.02   # ... but at least this share of the player's balance (so the rich can still play)
GAMBLE_MAX_WIN_MULT    = 12     # net profit on a single wager is capped at this x the max bet

SHARD_DROP_CHANCE      = 0.10   # +1 shard of that rarity, rolled for every catch
CRATE_DROP_CHANCE      = 0.05   # finished crate: PER HUNT (not per animal) at tool tier 1 ...
CRATE_DROP_TIER_BONUS  = 0.0015  # ... plus this much per tool tier ...
CRATE_DROP_HUNT_CAP    = 0.08   # ... up to this ceiling (a multi-catch weapon no longer multiplies crates)


def hunt_crate_chance(tool_tier: int, override: float | None = None, bonus: float = 0.0) -> float:
    """Chance that ONE hunt drops a finished crate. `override` replaces the base (events);
    `bonus` is an additive probability (Loch Silt Sample trophy) added after the cap."""
    base = (CRATE_DROP_CHANCE + CRATE_DROP_TIER_BONUS * max(0, tool_tier - 1)
            if override is None else override)
    return min(CRATE_DROP_HUNT_CAP if override is None else base, base) + max(0.0, bonus)
MYTH_SHARD_KILL_CHANCE = 0.20   # a mythic KILL → +1 mythic shard (no mythic catches exist)
# ── Crafting chain ──
CRYSTAL_SHARD_COST     = 5      # shards fused into one crystal (timed, via /craft)
CRYSTAL_CRAFT_SECONDS  = 300    # 5 min per crystal at level 1, queued serially ...
CRYSTAL_CRAFT_SECONDS_MIN = 180  # ... down to 3 min at level 1000 (see crystal_craft_seconds)
CRYSTAL_CRAFT_STEP_LEVELS = 100  # every this many levels the forge gets 12 s faster
CRYSTAL_CRAFT_STEP_SECONDS = 12


def crystal_craft_seconds(level: int) -> int:
    """Seconds one crystal takes to fuse: a higher-level forge isn't just longer, it's faster."""
    steps = max(0, int(level)) // CRYSTAL_CRAFT_STEP_LEVELS
    return max(CRYSTAL_CRAFT_SECONDS_MIN, CRYSTAL_CRAFT_SECONDS - steps * CRYSTAL_CRAFT_STEP_SECONDS)
CRAFT_QUEUE_MAX        = 20     # forge slots at level 1 — grows with level, see craft_queue_cap()
CRAFT_QUEUE_LEVEL_STEP = 50     # every this many levels…
CRAFT_QUEUE_PER_STEP   = 5      # …the forge gains this many slots
CRAFT_QUEUE_HARD_CAP   = 120    # reached at level 1000

def craft_queue_cap(level: int) -> int:
    """How many crystals a player of this level can have in the forge at once."""
    steps = max(0, int(level)) // CRAFT_QUEUE_LEVEL_STEP
    return min(CRAFT_QUEUE_HARD_CAP, CRAFT_QUEUE_MAX + steps * CRAFT_QUEUE_PER_STEP)
CRATE_CRYSTAL_COST     = 4      # crystals spent for one crate (instant, in the /craft crate shop)
# 5 shards x 4 crystals = 20 shards per crafted crate (was 81) — roughly 2x a direct drop's catches, so
# crafting is a real alternative without out-earning hunting drops.

# A crate reward that would do nothing (a title you already own, a permanent boost already at the cap)
# pays this many 'x' (crate_value_scale) in coins instead.
CRATE_DUPLICATE_PAYOUT_X = 5
# ── Crate open extras ──
CRATE_GEMSTONE_CHANCE      = 0.05   # any crate → a decorative gemstone of its rarity

_CRATE_PLACEHOLDER_EMOJI = emoji("crate_sample")   # generic crate art — fallback per tier

CRATE_TIERS = {
    "Common Crate": {
        "rarity": "common", "emoji": _CRATE_PLACEHOLDER_EMOJI, "crystal_cost": CRATE_CRYSTAL_COST,
        "description": "A basic crate. Contains modest rewards.",
        "color": RARITY_RGB["common"],
    },
    "Uncommon Crate": {
        "rarity": "uncommon", "emoji": _CRATE_PLACEHOLDER_EMOJI, "crystal_cost": CRATE_CRYSTAL_COST,
        "description": "A step up. Better odds on boosts and gems.",
        "color": RARITY_RGB["uncommon"],
    },
    "Rare Crate": {
        "rarity": "rare", "emoji": _CRATE_PLACEHOLDER_EMOJI, "crystal_cost": CRATE_CRYSTAL_COST,
        "description": "A rarer crate with better loot.",
        "color": RARITY_RGB["rare"],
    },
    "Epic Crate": {
        "rarity": "epic", "emoji": _CRATE_PLACEHOLDER_EMOJI, "crystal_cost": CRATE_CRYSTAL_COST,
        "description": "An epic crate. Rare boosts and big rewards.",
        "color": RARITY_RGB["epic"],
    },
    "Legendary Crate": {
        "rarity": "legendary", "emoji": _CRATE_PLACEHOLDER_EMOJI, "crystal_cost": CRATE_CRYSTAL_COST,
        "description": "A legendary crate. Permanent boosts possible.",
        "color": RARITY_RGB["legendary"],
    },
    "Mythic Crate": {
        "rarity": "mythic", "emoji": _CRATE_PLACEHOLDER_EMOJI, "crystal_cost": CRATE_CRYSTAL_COST,
        "description": "The rarest crate. Exclusive titles, massive rewards and the biggest boosts.",
        "color": RARITY_RGB["mythic"],
    },
}

# Per-tier crate art: picks up EMOJI["<rarity>_crate"] when uploaded, otherwise
# the generic `crate_sample` placeholder (currently the Rare tier has no art).
for _cn, _cd in CRATE_TIERS.items():
    _cd["emoji"] = EMOJI.get(f"{_cd['rarity']}_crate", _CRATE_PLACEHOLDER_EMOJI)

# Per-rarity gemstone icons — fall back to the matching crystal icon until art exists.
GEMSTONE_ICONS = {r: EMOJI.get(f"{r}_gemstone", CRYSTAL_ICONS[r]) for r in RARITY_KEYS}

# rarity key → crate name, and the reverse
RARITY_CRATE = {v["rarity"]: k for k, v in CRATE_TIERS.items()}
CRATE_RARITY = {k: v["rarity"] for k, v in CRATE_TIERS.items()}

# Reward pool definitions
# Each reward: (weight, type, data)
# types: money, gems, perm_boost, temp_boost, title, item
# money data: {"min_x": A, "max_x": B} — multiples of the OPENER's value scale
#   (crate_value_scale(level): the average animal value of the best biome their
#   level has unlocked). 2026-09-27: flat ◈ amounts made a village crate worth
#   ~266 animals per catch and let crates mint most of the money supply.
# perm_boost data: {"stat": "luck"|"sell"|"xp", "amount": N}
# temp_boost data: {"stat": "luck"|"sell"|"xp", "amount": N, "minutes": M}
# title data: {"title": "..."}
# item data: {"name": "...", "qty": N, "bag": "items"|"heal"} — bag picks which
#   inventory the item lands in (see ITEMS / HEALING_ITEMS below).
# 2026-09-27: item entries were added by taking weight OUT of each tier's
# money/temp_boost entries (proportionally, same ratios preserved) so a crate's
# total expected value didn't change — see the consumable-items plan.
# 2026-12: gems come up less often from Rare up (same amounts). Crates found while hunting gave top players ~195 gems an hour;
# now about 100, and a beginner ~22 instead of 28.

CRATE_REWARDS = {
    "Common Crate": [
        (36, "money",      {"min_x": 6,   "max_x": 25}),
        (27, "money",      {"min_x": 12,   "max_x": 50}),
        (5,  "gems",       {"min": 3,            "max": 8}),
        (9,  "temp_boost", {"stat": "luck",  "amount": 10, "minutes": 15}),
        (9,  "temp_boost", {"stat": "sell",  "amount": 10, "minutes": 15}),
        (9,  "temp_boost", {"stat": "xp",    "amount": 10, "minutes": 15}),
        (4,  "temp_boost", {"stat": "luck",  "amount": 15, "minutes": 30}),
        (4,  "temp_boost", {"stat": "sell",  "amount": 15, "minutes": 30}),
        (3,  "perm_boost", {"stat": "luck",  "amount": 1}),
        (2,  "perm_boost", {"stat": "sell",  "amount": 1}),
        (2,  "perm_boost", {"stat": "xp",    "amount": 1}),
        (4,  "item",       {"name": "Smoke Bomb",   "qty": 1, "bag": "items"}),
        (4,  "item",       {"name": "Regen Tonic",  "qty": 1, "bag": "heal"}),
        (4,  "item",       {"name": "Ammo Pouch",   "qty": 1, "bag": "items"}),
    ],
    "Uncommon Crate": [
        (34, "money",      {"min_x": 12,   "max_x": 50}),
        (23, "money",      {"min_x": 25,   "max_x": 100}),
        (6,  "gems",       {"min": 5,            "max": 12}),
        (11, "temp_boost", {"stat": "luck",  "amount": 15, "minutes": 30}),
        (11, "temp_boost", {"stat": "sell",  "amount": 15, "minutes": 30}),
        (9,  "temp_boost", {"stat": "xp",    "amount": 15, "minutes": 30}),
        (6,  "temp_boost", {"stat": "luck",  "amount": 20, "minutes": 45}),
        (6,  "temp_boost", {"stat": "sell",  "amount": 20, "minutes": 45}),
        (4,  "perm_boost", {"stat": "luck",  "amount": 1}),
        (3,  "perm_boost", {"stat": "sell",  "amount": 1}),
        (3,  "perm_boost", {"stat": "xp",    "amount": 1}),
        (4,  "item",       {"name": "Smoke Bomb",   "qty": 1, "bag": "items"}),
        (5,  "item",       {"name": "Scent Lure",   "qty": 1, "bag": "items"}),
    ],
    "Rare Crate": [
        (23, "money",      {"min_x": 50,   "max_x": 200}),
        (6,  "gems",       {"min": 8,            "max": 18}),
        (12, "temp_boost", {"stat": "luck",  "amount": 20, "minutes": 45}),
        (12, "temp_boost", {"stat": "sell",  "amount": 20, "minutes": 45}),
        (8,  "temp_boost", {"stat": "luck",  "amount": 30, "minutes": 90}),
        (8,  "temp_boost", {"stat": "sell",  "amount": 30, "minutes": 90}),
        (6,  "temp_boost", {"stat": "xp",    "amount": 30, "minutes": 90}),
        (5,  "perm_boost", {"stat": "luck",  "amount": 2}),
        (5,  "perm_boost", {"stat": "sell",  "amount": 2}),
        (5,  "perm_boost", {"stat": "xp",    "amount": 2}),
        (3,  "title",      {"title": "Lucky Find"}),
        (2,  "title",      {"title": "The Collector"}),
        (4,  "item",       {"name": "Iron Plating",   "qty": 1, "bag": "items"}),
        (4,  "item",       {"name": "Signal Flare",   "qty": 1, "bag": "items"}),
        (4,  "item",       {"name": "Danger Whistle", "qty": 1, "bag": "items"}),
        (4,  "item",       {"name": "Rare Bait",      "qty": 1, "bag": "items"}),
        (3,  "item",       {"name": "Weather Vane",   "qty": 1, "bag": "items"}),
    ],
    "Epic Crate": [
        (31, "money",      {"min_x": 75,   "max_x": 300}),
        (5,  "gems",       {"min": 12,           "max": 30}),
        (13, "temp_boost", {"stat": "luck",  "amount": 40, "minutes": 90}),
        (13, "temp_boost", {"stat": "sell",  "amount": 40, "minutes": 90}),
        (9,  "temp_boost", {"stat": "luck",  "amount": 50, "minutes": 120}),
        (9,  "temp_boost", {"stat": "sell",  "amount": 50, "minutes": 120}),
        (9,  "temp_boost", {"stat": "xp",    "amount": 50, "minutes": 120}),
        (8,  "perm_boost", {"stat": "luck",  "amount": 3}),
        (8,  "perm_boost", {"stat": "sell",  "amount": 3}),
        (8,  "perm_boost", {"stat": "xp",    "amount": 3}),
        (5,  "title",      {"title": "Epic Opener"}),
        (3,  "title",      {"title": "Gear Hoarder"}),
        (2,  "title",      {"title": "The Fortunate"}),
        (4,  "item",       {"name": "Iron Plating",  "qty": 1, "bag": "items"}),
        (5,  "item",       {"name": "Hunter's Stim", "qty": 1, "bag": "items"}),
        (3,  "item",       {"name": "Haul Wagon",    "qty": 1, "bag": "items"}),
    ],
    "Legendary Crate": [
        (34, "money",      {"min_x": 190,   "max_x": 750}),
        (6,  "gems",       {"min": 20,           "max": 45}),
        (8,  "temp_boost", {"stat": "luck",  "amount": 60, "minutes": 120}),
        (8,  "temp_boost", {"stat": "sell",  "amount": 60, "minutes": 120}),
        (8,  "temp_boost", {"stat": "luck",  "amount": 75, "minutes": 180}),
        (8,  "temp_boost", {"stat": "sell",  "amount": 75, "minutes": 180}),
        (8,  "temp_boost", {"stat": "xp",    "amount": 75, "minutes": 180}),
        (10, "perm_boost", {"stat": "luck",  "amount": 5}),
        (10, "perm_boost", {"stat": "sell",  "amount": 5}),
        (10, "perm_boost", {"stat": "xp",    "amount": 5}),
        (5,  "title",      {"title": "Crate Addict"}),
        (5,  "title",      {"title": "Legend in the Making"}),
        (3,  "title",      {"title": "The Privileged"}),
        (2,  "title",      {"title": "Legendary Opener"}),
        (3,  "item",       {"name": "Iron Plating",     "qty": 1, "bag": "items"}),
        (4,  "item",       {"name": "Hunter's Stim",    "qty": 1, "bag": "items"}),
        (4,  "item",       {"name": "Bloodhound Scent", "qty": 1, "bag": "items"}),
        (3,  "item",       {"name": "Trail Map",        "qty": 1, "bag": "items"}),
    ],
    "Mythic Crate": [
        (25, "money",      {"min_x": 500,  "max_x": 2_000}),
        (9,  "gems",       {"min": 40,           "max": 90}),
        (9,  "temp_boost", {"stat": "luck",  "amount": 100, "minutes": 180}),
        (9,  "temp_boost", {"stat": "sell",  "amount": 100, "minutes": 180}),
        (9,  "temp_boost", {"stat": "luck",  "amount": 100, "minutes": 180}),
        (9,  "temp_boost", {"stat": "sell",  "amount": 100, "minutes": 180}),
        (9,  "temp_boost", {"stat": "xp",    "amount": 100, "minutes": 180}),
        (10, "perm_boost", {"stat": "luck",  "amount": 8}),
        (10, "perm_boost", {"stat": "sell",  "amount": 8}),
        (10, "perm_boost", {"stat": "xp",    "amount": 8}),
        (5,  "title",      {"title": "Mythic Chaser"}),
        (5,  "title",      {"title": "Beyond Lucky"}),
        (3,  "title",      {"title": "The Anointed"}),
        (2,  "title",      {"title": "Mythic Opener"}),
        (1,  "title",      {"title": "The One Who Has Everything"}),
        (3,  "item",       {"name": "Iron Plating",  "qty": 1, "bag": "items"}),
        (4,  "item",       {"name": "Hunter's Stim", "qty": 1, "bag": "items"}),
        (3,  "item",       {"name": "Lucky Hammer",  "qty": 1, "bag": "items"}),
    ],
}


# The very first crate of a new player is always the same, so it leads straight to a new species. An Epic or better crate
# keeps its own prize and gives the items on top.
FIRST_CRATE_MONEY_X = 30
FIRST_CRATE_ITEMS   = [("Fresh Tracks", 1), ("Bandage", 2)]
FIRST_CRATE_OWN_PRIZE = ("Epic Crate", "Legendary Crate", "Mythic Crate")

# Every later crate gives its one prize as before. Some are PACKED: items on top (never gems, titles or permanent boosts, never
# an item that is sold for gems). (chance, pool); a pool is {item: weight}.
CRATE_PACK_ITEMS = 2
_PACK_A = {"Scent Lure": 3, "Bandage": 3, "Smoke Bomb": 2, "Camp Rations": 2, "Ammo Pouch": 2, "Fresh Tracks": 1, "Seed Bag": 2}
_PACK_B = {"Rare Bait": 3, "First Aid Kit": 3, "Weather Vane": 2, "Iron Plating": 2, "Hunter's Stim": 2, "Fresh Tracks": 2,
           "Seed Bag": 2, "Old Lantern": 2, "Beast Skull": 1, "Emerald Ring": 1}
_PACK_C = {"Bloodhound Scent": 3, "Lucky Hammer": 2, "Field Medkit": 2, "Fresh Tracks": 3,
           "Golden Apple": 2, "Skeleton Key": 2, "Old Lantern": 2, "Ruby Amulet": 1, "Dragon Egg": 1}
CRATE_PACKED = {
    "Common Crate": (0.06, _PACK_A), "Uncommon Crate": (0.08, _PACK_A), "Rare Crate": (0.10, _PACK_B),
    "Epic Crate": (0.12, _PACK_B), "Legendary Crate": (0.25, _PACK_C), "Mythic Crate": (1.0, _PACK_C),
}


def crate_odds(crate_name: str) -> dict:
    """{kind: chance} of a crate's main prize."""
    pool = CRATE_REWARDS[crate_name]
    total = sum(w for w, *_ in pool)
    out: dict = {}
    for w, kind, _d in pool:
        out[kind] = out.get(kind, 0) + w / total
    return out


def crate_value_scale(level: int) -> int:
    """◈ value of one 'x' in a crate money roll: the average animal value of the
    best biome the player's level has unlocked (village ~174 … celestial ~30,750),
    so a crate is worth the same number of catches at every stage of the game."""
    best = BIOME_LEVELS[0][0]
    for biome, req in BIOME_LEVELS:
        if level >= req:
            best = biome
    vals = [ANIMAL_DATA[a]["value"] for a in BIOME_ANIMALS.get(best, []) if a in ANIMAL_DATA]
    return max(1, round(sum(vals) / len(vals))) if vals else 1


# ── Active-play rewards (2026-10-10) ──────────────────────────────────────
# Hunting in person pays more than the same animal brought in by the idle camp, and every
# level gained pays a cash bonus sized to the biome that level has unlocked. Neither touches
# crate_value_scale, so crates, quests and bet caps keep their old size.
ACTIVE_HUNT_SELL_MULT = 1.65
ACTIVE_HUNT_XP_MULT   = 1.5
LEVEL_UP_CASH_X       = 10     # catches' worth of ◈ per level gained


# The camp lodge: something endless to spend ◈ on. Purely for show (camp screen + profile); it survives a prestige.
LODGE_BASE_PRICE   = 50_000_000
LODGE_PRICE_GROWTH = 1.2
LODGE_MIN_LEVEL    = 500      # hidden until then (or until your first prestige), so new players don't see it
LODGE_STAGES = [(1, "🛖 Lean-to"), (5, "🏡 Log Cabin"), (10, "🏠 Hunting Lodge"), (15, "🏘️ Stone Lodge"), (20, "🏛️ Grand Hall"),
                (30, "🏯 Mountain Keep"), (40, "🏰 Hunter's Castle"), (50, "👑 Royal Lodge")]


def lodge_price(level: int) -> int:
    """◈ to raise a lodge from `level` to the next one."""
    p = LODGE_BASE_PRICE * LODGE_PRICE_GROWTH ** level
    return int(round(p, 2 - len(str(int(p)))))


def lodge_name(level: int) -> str:
    return next((n for need, n in reversed(LODGE_STAGES) if level >= need), "")


def level_up_cash(level_before: int, level_after: int) -> int:
    """◈ paid for going from ``level_before`` to ``level_after``."""
    return sum(LEVEL_UP_CASH_X * crate_value_scale(lvl) for lvl in range(level_before + 1, level_after + 1))


def crate_average_gems(crate_name: str) -> float:
    pool = CRATE_REWARDS.get(crate_name, [])
    return sum(w * (d["min"] + d["max"]) / 2 for w, kind, d in pool if kind == "gems") / max(1, sum(w for w, *_ in pool))


def daily_card_gems(level: int, mult: float) -> dict:
    """{stamp: gems} of one trail card for a daily multiplier of `mult`. Until 2026-12 every second /daily paid gems. A full
    card pays the same as those seven claims did (0 to 10% more), and the gems inside its crates count toward that."""
    tier = get_daily_tier(level)
    old  = len(DAILY_CARD) * (tier["gems_min"] + tier["gems_max"]) / 4 * mult
    left = max(0, _math.ceil(old * 1.03 - sum(crate_average_gems(c) for stamp in DAILY_CARD for c in stamp)))
    a, b = DAILY_CARD_GEM_STAMPS
    return {a: left // 2, b: left - left // 2}


def crate_average_money(crate_name: str, level: int) -> int:
    """Average ◈ one of these crates pays when it was earned at ``level``."""
    pool = CRATE_REWARDS.get(crate_name, [])
    money = sum(w * (d["min_x"] + d["max_x"]) / 2 for w, kind, d in pool if kind == "money" and "min_x" in d)
    return int(money / max(1, sum(w for w, *_ in pool)) * crate_value_scale(level))


def open_crate(crate_name: str, value_scale: int = 1) -> dict:
    """Roll a reward from the given crate. Returns reward dict. Money rewards
    are multiples of ``value_scale`` (see crate_value_scale)."""
    pool = CRATE_REWARDS.get(crate_name, [])
    if not pool:
        return {"type": "money", "amount": 0}

    weights = [w for w, *_ in pool]
    chosen  = _random.choices(pool, weights=weights, k=1)[0]
    _, rtype, rdata = chosen

    if rtype == "money":
        if "min_x" in rdata:
            mult = _random.uniform(rdata["min_x"], rdata["max_x"])
            return {"type": "money", "amount": max(1, int(mult * max(1, value_scale)))}
        return {"type": "money", "amount": _random.randint(rdata["min"], rdata["max"])}
    if rtype == "gems":
        return {"type": "gems", "amount": _random.randint(rdata["min"], rdata["max"])}
    if rtype == "perm_boost":
        return {"type": "perm_boost", "stat": rdata["stat"], "amount": rdata["amount"]}
    if rtype == "temp_boost":
        return {"type": "temp_boost", "stat": rdata["stat"],
                "amount": rdata["amount"], "minutes": rdata["minutes"]}
    if rtype == "title":
        return {"type": "title", "title": rdata["title"]}
    if rtype == "item":
        return {"type": "item", "name": rdata["name"], "qty": rdata.get("qty", 1),
                "bag": rdata.get("bag", "items")}
    return {"type": "money", "amount": 0}


# ─────────────────────────────────────────────
# HUNT CATCH → MATERIALS
# ─────────────────────────────────────────────
# Rolled once per catch. The SHARD rarity still mirrors the caught animal's
# rarity; the CRATE rarity is instead chosen from a biome-tiered weight table
# (roll_crate_rarity) so early biomes never yield legendary/mythic crates and
# the top biomes yield only epic+. Mythic shards never come from here (no mythic
# catches) — a mythic KILL rolls MYTH_SHARD_KILL_CHANCE separately in resolve_myth.

# Hunt-crate rarity by biome tool-tier (see BIOME_TOOL_TIER). Weights are
# relative, not percentages; tune freely. Rules kept: common is never more than
# ~10% of a tier's distribution, legendary/mythic stay tiny, and the very top
# biomes drop epic-or-better only. Announce every change via the /update log.
CRATE_TIER_WEIGHTS: dict[int, dict[str, float]] = {
    1: {"common": 10, "uncommon": 46, "rare": 30, "epic": 13, "legendary": 1,   "mythic": 0},    # tool tier 1–4
    2: {"common": 8,  "uncommon": 30, "rare": 37, "epic": 20, "legendary": 4.5, "mythic": 0.5},  # tool tier 5–9
    3: {"common": 3,  "uncommon": 14, "rare": 31, "epic": 37, "legendary": 13,  "mythic": 2},    # tool tier 10–16
    4: {"common": 0,  "uncommon": 0,  "rare": 0,  "epic": 88, "legendary": 10,  "mythic": 2},    # tool tier 17+
}

def _crate_tier_for_biome(biome: str) -> int:
    t = BIOME_TOOL_TIER.get(biome, 1)
    return 1 if t <= 4 else 2 if t <= 9 else 3 if t <= 16 else 4

# Animals are no longer picked uniformly from a biome's roster: the top rarities are
# down-weighted so a late biome's legendary roster slots don't mean 30-40% legendaries.
RARITY_PICK_WEIGHT = {"common": 1.0, "uncommon": 1.0, "rare": 1.0, "epic": 0.6, "legendary": 0.10, "mythic": 0.0}


def pick_biome_animal(biome: str) -> str:
    """One animal from `biome`'s roster, weighted by rarity (see RARITY_PICK_WEIGHT)."""
    roster = BIOME_ANIMALS[biome]
    weights = [RARITY_PICK_WEIGHT.get(ANIMAL_DATA.get(a, {}).get("rarity", "common"), 1.0) or 0.01
               for a in roster]
    return _random.choices(roster, weights=weights, k=1)[0]


def biome_catch_value(biome: str) -> float:
    """Average ◈ value of one ordinary catch in `biome`, with the real rarity weights."""
    vals = [(ANIMAL_DATA[a]["value"], RARITY_PICK_WEIGHT.get(ANIMAL_DATA[a].get("rarity", "common"), 1.0) or 0.01)
            for a in BIOME_ANIMALS.get(biome, []) if a in ANIMAL_DATA]
    return sum(v * w for v, w in vals) / sum(w for _, w in vals) if vals else 1.0


def roll_crate_rarity(biome: str) -> str:
    """Pick a crate rarity for a drop in ``biome`` from the tiered weight table."""
    w    = CRATE_TIER_WEIGHTS[_crate_tier_for_biome(biome)]
    keys = [k for k in w if w[k] > 0]
    return _random.choices(keys, weights=[w[k] for k in keys], k=1)[0]

def roll_catch_drops(rarity: str, crate_luck_boost: int = 0,
                     shard_chance: float | None = None,
                     crate_chance: float | None = None,
                     biome: str = "village",
                     crate_chance_bonus: float = 0.0) -> dict:
    """Returns {'shard': rarity|None, 'crate': crate_name|None} for one catch.
    Each point of crate_luck adds +0.5% to the shard chance. `shard_chance` /
    `crate_chance` override the base rates (used by the buff event).
    `crate_chance_bonus` is an additive 0-1 probability bump (Loch Silt Sample
    trophy). The crate's rarity comes from the biome-tiered table, not the
    animal's rarity."""
    if rarity not in RARITY_KEYS or rarity == "mythic":
        rarity = "common"
    base_shard = SHARD_DROP_CHANCE if shard_chance is None else shard_chance
    base_crate = (CRATE_DROP_CHANCE if crate_chance is None else crate_chance) + max(0.0, crate_chance_bonus)
    shard_p = base_shard + max(0, crate_luck_boost) * 0.005
    return {
        "shard": rarity if _random.random() < shard_p else None,
        "crate": RARITY_CRATE[roll_crate_rarity(biome)] if _random.random() < base_crate else None,
    }


# ─────────────────────────────────────────────
# SHOP BOOST ITEMS
# ─────────────────────────────────────────────

# Hard ceilings a *regular* player can reach through normal play. Enforced only
# on new gains (shop, tribe shop, crate perm-boosts) — never retroactively, and
# admin set_*/max_boosts stay uncapped so tester accounts can still be maxed.
MAX_PERSONAL_BOOST = 500   # each of data[uid]["boosts"] luck / sell / xp
MAX_TRIBE_BOOST    = 200   # each of a tribe's luck_boost / sell_price_boost / xp_boost
MAX_TEMP_BOOST     = 200   # combined timed luck / sell / xp boosts (items, crates, scratch pads) per stat
HEALING_BUY_CAP    = 15    # healing items you can hold before the shop stops selling more

# Old shop names -> current ones (stale buttons + saved purchase counts still resolve).
SHOP_ITEM_RENAMES = {"Crate Charm": "Shard Charm"}

# Price escalates per successive upgrade: 5, 10, 15 … 50 gems (see shop_boost_price).
# "price" is the 1st-upgrade cost, kept for any generic consumer.
SHOP_BOOST_ITEMS = {
    "Lucky Charm": {
        "description": "+5% luck each time.",
        "price": 5, "price_step": 5, "currency": "gems",
        "max_qty": 10,
        "boost_key": "luck", "boost_amt": 5,
    },
    "Sellmaster Scroll": {
        "description": "+5% sell price each time.",
        "price": 5, "price_step": 5, "currency": "gems",
        "max_qty": 10,
        "boost_key": "sell", "boost_amt": 5,
    },
    "XP Tome": {
        "description": "+5% XP each time.",
        "price": 5, "price_step": 5, "currency": "gems",
        "max_qty": 10,
        "boost_key": "xp", "boost_amt": 5,
    },
    "Shard Charm": {     # was "Crate Charm" until 2026-10-05 — it only ever boosted shard drops
        "description": "+0.5% chance to find a shard on a hunt, each time.",
        "price": 5, "price_step": 5, "currency": "gems",
        "max_qty": 10,
        "boost_key": "crate_luck", "boost_amt": 1,
    },
}


def shop_boost_price(item_name: str, bought: int) -> int:
    """Gem cost of the NEXT (``bought`` + 1-th) upgrade of a shop boost.
    Escalates in ``price_step`` increments: 5, 10, 15 … step × max_qty."""
    item = SHOP_BOOST_ITEMS.get(item_name, {})
    step = item.get("price_step")
    if not step:
        return int(item.get("price", 0))
    n = max(0, min(int(bought), item.get("max_qty", 10) - 1))
    return step * (n + 1)


# ─────────────────────────────────────────────
# TRIBE PROGRESSION  (Phase 1 — all values are starting points to tune)
# ─────────────────────────────────────────────
# Tribe XP is separate from player XP and only earned by post-join activity.
# Never awarded for gambling / purchases / trades / deposits.
TRIBE_XP_HUNT           = 1        # per successful hunt
TRIBE_XP_HUNT_CAP_DAY   = 100      # per member per day at the full rate
TRIBE_XP_HUNT_SLOW_EVERY   = 10    # past that, 1 XP for every this many hunts ...
TRIBE_XP_HUNT_SLOW_CAP_DAY = 50    # ... for up to this much more a day
TRIBE_XP_DAILY          = 25       # claiming the daily reward — once/member/day
TRIBE_XP_TASK           = 50       # claiming a daily quest
TRIBE_XP_TASK_CAP_DAY   = 2        # per member per day
TRIBE_XP_CONTRACT       = (500, 400, 700)   # Hunting / Exploration / Teamwork — tribe-wide
TRIBE_XP_BOSS           = 1000     # once/tribe/week (boss fight — not built yet)

TRIBE_LEVEL_CAP         = 30
def tribe_xp_to_next(level: int) -> int:
    """XP to go from `level` to `level + 1`. 1000 for L1→2, +400 per level."""
    return 1000 + 400 * (max(1, level) - 1)

# tribe level → base member cap (highest key ≤ level wins). The Perk-Shop "+1 Slot"
# purchase still stacks on top of this floor.
TRIBE_MEMBER_CAP        = {1: 10, 5: 12, 10: 15, 15: 18, 20: 20}

def tribe_member_cap(level: int) -> int:
    return max(v for k, v in TRIBE_MEMBER_CAP.items() if k <= max(1, level))

# feature unlocks by tribe level (Phase 1 wires member cap + contracts; the rest are
# gated placeholders until their systems ship)
TRIBE_UNLOCK_CONTRACTS   = 2
TRIBE_UNLOCK_TREASURY    = 3
TRIBE_UNLOCK_EXPEDITIONS = 4
TRIBE_UNLOCK_BOSS        = 5

TRIBE_RECRUIT_PROBATION_H = 24     # recruit → member auto-promote
TRIBE_REJOIN_COOLDOWN_H   = 48     # after leaving/kick, wait before joining another
TRIBE_CONTRACT_MIN_GROUP  = 3      # minimum scaling group (a 3-hunter tribe can finish its own contracts)
TRIBE_LOG_MAX             = 50

# Weekly shared contracts. `target` is computed from the frozen scaling group.
TRIBE_CONTRACTS = [
    {"kind": "hunting",     "label": "Combined Haul",
     "desc": "Catch {target} animals as a tribe this week.",
     "per_scale": 300, "min_target": 300},
    {"kind": "exploration", "label": "Spread Out",
     "desc": "Hunt in {target} different biomes this week.",
     "per_scale": 0, "min_target": 3, "max_target": 5},
    {"kind": "teamwork",    "label": "All Hands",
     "desc": "{target} members each complete 2 personal tasks this week.",
     "per_scale": 1, "min_target": 3},
]


# ─────────────────────────────────────────────
# TRIBE TREASURY  ·  pooled funds + member-voted upgrades   (all values to tune)
# ─────────────────────────────────────────────
# Members deposit ◈ / 💎. There is NO withdrawal — the pool can only be spent on
# tribe upgrades, so it can't be used to move money between accounts. A leader or
# officer proposes an upgrade; full members (not Recruits) vote; a strict majority
# of them buys it. Deposits never earn tribe XP (same rule as gambling/gifts).
TRIBE_DEPOSIT_MIN_MONEY = 1_000
TRIBE_PROPOSAL_HOURS    = 24          # an unresolved proposal expires after this
TRIBE_UPGRADE_HISTORY   = 8           # resolved proposals kept for the Treasury page

# kind: "boost" (+step to a td field, capped by MAX_TRIBE_BOOST) · "slot" (+1 member cap)
#       "level" (td["upgrades"][key] = 0..max). `costs` for "level" is per next-level.
TRIBE_TREASURY_UPGRADES = {
    "scout_network":    {"label": "Scout Network",   "kind": "level", "currency": "money",
                         "costs": (400_000, 1_200_000, 3_000_000), "unlock": 4, "emoji": "🔭",
                         "desc": "+10 min Hunting Party window per level"},
    "garrison":         {"label": "Outpost Garrison", "kind": "level", "currency": "money",
                         "costs": (600_000, 1_800_000, 4_500_000), "unlock": 5, "emoji": "🏰",
                         "desc": "+15% territory influence per level"},
    "luck_boost":       {"label": "Luck Boost +5%",  "kind": "boost", "field": "luck_boost",
                         "step": 5, "currency": "money", "base": 50_000,  "unlock": 3, "emoji": "🍀"},
    "sell_price_boost": {"label": "Sell Boost +5%",  "kind": "boost", "field": "sell_price_boost",
                         "step": 5, "currency": "money", "base": 50_000,  "unlock": 3, "emoji": "💰"},
    "xp_boost":         {"label": "XP Boost +5%",    "kind": "boost", "field": "xp_boost",
                         "step": 5, "currency": "money", "base": 50_000,  "unlock": 3, "emoji": "⭐"},
    "max_members":      {"label": "+1 Member Slot",  "kind": "slot",  "currency": "gems",
                         "base": 100, "unlock": 3, "emoji": "🧑"},
    "war_banner":       {"label": "War Banner",      "kind": "level", "currency": "money",
                         "costs": (500_000, 1_500_000, 4_000_000), "unlock": 4, "emoji": "🚩",
                         "desc": "+10% tribe XP per level"},
    "contract_board":   {"label": "Contract Board",  "kind": "level", "currency": "gems",
                         "costs": (150, 300), "unlock": 4, "emoji": "📜",
                         "desc": "+1 weekly contract reroll per level"},
    "trophy_hall":      {"label": "Trophy Hall",     "kind": "level", "currency": "money",
                         "costs": (750_000, 2_000_000, 5_000_000), "unlock": 10, "emoji": "🏆",
                         "desc": "+20% tribe-boss rewards per level"},
}

def tribe_upgrade_cost(key: str, current: int) -> int:
    """Price of the NEXT purchase of `key` given its current state: a boost's
    current % (e.g. 15), a slot upgrade's 0, or a leveled upgrade's current level.
    0 = nothing left to buy."""
    spec = TRIBE_TREASURY_UPGRADES.get(key)
    if not spec:
        return 0
    if spec["kind"] == "boost":
        if current >= MAX_TRIBE_BOOST:
            return 0
        return spec["base"] * (current // spec["step"] + 1)
    if spec["kind"] == "slot":
        return spec["base"]
    costs = spec["costs"]
    return costs[current] if 0 <= current < len(costs) else 0

# Tribe emblems — bought from the treasury by a leader/officer, shown beside the
# tribe's name on its panel, in /tribe info and on the tribe leaderboard.
TRIBE_EMBLEMS = {
    "wolf":     {"emoji": "🐺", "label": "Wolf",     "price": 100_000,   "unlock": 3},
    "bear":     {"emoji": "🐻", "label": "Bear",     "price": 100_000,   "unlock": 3},
    "eagle":    {"emoji": "🦅", "label": "Eagle",    "price": 150_000,   "unlock": 5},
    "boar":     {"emoji": "🐗", "label": "Boar",     "price": 150_000,   "unlock": 5},
    "stag":     {"emoji": "🦌", "label": "Stag",     "price": 300_000,   "unlock": 8},
    "serpent":  {"emoji": "🐍", "label": "Serpent",  "price": 300_000,   "unlock": 8},
    "crown":    {"emoji": "👑", "label": "Crown",    "price": 750_000,   "unlock": 12},
    "dragon":   {"emoji": "🐉", "label": "Dragon",   "price": 1_500_000, "unlock": 15},
    "phoenix":  {"emoji": "🔥", "label": "Phoenix",  "price": 3_000_000, "unlock": 20},
}
# Banner colors — same price tier, tint the tribe panel.
TRIBE_BANNER_COLORS = {
    "crimson": ("Crimson", 0xC0392B), "azure":  ("Azure",  0x2980B9),
    "forest":  ("Forest",  0x27AE60), "amber":  ("Amber",  0xF39C12),
    "violet":  ("Violet",  0x8E44AD), "onyx":   ("Onyx",   0x2C3E50),
}
TRIBE_BANNER_PRICE = 200_000

# ─────────────────────────────────────────────
# TRIBE TEAMWORK  ·  hunting parties, territory control, weekly reward chest
# ─────────────────────────────────────────────
# Built so a tribe of three genuinely active hunters can compete with a big one:
# party tiers start at 2 members, territory is scored PER ACTIVE HUNTER, and the
# weekly chest is judged against each member's own contribution, not the tribe's size.

# Hunting Party — members who hunt the same biome within the window (they never need
# to be online together). Gives a modest tracking edge: better rare/mythic odds.
TRIBE_PARTY_WINDOW_MIN = 30
TRIBE_PARTY_TIERS = (          # (distinct members, tier) — highest match wins
    (5, {"name": "Full Party",    "rare": 1.18, "myth": 1.15}),
    (3, {"name": "Hunting Party", "rare": 1.12, "myth": 1.08}),
    (2, {"name": "Duo",           "rare": 1.06, "myth": 1.00}),
)
TRIBE_PARTY_CP_BONUS = 1       # extra weekly chest point for every hunt made inside a party

# Territory — every biome has an outpost. Hunting (and mythic kills) there earn the
# tribe influence; the top tribe PER ACTIVE HUNTER holds it for the following week.
TRIBE_TERRITORY_UNLOCK       = 2      # tribe level
TRIBE_TERRITORY_HUNT_PTS     = 1
TRIBE_TERRITORY_CATCH_PTS    = 1
TRIBE_TERRITORY_MYTH_PTS     = 30
TRIBE_TERRITORY_DAY_CAP      = 150    # per member per day, across all biomes
TRIBE_TERRITORY_ACTIVE_PTS   = 30     # a member counts as an active hunter there from this many points
TRIBE_TERRITORY_MIN_SCORE    = 100    # influence per active hunter needed to claim an outpost
TRIBE_TERRITORY_MIN_HUNTERS  = 3      # divisor floor, so one lone hunter can't win on a tiny denominator
TRIBE_TERRITORY_RARE_MULT    = 1.05   # holders' members hunting there
TRIBE_TERRITORY_TRIBUTE_XP   = 300    # tribe XP per held outpost, paid at settlement
TRIBE_GARRISON_PER_LEVEL     = 0.15

# Weekly Reward Chest — contribution points (CP) earned by individuals; at the week
# rollover everyone over the threshold gets a chest, and tribe milestones improve it.
TRIBE_CP_DAILY      = 25
TRIBE_CP_TASK       = 50
TRIBE_CP_MYTH       = 40
TRIBE_CP_MYTH_CAP_DAY = 3
TRIBE_CHEST_TIERS = (          # (min CP, label, base crate) — highest match wins
    (1500, "Gold",   "Epic Crate"),
    (500,  "Silver", "Rare Crate"),
    (150,  "Bronze", "Uncommon Crate"),
)
TRIBE_CHEST_CRATE_LADDER = ("Common Crate", "Uncommon Crate", "Rare Crate", "Epic Crate", "Legendary Crate")
TRIBE_CHEST_PARTY_HUNTS = 20   # party hunts in a week that count as a milestone
TRIBE_CONTRACT_CRATES = ("Uncommon Crate", "Uncommon Crate", "Rare Crate")   # personal reward per contract

# ─────────────────────────────────────────────
# TRIBE BOSS  ·  one shared boss per week once a tribe reaches TRIBE_UNLOCK_BOSS
# ─────────────────────────────────────────────
# HP = TRIBE_BOSS_HP_PER_SCALE * hunters who were active last week * the boss's hp_mult, less if
# the boss appears partway through the week (a tribe that has just unlocked it).
# Normal play deals the damage, up to TRIBE_BOSS_DAY_CAP per hunter per day: everyone needs about
# three good days whatever their gear, so one veteran can't finish the tribe's week in 20 minutes
# and a small tribe can still win. a defeated boss pays tribe XP, a treasury gift, a
# crate per real contributor and a title for the top damage dealer.
TRIBE_BOSS_HP_PER_SCALE = 1_000
TRIBE_BOSS_DAMAGE = {"hunt": 1, "catch": 1, "daily": 10, "quest": 15, "myth_kill": 150}
TRIBE_BOSS_DAY_CAP = 350               # most damage one hunter can deal per day (UTC)
TRIBE_BOSS_MIN_SHARE = 0.03            # damage share needed to earn the crate
TRIBE_BOSS_TREASURY_PER_SCALE = 5_000  # ◈ gifted to the treasury on a kill
TRIBE_BOSSES = [
    {"key": "behemoth", "name": "Ironhide Behemoth",  "emoji": "🦣", "hp_mult": 1.00,
     "blurb": "A mammoth in rusted armor of its own hide. It has trampled three camps this month.",
     "title": "Behemoth-Breaker"},
    {"key": "roc",      "name": "Stormwing Roc",      "emoji": "🦅", "hp_mult": 1.10,
     "blurb": "It rides the lightning and drops lightning-struck stags on anything that moves.",
     "title": "Stormcaller"},
    {"key": "stag",     "name": "The Hollow Stag",    "emoji": "🦌", "hp_mult": 1.05,
     "blurb": "Antlers like dead trees, eyes like lanterns. Hunters who follow it do not report back.",
     "title": "Hollow-Hunter"},
    {"key": "leviathan","name": "Tidecaller Leviathan","emoji": "🐋", "hp_mult": 1.20,
     "blurb": "The sea pulls back before it surfaces. Then it all comes in at once.",
     "title": "Tide-Turner"},
    {"key": "drake",    "name": "Emberfang Drake",    "emoji": "🐉", "hp_mult": 1.15,
     "blurb": "Every fire in the valley went out the same night. This is where the heat went.",
     "title": "Drakeslayer"},
]


# ─────────────────────────────────────────────
# GLOBAL EVENTS — activity mini-games  (Phase 1: Fox / Shipwreck / Duck)
# ─────────────────────────────────────────────
# Registry + `ev_*` buff wiring live in app.py; this is just the tunable data.
# Economy rule: cosmetics + per-event resources only — no money/gems/inventory risk.
EVENT_HOURS = 72          # activity/community events run this long

# ── 🦊 Thieving Fox ──
FOX_ATTEMPTS_DAY   = 5
FOX_LEAD_START     = 7
FOX_TITLE_AT       = 3    # perfect parcel recoveries → "Outfoxed"
FOX_ROUTES = {           # key → (lead delta on success, safe%, on-fail lead delta)
    "shortcut": {"label": "Shortcut", "lo": 3, "hi": 5, "safe": 60, "fail_lead": 2, "breaks_perfect": True},
    "steady":   {"label": "Steady",   "lo": 2, "hi": 2, "safe": 90, "fail_lead": 1, "breaks_perfect": True},
    "wait":     {"label": "Lie Low",  "lo": 1, "hi": 1, "safe": 100, "fail_lead": 0, "breaks_perfect": False},
}
FOX_SHOP = [   # cost in parcels → reward
    {"label": "Rare Crate",      "cost": 2, "crate": "Rare Crate"},
    {"label": "Epic Crate",      "cost": 4, "crate": "Epic Crate"},
    {"label": "Legendary Crate", "cost": 9, "crate": "Legendary Crate"},
]

# ── 🏴‍☠️ Shipwreck Scramble ──
SHIP_DIVES_DAY = 6
SHIP_SPOTS = {   # key → (salvage lo, hi, wipe% of unbanked, fraction lost)
    "deck":   {"label": "Search the Deck",  "lo": 2, "hi": 4,  "risk": 0,  "loss": 0.0},
    "cabins": {"label": "Ransack Cabins",   "lo": 4, "hi": 8,  "risk": 15, "loss": 0.25},
    "hold":   {"label": "Dive the Hold",    "lo": 8, "hi": 15, "risk": 35, "loss": 0.5},
}
SHIP_SHOP = [
    {"label": "Rare Crate",         "cost": 20,  "crate": "Rare Crate"},
    {"label": "Epic Crate",         "cost": 45,  "crate": "Epic Crate"},
    {"label": "Mythic Crate",       "cost": 120, "crate": "Mythic Crate"},
    {"label": "Title: Wreck Diver",  "cost": 50,  "title": "Wreck Diver"},
    {"label": "Title: Salvage Baron","cost": 250, "title": "Salvage Baron"},
]

# ── 🦆 Duck Takeover ──
DUCK_BREAD_DAY   = 60          # bread crumbs a player can bank per day
DUCK_FEED_CHUNK  = 25          # bread moved per "Feed the Ducks" press
DUCK_GOAL_BASE   = 400         # community goal = base * max(5, recent-active)
DUCK_CONTRIB_MIN = 30          # bread contributed to qualify for the ending reward
DUCK_ENDINGS = {
    "negotiate": {"label": "Negotiate", "title": "Duck Diplomat",
                  "text": "A treaty is signed in breadcrumbs. The ducks return the shop, mostly intact."},
    "distract":  {"label": "Distract",  "title": "Master of Distraction",
                  "text": "Someone throws a whole loaf into the sea. The ducks give chase. Shop reclaimed."},
    "challenge": {"label": "Challenge",  "title": "Duck Slayer",
                  "text": "You challenge the Duck King to single combat. It goes about how you'd expect, but the shop is yours again."},
}


# ─────────────────────────────────────────────
# STARTER SPECIALTIES  ·  chosen once, at the end of onboarding (Idle Hunter V2)
# ─────────────────────────────────────────────
# A small, one-time nudge: one 30-minute temp boost (data[uid]["temp_boosts"]
# entry) plus one tiny kit item. Never repeatable (onboarding["starter_pack"]
# guards it). 2026-10-09 redesign: each specialty is ONE clear stat at the same
# +25% — so the three feel different (rarer finds / faster levels / fatter
# sales) without any being the "wrong" pick — and the little kit matches the
# playstyle. All three are worth about the same: +25% of one stat for half an
# hour, plus roughly one Bandage's worth of extra.
#   "kit": {"smoke_bomb"/"bandage" → item/healing counts, "money" → coins}
STARTER_PACKS = {
    "scout":  {"label": "Scout",  "emoji": "🐾",
               "boosts": {"luck": 25},
               "kit": {"item": {"Smoke Bomb": 1}},
               "duration": 1800,
               "blurb": "+25% Luck for 30 min and a Smoke Bomb. You find rare animals more often."},
    "hunter": {"label": "Hunter", "emoji": "🎯",
               "boosts": {"xp": 25},
               "kit": {"heal": {"Bandage": 1}},
               "duration": 1800,
               "blurb": "+25% XP for 30 min and a Bandage. You level up faster."},
    "trader": {"label": "Trader", "emoji": "💰",
               "boosts": {"sell": 25},
               "kit": {"money": 100},
               "duration": 1800,
               "blurb": "+25% Sell Value for 30 min and ◈ 100. You get more money for your animals."},
}


# ─────────────────────────────────────────────
# DAILY TIERS
# ─────────────────────────────────────────────
# Each entry is a dict so bot.py can access tier["money_min"] etc.
# get_daily_tier(level) returns the correct tier dict.

DAILY_TIERS: list[dict] = [          # gems: what one /daily is worth on average is (gems_min + gems_max) / 4, see daily_card_gems
    {"min_level":    1, "gems_min":   3, "gems_max":    8},
    {"min_level":   50, "gems_min":   5, "gems_max":   12},
    {"min_level":  100, "gems_min":   8, "gems_max":   18},
    {"min_level":  250, "gems_min":  12, "gems_max":   25},
    {"min_level":  500, "gems_min":  18, "gems_max":   40},
    {"min_level": 1000, "gems_min":  30, "gems_max":   65},
    {"min_level": 1200, "gems_min":  40, "gems_max":   80},
]

# /daily pays the money of this many of the player's own hunts: 40 to 50 for a new player, 5 to 10 for a strong one. What one
# hunt pays decides, not the level: it goes from about 390 on day one to 1.8 million. In between it falls like a flat 1/x: fast
# at first, then slower and slower. Every day still pays more than before when a player gets stronger (tests/test_daily_scale.py).
DAILY_HUNTS_NEW      = (40, 50)
DAILY_HUNTS_STRONG   = (5, 10)
DAILY_ONE_HUNT       = (1_000, 1_000_000)   # up to the first a player counts as new, from the second on as strong
DAILY_CURVE          = 0.25                 # bigger = falls faster at the start. Must stay under 1, or getting stronger pays less
DAILY_MISSED         = 1 / 6                # this share more for each day not claimed ...
DAILY_MISSED_MAX     = 1 / 2                # ... but never as much as claiming would have paid


def newness(one_hunt: float) -> float:
    """1.0 for a new player, 0.0 for a strong one, on the curve in between. /daily and /vote are sized with it."""
    new, strong = DAILY_ONE_HUNT
    floor = (new / strong) ** DAILY_CURVE
    return max(0.0, (min(1.0, new / max(1.0, one_hunt)) ** DAILY_CURVE - floor) / (1 - floor))


def daily_hunts(one_hunt: float) -> tuple:
    """(least, most) hunts of money a /daily is worth for a player whose hunt pays this much."""
    share = newness(one_hunt)
    return tuple(b + (a - b) * share for a, b in zip(DAILY_HUNTS_NEW, DAILY_HUNTS_STRONG))

# The trail card: one stamp for each claim (never "in a row"), after the last stamp it starts again. Crates per stamp:
DAILY_CARD = [("Rare Crate",), ("Rare Crate", "Uncommon Crate"), ("Epic Crate",), ("Rare Crate", "Rare Crate"),
              ("Epic Crate",), ("Epic Crate", "Rare Crate"), ("Legendary Crate", "Epic Crate")]
DAILY_CARD_GEM_STAMPS = (3, 7)

# The gift: three of these are shown, the player takes one. need: "camp" / "ammo" / "species" (one of the region is missing).
# (name, bag, how many, need, what it does)
DAILY_GIFTS = [
    ("Fresh Tracks",  "items", 1,   "species", "your next hunt finds an animal you do not have yet"),
    ("Scent Lure",    "items", 2,   "",        "more luck for 15 minutes each"),
    ("Rare Bait",     "items", 1,   "",        "more luck for 20 minutes"),
    ("Weather Vane",  "items", 1,   "",        "more XP for 30 minutes"),
    ("Bandage",       "heal",  3,   "",        "each one heals 25 HP"),
    ("First Aid Kit", "heal",  1,   "",        "heals 60 HP"),
    ("Smoke Bomb",    "items", 2,   "",        "run away from a fight and lose no HP"),
    ("Camp Rations",  "items", 1,   "camp",    "your next 15 camp animals bring 25% more"),
    ("Basic Ammo",    "ammo",  100, "ammo",    "for the tool you use now"),
]
DAILY_GIFTS_RARE = [                                        # sold for gems, so they only turn up now and then
    ("Trail Map",  "items", 1, "",     "ends a trip at once"),
    ("Haul Wagon", "items", 1, "camp", "gives your camp 3 hours of work at once"),
]
DAILY_GIFT_RARE_CHANCE = 1 / 14

# Daily streak payout bonus: +1% per streak day up to DAILY_STREAK_FULL_DAYS, then only
# +0.25% per extra day, never more than +DAILY_STREAK_MAX_BONUS (a 365-day streak is +1.66x, not +3.65x).
# The "streak" is the number of days claimed: it never falls, a missed day costs nothing. Only the payout bonus tapers.
DAILY_STREAK_FULL_DAYS   = 100
DAILY_STREAK_SLOW_PER_DAY = 0.0025
DAILY_STREAK_MAX_BONUS   = 1.75


def get_daily_tier(level: int) -> dict:
    """Return the daily reward tier dict for the given player level."""
    result = DAILY_TIERS[0]
    for tier in DAILY_TIERS:
        if level >= tier["min_level"]:
            result = tier
    return result


# ─────────────────────────────────────────────
# COLORS
# ─────────────────────────────────────────────

COLORS = {
    "green":       discord.Color(0x2ECC71),
    "dark green":  discord.Color(0x1E8449),
    "brown":       discord.Color(0x8B4513),
    "yellow":      discord.Color(0xF4D03F),
    "dark yellow": discord.Color(0xB7950B),
    "light blue":  discord.Color(0xAED6F1),
    "lime green":  discord.Color(0x39D353),
    "dark brown":  discord.Color(0x4A2C0A),
    "orange":      discord.Color(0xE67E22),
    "purple":      discord.Color(0x8E44AD),
    "dark blue":   discord.Color(0x1A237E),
    "rainbow":     discord.Color(0xFFB9FF),
    "platinum":    discord.Color(0xE5E4E2),
    "colorless":   discord.Color(0x000000),
}

COLOR_LABELS = {
    "green":       "Green",
    "dark green":  "Dark Green",
    "brown":       "Brown",
    "yellow":      "Yellow",
    "dark yellow": "Dark Yellow",
    "light blue":  "Light Blue",
    "lime green":  "Lime Green",
    "dark brown":  "Dark Brown",
    "orange":      "Orange",
    "purple":      "Purple",
    "dark blue":   "Dark Blue",
    "rainbow":     "Pink",
    "platinum":    "Platinum",
    "colorless":   "Colorless",
}

COLOR_DESCRIPTIONS = {
    "green":       "Apply a village-inspired green tone, reflecting early life and simplicity.",
    "dark green":  "Apply a forest-green tone, inspired by deep woodland environments.",
    "brown":       "Apply an earthy brown tone, grounded in natural survival landscapes.",
    "dark brown":  "Apply a deep woods tone, reflecting dense forest and ancient timber regions.",
    "yellow":      "Apply a bright village sunlight tone, representing open fields and early progress.",
    "dark yellow": "Apply a muted forest-edge glow, inspired by aged woodlands and dusk light.",
    "light blue":  "Apply a calm tundra sky tone, reflecting cold and open environments.",
    "dark blue":   "Apply a deep oceanic abyss tone, inspired by abyssal depths and pressure zones.",
    "lime green":  "Apply a vibrant jungle energy tone, reflecting dense and thriving ecosystems.",
    "orange":      "Apply a volcanic highlands tone, inspired by heat, lava fields, and eruption zones.",
    "purple":      "Apply a cursed ruins tone, reflecting corrupted and ancient forgotten lands.",
    "rainbow":     "Apply a rare spectrum tone, inspired by chaotic rainbow biome energy.",
    "platinum":    "Apply a celestial peaks tone, representing divine elevation and endgame mastery.",
    "colorless":   "Remove biome influence and return to neutral default state.",
}


# ─────────────────────────────────────────────
# GAMBLE
# ─────────────────────────────────────────────

# Weighted wheel — mirrors real roulette (red/black common, green rare).
# ROULETTE_BET_TYPES: name -> (label, wheel_weight_pct, payout_multiplier)
ROULETTE_BET_TYPES = {
    "red":   ("🔴 Red",   47, 2),
    "black": ("⚫ Black", 47, 2),
    "green": ("🟢 Green",  6, 15),
}
ROULETTE_COLORS  = list(ROULETTE_BET_TYPES.keys())
ROULETTE_WEIGHTS = [v[1] for v in ROULETTE_BET_TYPES.values()]

RPS_CHOICES = {"rock": "✊", "paper": "🖐️", "scissors": "✌️"}
RPS_BEATS   = {"rock": "scissors", "paper": "rock", "scissors": "paper"}

# (min_bet, max_bet, win_chance_pct, win_multiplier)
# Multipliers tuned so every biome pays back ~0.92 per ◈ staked (a small,
# consistent house edge — no biome is a money printer).
SLOT_BIOME_CONFIG = {
    "village":             (        100,         10_000, 45, 2.0),
    "forest":              (        500,         50_000, 42, 2.2),
    "woods":               (      1_000,        100_000, 40, 2.3),
    "small_desert":        (      2_500,        250_000, 37, 2.5),
    "sunken_coast":        (      5_000,        500_000, 35, 2.6),
    "tundra":              (     10_000,      1_000_000, 32, 2.9),
    "jungle":              (     25_000,      2_500_000, 30, 3.1),
    "swamp":               (     50_000,      5_000_000, 28, 3.3),
    "volcanic_highlands":  (    100_000,     10_000_000, 25, 3.7),
    "cursed_ruins":        (    250_000,     25_000_000, 22, 4.2),
    "rainbow":             (    500_000,     50_000_000, 18, 5.1),
    "abyssal_depths":      (  1_000_000,    100_000_000, 15, 6.2),
    "celestial_peaks":     (  2_500_000,    250_000_000, 12, 7.7),
}


# ─────────────────────────────────────────────
# TIPS
# ─────────────────────────────────────────────

# (the tip, who can use it): "" = everyone, else a check in tips_for() in app.py. Nobody is told about what they can't do yet.
TIPS = [
    ("Join a tribe with /tribe. All members get more Luck, money and XP.", "no_tribe"),
    ("Later regions have animals that pay more.", ""),
    ("A Perfect Catch pays 3 times the money and 2 times the XP.", ""),
    ("Hire hunters in /camp. They catch animals while you are away.", "camp"),
    ("New regions open when you level up. Travel there with /world.", ""),
    ("Do you want another color next to your screens? Change it in /settings.", ""),
    ("Buy boosts in /shop for more Luck, money and XP.", ""),
    ("You need better tools to hunt in later regions.", ""),
    ("At level 1,000 you can use /prestige: you start again and stay stronger for ever.", "prestige"),
    ("Open /profile and press Records to see every animal you caught.", ""),
    ("Use /leaderboard to see the best hunters.", ""),
    ("Better tools can catch more than one animal in a hunt.", ""),
    ("Open /profile and press Hunt log to see your last hunts.", ""),
    ("Use /daily every day. It pays money, a crate and a gift you pick. Missed a day? You lose nothing.", ""),
    ("Better ammo gives more Luck, money and XP. Change it in /equip.", "ammo"),
    ("Every hunt uses ammo. Buy enough before you hunt a lot.", "ammo"),
    ("Ammo for gems gives the biggest boosts.", "ammo"),
    ("Is your ammo running out? Open /shop and choose Ammo.", "ammo"),
    ("Some ammo is best for Luck, other ammo for money or XP.", "ammo"),
    ("Invite a friend with /refer. You both get gems and a title when they start to play.", ""),
    ("Do you want Idle Hunter in your server? Use /invite.", ""),
]


# ─────────────────────────────────────────────
# COMMAND IDs
# ─────────────────────────────────────────────

COMMAND_ID = {
    "biome":        "1499948413608001698",
    "color":        "1498883355079344158",
    "daily":        "1501740931840344116",
    "equip":        "1503563684704944223",
    "gift":         "1499960573864050721",
    "help":         "1499960573864050723",
    "hunt":         "1499563402585182289",
    "id":           "1499963837401530520",
    "idle":         "1499948413608001699",
    "invite":       "1501740931840344121",
    "leaderboard":  "1500335302601084959",
    "log":          "1501740931840344117",
    "mail":         "1502518159855321138",
    "menu":         "1501740931840344115",
    "prestige":     "1500335302601084961",
    "profile":      "1499960573864050720",
    "record":       "1500335302601084960",
    "shop":         "1499960573864050719",
    "tools":        "1500335302601084958",
    "tribe":        "1499962495341953184",
    "tutorial":     "1503916432134639697",
    "verify":       "1499948413608001696",
}


# ─────────────────────────────────────────────
# BADGES
# ─────────────────────────────────────────────

# `icon` → EMOJI keys "badge_<icon>_gold" / "badge_<icon>_plat".
# `tracks` → plain-English description of the stat (shown in the /guide look-up).
# `blurb`  → a funny one-liner (shown in the /guide look-up).
BADGES = {
    "ammo_master":      {"label": "Ammo Master",         "abbr": "AM", "stat": "ammo_used",        "gold": 250_000, "plat": 1_000_000, "icon": "ammo_master",
                         "tracks": "Total ammo rounds fired while hunting",
                         "blurb": "You have personally littered the wilderness with enough shell casings to qualify as a landfill."},
    "ammo_variety":     {"label": "Ammo Variety",        "abbr": "AV", "stat": "ammo_variety",     "gold": 1,         "plat": None,      "icon": "ammo_variety",
                         "tracks": "Fire at least one round from every ammo family (arrows, bolts, bullets, tranq darts, energy cells, soul shards, cosmic rounds)",
                         "blurb": "Tried every kind of ammo at least once. Commitment issues, but make it tactical."},
    "daily_daily_g":    {"label": "Daily Daily",         "abbr": "DD", "stat": "daily_streak",     "gold": 730,       "plat": 1825,      "icon": "daily_daily",
                         "tracks": "Consecutive days claiming your daily reward",
                         "blurb": "Two straight years of pressing one button every single day. Streaks like this end marriages."},
    "legendary_hunter": {"label": "Legendary Hunter",    "abbr": "LH", "stat": "animals_caught",   "gold": 250_000, "plat": 1_000_000, "icon": "legendary_hunter",
                         "tracks": "Total animals and creatures caught",
                         "blurb": "A million kills. The local wildlife has started filing restraining orders."},
    "game_master":      {"label": "Game Master",         "abbr": "GM", "stat": "game_master",      "gold": 1,         "plat": 2,         "icon": "game_master",
                         "tracks": "Gold: every gambling badge at Gold · Platinum: every gambling badge at Platinum (Blackjack, Coinflip, Roulette, Slots, Rock-Paper-Scissors)",
                         "blurb": "Platinumed every game in the casino. The house would like a word — and its money back."},
    "bj_dealer":        {"label": "Blackjack Dealer",    "abbr": "BD", "stat": "bj_wins",          "gold": 1_000,    "plat": 10_000,   "icon": "blackjack_dealer",
                         "tracks": "Blackjack hands won",
                         "blurb": "So many blackjack wins the dealer leaves the table when you sit down."},
    "cf_tosser":        {"label": "Coinflip Tosser",     "abbr": "CT", "stat": "cf_wins",          "gold": 1_000,    "plat": 10_000,   "icon": "coinflip_tosser",
                         "tracks": "Coinflips won",
                         "blurb": "Ten thousand coin flips. That coin has seen things."},
    "rl_spinner":       {"label": "Roulette Spinner",    "abbr": "RS", "stat": "rl_wins",          "gold": 1_000,    "plat": 10_000,   "icon": "roulette_spinner",
                         "tracks": "Roulette rounds won",
                         "blurb": "You spin that wheel like rent is due. It usually is."},
    "slots_machine":    {"label": "Slots Human-Machine", "abbr": "SH", "stat": "slots_wins",       "gold": 1_000,    "plat": 10_000,   "icon": "slots_human_machine",
                         "tracks": "Slots spins won",
                         "blurb": "At this point you and the slot machine share a bank account."},
    "rps_npc":          {"label": "RPS NPC",             "abbr": "RN", "stat": "rps_wins",         "gold": 1_000,    "plat": 10_000,   "icon": "rps_npc",
                         "tracks": "Rock-Paper-Scissors rounds won",
                         "blurb": "Beat a random number generator at rock-paper-scissors ten thousand times. Somehow."},
    "lottery_winner":   {"label": "Lottery Winner",      "abbr": "LW", "stat": "lottery_wins",     "gold": 10,       "plat": 50,     "icon": "lottery_winner",
                         "tracks": "Lottery draws won",
                         "blurb": "Won the lottery more times than statistics technically permits. We're watching you."},
    "prestige_master":  {"label": "Prestige Master",     "abbr": "PM", "stat": "prestige",         "gold": 10,        "plat": 25,        "icon": "prestige_master",
                         "tracks": "Times you have prestiged",
                         "blurb": "Threw away everything you built, on purpose, dozens of times. Very healthy."},
    "xp_explosion":     {"label": "XP Explosion",        "abbr": "XE", "stat": "total_xp_earned",  "gold": 100_000,   "plat": 500_000,   "icon": "xp_explosion",
                         "tracks": "Lifetime XP earned",
                         "blurb": "Earned so much XP the number briefly became a fire hazard."},
    "events_completer": {"label": "Events Completer",    "abbr": "EC", "stat": "events_completed", "gold": 10,        "plat": 20,        "icon": "events_completer",
                         "tracks": "Global events completed",
                         "blurb": "Showed up to every event. The only one who did. Every time."},
    "leveler":          {"label": "Leveler",             "abbr": "LV", "stat": "level",            "gold": 1_000,     "plat": 3_000,    "icon": "leveler",
                         "tracks": "Your hunter level",
                         "blurb": "Level ten thousand. There is no biome left for you. There is only the grind."},
    "crate_master":     {"label": "Crate Master",        "abbr": "CM", "stat": "crates_opened",    "gold": 100,       "plat": 1_000,     "icon": "crate_master",
                         "tracks": "Hunting crates opened",
                         "blurb": "Opened a thousand crates chasing a feeling. The feeling was cardboard."},
    "myth_hunter":      {"label": "Myth Hunter",         "abbr": "MH", "stat": "myths_killed",     "gold": 25,        "plat": 250,       "icon": "myth_hunter",
                         "tracks": "Mythical creatures slain",
                         "blurb": "Put down enough cryptids that Bigfoot now hunts YOU for sport."},
    "money_maker":      {"label": "Money Maker",         "abbr": "MM", "stat": "total_money_earned", "gold": 10_000_000_000, "plat": 100_000_000_000, "icon": "money_maker",
                         "tracks": "All the money you ever earned. It stays after a prestige",
                         "blurb": "The bank asked you for a loan."},
    "master_trapper":   {"label": "Master Trapper",      "abbr": "MT", "stat": "rare_caught",      "gold": 50_000,    "plat": 100_000,   "icon": "master_trapper",
                         "tracks": "Rare or better animals caught, in Quick Hunt, Explore, Team Hunt and camp",
                         "blurb": "Rare animals are only rare because you keep catching them."},
    "loyal_voter":      {"label": "Loyal Voter",         "abbr": "VO", "stat": "votes",            "gold": 100,       "plat": 500,       "icon": "voter",
                         "tracks": "Votes claimed in /vote",
                         "blurb": "Votes more often than most countries."},
    "idea_giver":       {"label": "Idea Giver",          "abbr": "IG", "stat": "ideas_liked",      "gold": 3,         "plat": 10,        "icon": "idea_giver",
                         "tracks": "Ideas from /suggest that the team agreed with",
                         "blurb": "Half of this game is your fault."},
}
# Pictures the bot uploads itself (assets/emojis, see app.upload_own_emojis). Until Discord has them: a plain medal.
for _b in ("myth_hunter", "money_maker", "master_trapper", "voter", "idea_giver"):
    EMOJI.setdefault(f"badge_{_b}_gold", "🥇")
    EMOJI.setdefault(f"badge_{_b}_plat", "🏆")
EMOJI.update({k: EMOJI.get(k, v) for k, v in {"badge_tribe_bronze": "🥉", "badge_tribe_gold": "🥇", "badge_tribe_plat": "🏆",
                                             "badge_field_researcher": "🔎", "badge_year_2026": "🎉", "badge_playerxover9000": "👑"}.items()})

# The five gambling badges that Game Master is built from.
GAMBLING_BADGES = ("bj_dealer", "cf_tosser", "rl_spinner", "slots_machine", "rps_npc")

# Ammo families a player must fire once for the Ammo Variety badge (the Nuke is a one-off special, not required).
AMMO_VARIETY_TYPES = tuple(sorted({a["ammo_type"] for a in AMMO.values()} - {"nuke_only"}))

# ── SPECIAL BADGES — cosmetic: some handed out by admins, others earned through events and referrals ─────
# Deliberately NOT part of BADGES: the achievement checker and the "all badges
# platinum → Game Master" logic both iterate BADGES and must never see these.
# Stored on the player as data[uid]["special_badges"] = [key, ...].
SPECIAL_BADGES = {
    "special_recon": {"label": "Special Recon", "abbr": "SR", "emoji": "badge_special_recon",
                      "blurb": "Handed out by the devs for reconnaissance above and beyond."},
    "tester_badge":  {"label": "Tester",        "abbr": "TS", "emoji": "badge_tester",
                      "blurb": "Broke the game on purpose so you don't have to."},
    "bug_hunter":    {"label": "Bug Hunter",    "abbr": "BH", "emoji": "badge_bug_hunter",
                      "blurb": "Found the bugs the QA testers missed."},
    "field_researcher": {"label": "Field Researcher", "abbr": "FR", "emoji": "badge_field_researcher",
                         "blurb": "Helped to build the game: tests, bug reports and ideas."},
    "playerxover9000":  {"label": "Playerxover9000", "abbr": "9K", "emoji": "badge_playerxover9000",
                         "blurb": "One of a kind. It was made for one hunter."},
    "year_2026":        {"label": "2026 Anniversary", "abbr": "26", "emoji": "badge_year_2026",
                         "blurb": "Was here on the last day of 2026."},
    # Follows from the player's own tribe (app.tribe_badge_tier): nobody hands it out, and it goes when they leave.
    "tribe_member":     {"label": "Tribe Member", "abbr": "TRB", "emoji": "badge_tribe_bronze",
                         "tiers": ("badge_tribe_bronze", "badge_tribe_gold", "badge_tribe_plat"),
                         "blurb": "Never hunts alone."},
    # ── Event cosmetic badges (earned by playing global events, not admin-granted) ──
    "event_fox":     {"label": "Outfoxed",      "abbr": "FOX", "emoji": "badge_event_fox",
                      "blurb": "Ran the Thieving Fox down without losing the trail once."},
    "event_anchor":  {"label": "Wreck Diver",   "abbr": "WRK", "emoji": "badge_event_anchor",
                      "blurb": "Hauled salvage out of the Shipwreck Scramble."},
    "event_duck":    {"label": "Bread Winner",  "abbr": "DUK", "emoji": "badge_event_duck",
                      "blurb": "Helped settle the Great Duck Takeover."},
    # ── Referral cosmetic badges (earned by bringing hunters in, Phase 39) ──
    "recruiter":        {"label": "Recruiter",        "abbr": "RCR", "emoji": "badge_recruiter",
                         "blurb": "Brought three hunters into the world — and they stayed."},
    "master_recruiter": {"label": "Master Recruiter", "abbr": "MRC", "emoji": "badge_master_recruiter",
                         "blurb": "Twenty-five hunters owe their first shot to you."},
}

# The Hollow Star season's event badges (content in event_data.py). Unicode placeholders in the emoji
# registry — upload art named `badge_<key>` and adopt_named_emojis() switches it on at restart.
import event_data as _ED
for _bk, (_lbl, _abbr, _glyph, _blurb) in _ED.EVENT_BADGES.items():
    SPECIAL_BADGES[_bk] = {"label": _lbl, "abbr": _abbr, "emoji": f"badge_{_bk}", "blurb": _blurb}
    EMOJI.setdefault(f"badge_{_bk}", _glyph)

# The tribe badge: (name, tribe level, days in this tribe, tribe XP earned for it). One member earns at most about 275 XP a day.
TRIBE_BADGE = (("Bronze", 1, 7, 500), ("Gold", 10, 30, 5_000), ("Platinum", 20, 90, 20_000))


def badge_emoji(badge_key: str, tier: int) -> str:
    """Custom emoji for a badge tier — tier 1 = gold, 2 = platinum. '' if unset.
    Special badges have one emoji; only the tribe badge has three (1 = bronze, 2 = gold, 3 = platinum)."""
    if badge_key in SPECIAL_BADGES:
        sb = SPECIAL_BADGES[badge_key]
        names = sb.get("tiers") or (sb["emoji"],)
        return EMOJI.get(names[min(len(names), max(1, tier)) - 1], "")
    icon = BADGES.get(badge_key, {}).get("icon", badge_key)
    return EMOJI.get(f"badge_{icon}_{'plat' if tier >= 2 else 'gold'}", "")

def badge_meta(badge_key: str) -> dict:
    """The definition for a badge key from either registry ({} if unknown)."""
    return BADGES.get(badge_key) or SPECIAL_BADGES.get(badge_key, {})


# ─────────────────────────────────────────────
# ACHIEVEMENTS
#
# Canonical format: dict[str, list[tuple[int, list[tuple[str, int]]]]]
#   key  → achievement name
#   list → [(threshold, [(reward_type, reward_amount), ...]), ...]
#
# Every tier is (threshold, [(rtype, amount), ...]).
# The achievement checker in bot.py unpacks this single format only.
# The "gamble" key is intentionally an empty dict — bot.py skips it via
# the `if not isinstance(tiers, list): continue` guard.
# ─────────────────────────────────────────────

ACHIEVEMENTS: dict[str, list | dict] = {

    # ── Daily Streak ──────────────────────────────────────────────
    "daily_streak": [
        (       1,  [("money",               1_000)]),
        (      20,  [("money",              10_000)]),
        (      50,  [("money",              30_000)]),
        (      67,  [("money",              67_000)]),
        (     100,  [("money",           1_000_000), ("gems",                   40)]),
        (     183,  [("money",           5_000_000)]),
        (     365,  [("money",          10_000_000), ("gems",                  110)]),
        (     500,  [("money",         100_000_000), ("gems",                  160)]),
        (     666,  [("money",         666_666_666), ("gems",                  220)]),
        (     730,  [("money",                   0)]),   # title-only tier
        (   1_000,  [("money",       1_000_000_000)]),
        (   1_827,  [("money",      10_000_000_000), ("gems",                  350)]),
        (   2_557,  [("money",     100_000_000_000)]),
        (   3_652,  [("money",   1_000_000_000_000), ("gems",                2_500)]),
    ],

    # ── Animals Caught ────────────────────────────────────────────
    # From 20,000 on, no tier pays more than about a third of what a prestige costs by the time a player gets there.
    "animals_caught": [
        (       100, [("money",               5_000)]),
        (       250, [("money",              15_000)]),
        (       500, [("money",              60_000)]),
        (     1_000, [("gems",                   80)]),
        (     1_500, [("money",           1_000_000)]),
        (     2_000, [("money",           2_000_000)]),
        (     3_000, [("money",           5_000_000)]),
        (     5_000, [("money",          10_000_000)]),
        (     7_500, [("money",          50_000_000)]),
        (    10_000, [("money",         100_000_000)]),
        (    20_000, [("money",         300_000_000)]),
        (    35_000, [("money",         350_000_000)]),
        (    50_000, [("money",         400_000_000)]),
        (    75_000, [("money",         450_000_000)]),
        (   100_000, [("money",         550_000_000)]),
        (   300_000, [("money",       1_000_000_000)]),
        (   650_000, [("money",       1_500_000_000)]),
        ( 1_000_000, [("money",       2_000_000_000)]),
        (10_000_000, [("gems",                2_500)]),
    ],

    # ── Ammo Used ─────────────────────────────────────────────────
    "ammo_used": [
        (       100, [("money",               5_000)]),
        (       250, [("money",              25_000)]),
        (       500, [("money",              75_000)]),
        (     1_000, [("money",             500_000)]),
        (     5_000, [("money",          40_000_000)]),
        (    10_000, [("money",         100_000_000)]),
        (    50_000, [("money",         400_000_000)]),   # ammo is used as fast as animals are caught: same limit
        (   100_000, [("money",         550_000_000)]),
    ],

    # ── Buy All Tools ─────────────────────────────────────────────
    "tools_bought_all": [
        (1, [("money", 100_000_000)]),
    ],

    # ── Use All Tools ─────────────────────────────────────────────
    "tools_used_all": [
        (1, [("money", 250_000_000)]),
    ],

    # ── Crates Opened ─────────────────────────────────────────────
    "crates_opened": [
        (      1, [("money",             3_000)]),
        (     10, [("money",            30_000)]),
        (     50, [("money",           400_000)]),
        (    100, [("gems",                120)]),
        (    250, [("money",       100_000_000)]),
        (    500, [("money",       500_000_000)]),
        (  1_000, [("money",     1_000_000_000), ("gems",                300)]),
        ( 10_000, [("money",    10_000_000_000)]),
    ],

    # ── Gamble — skipped by achievement checker ───────────────────
    "gamble": {},
}


def achievement_amount(ach_key: str, rtype: str, amount: int, level: int) -> int:
    """What a step pays a player of this level. Crates can be bought from others, so the big money for opening them follows
    the level (the full amount in the last region); otherwise a new account could buy 250 cheap crates for ◈ 100M."""
    if ach_key != "crates_opened" or rtype != "money" or amount < 100_000_000:
        return amount
    share = (crate_value_scale(level) / crate_value_scale(10 ** 9)) ** 1.5
    if share >= 1:
        return amount
    paid = int(amount * share)
    step = 10 ** max(0, len(str(paid)) - 2)          # two digits and zeros: ◈ 340,000
    return paid // step * step


# ─────────────────────────────────────────────
# ACHIEVEMENT TITLES
# ─────────────────────────────────────────────

ACHIEVEMENT_TITLES: dict[str, dict[str, str]] = {

    "daily_streak": {
        "1":     "I have claimed a daily!",
        "50":    "I'm on fire!",
        "100":   "100 Days of Hunting",
        "365":   "Year-Long Hunter",
        "666":   "Satan",
        "730":   "2 years now...",
        "1827":  "5 Year Veteran",
        "2557":  "Still Going Strong... Continue!",
        "3652":  "A Decade of Hunts... Nothing is impossible for you!",
    },

    "animals_caught": {
        "500":       "HUNT",
        "1000":      "Still Hunting...",
        "5000":      "HUNT HUNT",
        "10000":     "Can't Stop (Hunting)",
        "20000":     "One More Hunt",
        "35000":     "Hunting In My Sleep",
        "50000":     "HUNT HUNT HUNT",
        "75000":     "The Animals Know My Name",
        "100000":    "Never Touch Grass",
        "300000":    "One With The Wild",
        "650000":    "Walking Legend",
        "1000000":   "Legendary Hunter",
        "10000000":  "God of Hunters",
    },

    "ammo_used": {
        "100":    "I See Shells on the Ground",
        "1000":   "This Place is Covered in Shells",
        "10000":  "Moving HQ, too much shells",
        "50000":  "Raining Brass",
        "100000": "Shells Are the New Dirt",
    },

    "tools_bought_all": {
        "1": "Ultimate Blacksmith",
    },

    "tools_used_all": {
        "1": "Tool Consumer",
    },

    "crates_opened": {
        "1":      "My First Crate",
        "10":     "Crate Curious",
        "100":    "Crate Opener",
        "500":    "Crate Fiend",
        "1000":   "Crate Addict (Legit)",
        "10000":  "The Crate Dimension",
    },
}

# ─────────────────────────────────────────────
# ANIMALS
# ─────────────────────────────────────────────

# Animals without a picture of their own borrow one in _EMOJI_FALLBACK_ART, until art with their own name is uploaded.
ANIMAL_EMOJI_ALIAS: dict[str, str] = {}

def animal_emoji(animal: str) -> str:
    # custom art (by slug/alias) wins; the row's unicode "emoji" is the fallback
    art = EMOJI.get(ANIMAL_EMOJI_ALIAS.get(animal) or _slug(animal), "")
    if art.startswith("<"):
        return art
    return ANIMAL_DATA.get(animal, {}).get("emoji", "") or ANIMAL_EMOJI

# ─────────────────────────────────────────────
# COLORS
# ─────────────────────────────────────────────

def color_display_name(color_key: str) -> str:
    if color_key.startswith("#"):
        return color_key.upper()
    return COLOR_LABELS.get(color_key, color_key.title())

# ─────────────────────────────────────────────
# AMOUNT PARSER
# ─────────────────────────────────────────────

def parse_amount(raw: str) -> int | None:
    """"5,000" / "50k" / "1.5M" / "2b" -> an exact int (None when it isn't a number). Whole numbers go through int() and
    decimals through Decimal, so nothing is rounded by a float ("1.001K" is 1001, not 1000; 9007199254740993 stays as typed)."""
    import decimal as _dec
    import re as _re
    raw = raw.strip().upper().replace("_", "").replace(" ", "").replace("◈", "")
    mult = 1
    for suffix, m in (("T", 1_000_000_000_000), ("B", 1_000_000_000), ("M", 1_000_000), ("K", 1_000)):
        if raw.endswith(suffix):
            raw, mult = raw[:-1], m
            break
    # A sign followed by groups of exactly three digits splits thousands ("5,000", "5.000", "1.234.567"); a single one followed
    # by anything else is a decimal point ("1,5K"). With a K or M behind it a dot is always the decimal point ("1.001K").
    if raw.count(",") == 1 and "." not in raw and not _re.fullmatch(r"[+-]?[1-9]\d{0,2},\d{3}", raw):
        raw = raw.replace(",", ".")
    elif "," not in raw and _re.fullmatch(r"[+-]?[1-9]\d{0,2}(\.\d{3})+", raw) and (mult == 1 or raw.count(".") > 1):
        raw = raw.replace(".", "")
    raw = raw.replace(",", "")
    try:
        body = raw[1:] if raw[:1] in "+-" else raw
        if body.isascii() and body.isdigit():
            return int(raw) * mult
        with _dec.localcontext() as ctx:
            ctx.prec = 80
            val = _dec.Decimal(raw)
            if not val.is_finite():                                   # "inf", "nan"
                return None
            out = int(val * mult)
            if out != val * mult:                                     # "1.5" of something: ask again instead of cutting it off
                return None
    except (ValueError, ArithmeticError):                             # "1e999", junk
        return None
    return out if abs(out) < 10 ** 40 else None


# ─────────────────────────────────────────────
# VERIFY HELPERS
# ─────────────────────────────────────────────

def generate_verify_code() -> str:
    """4-character check code from a cryptographic source (not the predictable PRNG), without the look-alike
    characters that cause honest mistakes (0/O, 1/l/I)."""
    import secrets as _secrets
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789"
    return "".join(_secrets.choice(alphabet) for _ in range(4))

def init_verify(_: str):
    return {"needed": False, "time": 250, "code": generate_verify_code()}


# ─────────────────────────────────────────────
# QUESTS
# ─────────────────────────────────────────────
 
# How many quests drop per daily reset
QUESTS_PER_DAY = 3
 
# Hard cap on stored quests (5 pages × 3 quests each)
QUESTS_MAX     = 15
 
# Quest difficulty tiers — controls target counts and XP rewards.
# scale_level: player level used to pick a tier.
QUEST_TIERS = [
    {"name": "Easy",   "min_level":    1, "count_mult": 1.0, "xp_mult": 1.0,  "color": 0x2ECC71},
    {"name": "Medium", "min_level":   50, "count_mult": 2.5, "xp_mult": 2.0,  "color": 0x3498DB},
    {"name": "Hard",   "min_level":  200, "count_mult": 6.0, "xp_mult": 4.0,  "color": 0x9B59B6},
    {"name": "Expert", "min_level":  500, "count_mult": 15.0, "xp_mult": 8.0, "color": 0xF39C12},
    {"name": "Legend", "min_level": 1000, "count_mult": 35.0, "xp_mult": 18.0,"color": 0xE74C3C},
]
 
 
def get_quest_tier(level: int) -> dict:
    """Return the difficulty tier dict for a given player level."""
    result = QUEST_TIERS[0]
    for t in QUEST_TIERS:
        if level >= t["min_level"]:
            result = t
    return result
 
 
# Quest type templates.
# Each entry defines how to generate one quest.
#
# Fields:
#   id          – unique snake_case key
#   description – f-string template (substitutions applied in generate_quest)
#   icon        – emoji shown in the UI
#   stat        – what field in user data or context tracks progress
#   base_count  – target at tier multiplier 1.0 (scaled by tier count_mult)
#   base_xp     – XP reward at tier multiplier 1.0 (scaled by tier xp_mult)
#   max_count   – optional hard ceiling on the tier-scaled count. Without this,
#                 a single global count_mult (1x -> 35x across tiers) turns a
#                 10-hunt quest into 350 hunts at Legend, or a "catch one
#                 specific animal" quest into 175 attempts at pure RNG. Each
#                 repeated-action template gets its own ceiling instead so
#                 high tiers stay completable in a session — the bigger XP
#                 payoff (xp_mult still climbs to 18x) is what makes a
#                 high-tier quest better, not a bigger grind. Pure currency/XP
#                 thresholds (earn_money, earn_xp) have no cap: those scale
#                 with the player's actual power level, not click-count.
#   requires    – optional dict with extra constraints
#                   "biome": specific biome key
#                   "rarity": animal rarity
#                   "tool_tier_min": minimum tool tier required
#                   "animal": specific animal name
#                   "crate_tier": specific crate name
#
QUEST_TEMPLATES = [
    # ── Hunting ───────────────────────────────
    {
        "id":          "hunt_any",
        "description": "Go on **{count}** hunts.",
        "icon":        emoji('bow'),
        "stat":        "hunts_done",
        "base_count":  10,
        "base_xp":     400,
        "base_money":  5_000,
        "max_count":   60,
    },
    {
        "id":          "hunt_biome",
        "description": "Hunt **{count}** times in the **{biome_name}** biome.",
        "icon":        emoji('earth'),
        "stat":        "hunts_in_biome",
        "base_count":  8,
        "base_xp":     550,
        "base_money":  6_000,
        "max_count":   48,
        "requires":    {"biome": True},   # True = pick a random biome at gen time
    },
    {
        "id":          "catch_any",
        "description": "Catch **{count}** animals (any kind).",
        "icon":        emoji('bow'),
        "stat":        "animals_caught",
        "base_count":  15,
        "base_xp":     500,
        "base_money":  6_000,
        "max_count":   90,
    },
    {
        "id":          "catch_quick",
        "description": "Catch **{count}** animals with **Quick Hunt**.",
        "icon":        emoji('bow'),
        "stat":        "animals_caught",
        "base_count":  15,
        "base_xp":     500,
        "base_money":  6_000,
        "max_count":   90,
        "requires":    {"mode": "quick"},
    },
    {
        "id":          "catch_explore",
        "description": "Catch **{count}** animals in **Explore**.",
        "icon":        emoji('earth'),
        "stat":        "animals_caught",
        "base_count":  8,                # Explore catches take more steps: a smaller target, the same kind of reward
        "base_xp":     550,
        "base_money":  7_000,
        "max_count":   40,
        "requires":    {"mode": "explore"},
    },
    {
        "id":          "catch_specific",
        "description": "Catch **{count}** **{animal}**.",
        "icon":        emoji('target'),
        "stat":        "animal_caught_specific",
        "base_count":  5,
        "base_xp":     700,
        "base_money":  8_000,
        "max_count":   15,   # a single named species is narrow RNG — 35x would be ~175
        "requires":    {"animal": True},   # True = pick a random animal at gen time
    },
    {
        "id":          "catch_rarity",
        "description": "Catch **{count}** animals of **{rarity}** rarity or higher.",
        "icon":        emoji('luck'),
        "stat":        "rarity_caught",
        "base_count":  8,
        "base_xp":     800,
        "base_money":  10_000,
        "bonus_gems":  2, "bonus_chance": 0.3,   # rare+ catches deserve a shot at gems
        "bonus_item":  "Scent Lure",             # same roll — a bonus item, not a separate one
        "max_count":   20,   # rare+ catches are inherently scarce
        "requires":    {"rarity": True},
    },
    {
        "id":          "perfect_catch",
        "description": "Get **{count}** Perfect Catches (they pay 3 times more).",
        "icon":        emoji('sparkles'),
        "stat":        "perfect_catches",
        "base_count":  3,
        "base_xp":     900,
        "base_money":  12_000,
        "bonus_gems":  3, "bonus_chance": 0.4,   # already a low-probability bonus catch
        "max_count":   8,
    },
    # ── Tools ─────────────────────────────────
    {
        "id":          "use_tool_tier",
        "description": "Hunt **{count}** times with a tool of Power **{tier}** or more.",
        "icon":        emoji('equipment'),
        "stat":        "tool_tier_hunts",
        "base_count":  10,
        "base_xp":     600,
        "base_money":  7_000,
        "max_count":   60,
        "requires":    {"tool_tier_min": True},
    },
    {
        "id":          "use_ammo",
        "description": "Use **{count}** ammo rounds while hunting.",
        "icon":        emoji('target'),
        "stat":        "ammo_used_quest",
        "base_count":  20,
        "base_xp":     500,
        "base_money":  6_000,
        "max_count":   120,
    },
    # ── Crates ────────────────────────────────
    {
        "id":          "open_crate_any",
        "description": "Open **{count}** crates (any kind).",
        "icon":        emoji('crate_sample'),
        "stat":        "crates_opened_quest",
        "base_count":  3,
        "base_xp":     1200,
        "base_money":  15_000,
        "max_count":   6,     # crates can't be hunted faster at a high level
    },
    {
        "id":          "open_crate_tier",
        "description": "Open **{count}** **{crate_tier}**.",
        "icon":        emoji('crate_sample'),
        "stat":        "crate_tier_opened",
        "base_count":  2,
        "base_xp":     1500,
        "base_money":  18_000,
        "bonus_crate": "Rare Crate", "bonus_chance": 0.5,
        "max_count":   3,    # a SPECIFIC tier (e.g. Legendary Crate) is scarcer than "any"
        "requires":    {"crate_tier": True},
    },
    {
        "id":          "drop_crate",
        "description": "Find **{count}** shard/crate drop(s) while hunting.",
        "icon":        emoji('gift'),
        "stat":        "crate_drops_earned",
        "base_count":  4,
        "base_xp":     1000,
        "base_money":  12_000,
        "max_count":   24,
    },
    # ── Economy ───────────────────────────────
    {
        "id":          "earn_money",
        "description": "Earn **◈ {money_fmt}** from selling animals.",
        "icon":        emoji('money_bag'),
        "stat":        "money_earned_quest",
        "base_count":  100_000,   # fallback only; the real target is money_catches x crate_value_scale
        "money_catches": 90,
        "base_xp":     600,
        "base_money":  8_000,
        # No max_count: a currency threshold scales with the player's actual
        # earning power at that tier, unlike a repeated-action count.
    },
    {
        "id":          "sell_animals",
        "description": "Sell **{count}** animals from your inventory.",
        "icon":        emoji('shop'),
        "stat":        "animals_sold_quest",
        "base_count":  30,
        "base_xp":     450,
        "base_money":  5_000,
        "max_count":   120,
    },
    # ── XP / Level ────────────────────────────
    {
        "id":          "earn_xp",
        "description": "Earn **{xp_fmt} XP** from any activity.",
        "icon":        emoji('xp'),
        "stat":        "xp_earned_quest",
        "base_count":  5_000,
        "base_xp":     700,
        "base_money":  7_000,
        # No max_count — see earn_money.
    },
    {
        "id":          "level_up",
        "description": "Level up **{count}** time(s).",
        "icon":        emoji('level_up'),
        "stat":        "levels_gained_quest",
        "base_count":  1,
        "base_xp":     1000,
        "base_money":  10_000,
        "max_count":   3,    # the XP curve makes each level cost far more at high tiers
    },
    # ── Daily / Streak ────────────────────────
    {
        "id":          "claim_daily",
        "description": "Claim your daily reward **{count}** time(s).",
        "icon":        emoji('daily'),
        "stat":        "dailies_claimed_quest",
        "base_count":  1,
        "base_xp":     500,
        "base_money":  5_000,
        "max_count":   1,    # one daily reward a day - a "daily" quest can't span several days
    },
    # ── Idle ──────────────────────────────────
    {
        "id":          "collect_idle",
        "description": "Collect animals from your camp **{count}** time(s).",
        "icon":        emoji('idle_camp'),
        "stat":        "idle_collections_quest",
        "base_count":  3,
        "base_xp":     400,
        "base_money":  5_000,
        "max_count":   18,
    },
    # ── Meta quests ───────────────────────────
    {
        "id":          "complete_quests",
        "description": "Complete **{count}** other quest(s) today.",
        "icon":        emoji('list'),
        "stat":        "quests_completed_today",
        "base_count":  2,
        "base_xp":     1500,
        "base_money":  20_000,
        "bonus_gems":  5, "bonus_chance": 1.0,   # the capstone quest — always pays gems
        "max_count":   2,    # it is one of QUESTS_PER_DAY=3 itself, so only 2 "other" quests exist to claim
    },
]

# ─────────────────────────────────────────────
# WEEKLY QUESTS  ·  same engine as dailies (generate_quest), bigger targets,
# a 7-day window, and rewards that lean harder into gems/crates so the
# weekly panel feels like the "big" payout, not just a scaled-up daily.
# `maintain_streak` (claim /daily 5 times) lives here, not in the daily pool: it takes several days.
# ─────────────────────────────────────────────
QUESTS_PER_WEEK = 2
WEEKLY_QUESTS_MAX = 6   # 3 weeks' worth before rolls stop piling up unclaimed

# Lifetime "daily quests claimed" milestones — a cumulative track alongside
# the daily/weekly queues, since a single completion count that never resets
# is the one shape a per-day or per-week reward can't cover: something that
# rewards long-term grinding at quests specifically. (threshold, gem_reward).
DAILY_QUEST_MILESTONES = [
    (10,  50),
    (20,  100),
    (40,  250),
    (75,  500),
    (150, 1000),
    (300, 2000),
    (500, 4000),
]   # legacy lifetime track — no longer paid out (replaced by the weekly goal below)

# Weekly daily-quest goal: claim DAILY_QUEST_WEEKLY_TARGET daily quests inside a
# rolling 7-day window and get DAILY_QUEST_WEEKLY_GEMS gems, once per window.
DAILY_QUEST_WEEKLY_TARGET = 14   # ~2 a day out of the 21 that drop - reachable without claiming every one
DAILY_QUEST_WEEKLY_GEMS   = 50
WEEKLY_QUEST_TEMPLATES = [
    {
        "id":          "maintain_streak",
        "description": "Claim your daily reward **{count}** times.",
        "icon":        emoji('fire'),
        "stat":        "dailies_claimed_quest",
        "base_count":  5,
        "base_xp":     3000,
        "base_money":  30_000,
        "bonus_gems":  4, "bonus_chance": 0.6,
        "max_count":   5,    # two days of the week may be missed
    },
    {
        "id":          "weekly_hunts",
        "description": "Go on **{count}** hunts this week.",
        "icon":        emoji('bow'),
        "stat":        "hunts_done",
        "base_count":  120,
        "base_xp":     4000,
        "base_money":  40_000,
        "bonus_gems":  4, "bonus_chance": 0.5,
        "max_count":   300,
    },
    {
        "id":          "weekly_money",
        "description": "Earn **◈ {money_fmt}** from selling animals this week.",
        "icon":        emoji('money_bag'),
        "stat":        "money_earned_quest",
        "base_count":  1_000_000,
        "money_catches": 600,
        "base_xp":     3500,
        "base_money":  35_000,
        "bonus_gems":  5, "bonus_chance": 0.5,
        # No max_count — see earn_money's daily equivalent.
    },
    {
        "id":          "weekly_crates",
        "description": "Open **{count}** crates (any kind) this week.",
        "icon":        emoji('crate_sample'),
        "stat":        "crates_opened_quest",
        "base_count":  15,
        "base_xp":     4500,
        "base_money":  45_000,
        "bonus_crate": "Epic Crate", "bonus_chance": 0.5,
        "max_count":   25,
    },
]
 
# Rarity ladder used for rarity-based quest generation
_QUEST_RARITY_POOL = ["uncommon", "rare", "epic", "legendary"]
 
 
# base_money / QUEST_MONEY_DIVISOR = how many catches of the player's best biome a quest pays
# (hunt_any: 5,000 / 2,000 = 2.5 catches for 10 hunts).
QUEST_MONEY_DIVISOR = 2000

# Daily quests: a full day of them (QUESTS_PER_DAY) pays about 5 minutes of the player's own Quick Hunt income, fixed when
# the quest is made. (6 here because the income estimate leaves ammo out, and the clamp below trims a little.)
# base_money still says which quests pay more than others, within these limits.
QUEST_DAY_INCOME_MIN = 6
QUEST_WEIGHT_RANGE   = (0.6, 1.6)
_QUEST_BASE_MONEY_AVG = sum(t.get("base_money", 0) for t in QUEST_TEMPLATES) / len(QUEST_TEMPLATES)


def daily_quest_money(template_id: str, income_per_min: float) -> int:
    """◈ one daily quest pays a player who earns `income_per_min` by hunting."""
    base = next((t.get("base_money", 0) for t in QUEST_TEMPLATES if t["id"] == template_id), 0)
    if base <= 0:
        return 0
    lo, hi = QUEST_WEIGHT_RANGE
    return _round_nice(income_per_min * QUEST_DAY_INCOME_MIN / QUESTS_PER_DAY * max(lo, min(hi, base / _QUEST_BASE_MONEY_AVG)))


# Each weekly quest pays this many minutes of the player's own Quick Hunt income, fixed when the quest is made.
WEEKLY_QUEST_INCOME_MIN = 10


def weekly_quest_money(income_per_min: float) -> int:
    return _round_nice(income_per_min * WEEKLY_QUEST_INCOME_MIN)


# A rare+ crate tier is only quested if at least this % of drops at the player's best biome are it
# (Common/Uncommon are always fair game).
_QUEST_CRATE_MIN_WEIGHT = 15
_QUEST_CRATE_MIN_WEIGHT_LEGENDARY = 10


_QUEST_RARITY_COUNT_FACTOR = {"rare": 0.75, "epic": 0.5, "legendary": 0.25}


def _round_nice(n: float) -> int:
    """Round to 2 significant figures so generated targets read cleanly."""
    n = int(n)
    if n < 100:
        return max(1, n)
    mag = 10 ** (len(str(n)) - 2)
    return max(1, round(n / mag) * mag)


def _quest_reachable_biomes(level: int, tool_tier: int | None) -> list[str]:
    """Biomes the player can hunt right now: level gate plus, when known, the tool-tier gate."""
    out = [k for k, lvl in BIOME_LEVELS
           if lvl <= max(level, 1) and (tool_tier is None or BIOME_TOOL_TIER.get(k, 1) <= tool_tier)]
    return out or [BIOME_LEVELS[0][0]]


def _quest_rarity_options(level: int, tool_tier: int | None) -> list[str]:
    """Rarities (uncommon+) that exist in a reachable biome, so a Level 1 player is never
    asked for Epics that Village doesn't contain."""
    have = {ANIMAL_DATA[a].get("rarity") for k in _quest_reachable_biomes(level, tool_tier)
            for a in BIOME_ANIMALS.get(k, []) if a in ANIMAL_DATA}
    return [r for r in _QUEST_RARITY_POOL if r in have] or ["uncommon"]


def _quest_crate_options(level: int, tool_tier: int | None) -> list[str]:
    """Crate tiers the player can realistically be dropping, from the best reachable biome."""
    best = _quest_reachable_biomes(level, tool_tier)[-1]
    w = CRATE_TIER_WEIGHTS[_crate_tier_for_biome(best)]
    opts = [f"{r.title()} Crate" for r in ("common", "uncommon", "rare", "epic", "legendary")
            if r in ("common", "uncommon") or w.get(r, 0) >= (_QUEST_CRATE_MIN_WEIGHT_LEGENDARY if r == "legendary"
                                                              else _QUEST_CRATE_MIN_WEIGHT)]
    return opts or ["Common Crate"]


def generate_quest(quest_id_or_template: dict, level: int, seed: int | None = None,
                   tool_tier: int | None = None) -> dict:
    """
    Build a single quest dict from a template + player level.
 
    Returns:
        {
            "id":          str,          # unique instance id (template_id + seed)
            "template":    str,          # template id
            "description": str,          # rendered description string
            "icon":        str,          # emoji
            "stat":        str,          # which stat key to track progress on
            "target":      int,          # how much is needed
            "progress":    int,          # always starts at 0
            "xp_reward":   int,          # XP given on completion
            "completed":   bool,         # False until claimed
            "claimed":     bool,         # True once XP has been granted
            "created_date":str,          # ISO date string
            "requires":    dict,         # snapshot of resolved requires (for tracking)
        }
    """
    import random as _r
    rng = _r.Random(seed) if seed is not None else _r
 
    t     = quest_id_or_template
    tier  = get_quest_tier(level)
 
    # Resolve target count and XP, scaled by difficulty tier
    raw_count = int(t["base_count"] * tier["count_mult"])
    xp_reward = int(t["base_xp"]    * tier["xp_mult"])

    # Money scales continuously with the player's own level on top of the
    # tier step, not just the 5-rung tier ladder — a level 49 hitting the
    # ceiling of the Easy bracket got the exact same payout as a level 2
    # before this, which felt stale. +2% per level, so it's a real curve
    # across a whole tier band instead of 5 flat plateaus.
    value_scale = crate_value_scale(level)

    # Harder templates get a shot at a gems or crate bonus on top of the
    # money/XP — rolled once at generation time (not claim time) so the
    # quest panel can show the full reward up front instead of surprising
    # the player after they've already put the work in.
    gems_reward  = 0
    crate_reward = None
    item_reward  = None
    if rng.random() < t.get("bonus_chance", 0):
        if t.get("bonus_gems"):
            gems_reward = max(1, int(t["bonus_gems"] * max(1.0, tier["xp_mult"] ** 0.5)))
        if t.get("bonus_crate"):
            crate_reward = t["bonus_crate"]
        if t.get("bonus_item"):
            item_reward = t["bonus_item"]

    # Clamp count to a reasonable minimum, and to this template's own ceiling
    # (if any) — see the "max_count" note above QUEST_TEMPLATES. XP keeps
    # scaling with the full tier multiplier either way.
    if t.get("money_catches"):
        # A sell-this-much quest is sized in catches of the player's best biome, so
        # a level-1 player isn't asked for 100k when a Village catch is worth ~170.
        raw_count = _round_nice(t["money_catches"] * value_scale)
    raw_count = max(1, raw_count)
    if "max_count" in t:
        raw_count = min(raw_count, t["max_count"])

    # Money pays a slice of what the work earns by hunting: base_money / QUEST_MONEY_DIVISOR
    # catches of the best unlocked biome, times how big the target is. Level no longer
    # inflates it on top of the biome value (that paid ~1.9M for 60 hunts at level 1000).
    work = 1.0 if t.get("money_catches") else raw_count / max(1, t["base_count"])
    money_reward = int(t.get("base_money", 0) / QUEST_MONEY_DIVISOR * value_scale * work)
 
    # Resolve 'requires' placeholders
    resolved = {}
    req = t.get("requires", {})
 
    if req.get("biome"):
        # Pick a random biome the player can reach
        reachable = [(k, 0) for k in _quest_reachable_biomes(level, tool_tier)]
        chosen_biome = rng.choice(reachable)
        resolved["biome"]      = chosen_biome[0]
        resolved["biome_name"] = BIOME_NAMES.get(chosen_biome[0], chosen_biome[0].replace("_", " ").title())
 
    if req.get("animal"):
        # Pick an animal from any unlocked biome
        all_unlocked = [a for k in _quest_reachable_biomes(level, tool_tier)
                          for a in BIOME_ANIMALS.get(k, [])]
        if level < STARTER_QUEST_LEVEL:                # a newcomer is only sent after common animals
            all_unlocked = [a for a in all_unlocked if ANIMAL_DATA[a]["rarity"] == "common"] or all_unlocked
        resolved["animal"] = rng.choice(all_unlocked) if all_unlocked else "Deer"
 
    if req.get("rarity"):
        resolved["rarity"] = rng.choice(_quest_rarity_options(level, tool_tier))
        # the higher the rarity, the fewer a hunter can reasonably land
        raw_count = max(1, int(raw_count * _QUEST_RARITY_COUNT_FACTOR.get(resolved["rarity"], 1.0)))
 
    if req.get("mode") in ("quick", "explore"):
        resolved["mode"] = req["mode"]                 # which hunting mode this quest counts (none = either)

    if req.get("tool_tier_min"):
        # Pick a random valid tier from 1 to a sensible max for the player
        max_tier = min(5, max(1, level // 100 + 1))
        if tool_tier is not None:
            max_tier = max(1, min(max_tier, tool_tier))     # never ask for a tier the player can't field
        resolved["tier"] = rng.randint(1, max_tier)
 
    if req.get("crate_tier"):
        resolved["crate_tier"] = rng.choice(_quest_crate_options(level, tool_tier))
 
    # Render description
    fmt_vars = dict(resolved)
    fmt_vars["count"]     = f"{raw_count:,}"
    fmt_vars["money_fmt"] = f"{raw_count:,}"
    fmt_vars["xp_fmt"]    = f"{raw_count:,}"
    try:
        description = t["description"].format(**fmt_vars)
    except KeyError:
        description = t["description"]
 
    from datetime import datetime, timezone
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
 
    uid = f"{t['id']}_{seed or _r.randint(0, 999999)}"
 
    return {
        "id":           uid,
        "template":     t["id"],
        "description":  description,
        "icon":         t["icon"],
        "stat":         t["stat"],
        "target":       raw_count,
        "progress":     0,
        "xp_reward":    xp_reward,
        "money_reward": money_reward,
        "gems_reward":  gems_reward,
        "crate_reward": crate_reward,
        "item_reward":  item_reward,
        "completed":    False,
        "claimed":      False,
        "created_date": today,
        "requires":     resolved,
    }
 
 
# Below this level the daily quests only ask for things a newcomer can do the same day: no crates, ammo, camp,
# rare catches or Perfect Catches. "Complete 2 other quests" can stay, because the other two can always be done.
STARTER_QUEST_LEVEL = 10
STARTER_QUEST_IDS = {"hunt_any", "hunt_biome", "catch_any", "catch_explore", "catch_specific", "sell_animals",
                     "level_up", "claim_daily", "complete_quests"}


def roll_daily_quests(level: int, existing_templates: list[str], tool_tier: int | None = None, explore: bool = True) -> list[dict]:
    """
    Generate QUESTS_PER_DAY new quest dicts, avoiding template repeats
    already in the player's active queue.
 
    existing_templates: list of template ids currently active (to avoid dups).
    """
    import random as _r, time as _t
 
    usable = [t for t in QUEST_TEMPLATES if explore or t.get("requires", {}).get("mode") != "explore"]   # no Explore quests for players with Explore off
    if level < STARTER_QUEST_LEVEL:
        usable = [t for t in usable if t["id"] in STARTER_QUEST_IDS]
    pool = [t for t in usable if t["id"] not in existing_templates]
    if len(pool) < QUESTS_PER_DAY:
        pool = list(usable)   # fallback: allow repeats if (nearly) all used
 
    chosen = _r.sample(pool, min(QUESTS_PER_DAY, len(pool)))
    seed_base = int(_t.time())
    return [generate_quest(t, level, seed=seed_base + i, tool_tier=tool_tier) for i, t in enumerate(chosen)]


def roll_weekly_quests(level: int, existing_templates: list[str], tool_tier: int | None = None) -> list[dict]:
    """Same engine as roll_daily_quests, drawing from WEEKLY_QUEST_TEMPLATES."""
    import random as _r, time as _t

    pool = [t for t in WEEKLY_QUEST_TEMPLATES if t["id"] not in existing_templates]
    if not pool:
        pool = list(WEEKLY_QUEST_TEMPLATES)

    chosen = _r.sample(pool, min(QUESTS_PER_WEEK, len(pool)))
    seed_base = int(_t.time())
    return [generate_quest(t, level, seed=seed_base + i, tool_tier=tool_tier) for i, t in enumerate(chosen)]
 


RULES = [
    ("1", "Play Fair", "Do not use any bots, scripts, autoclickers, or macros to automate gameplay. Idle Hunter is designed to be played by humans. Automation of any kind will result in a permanent ban."),
    ("2", "No Exploiting", "Exploiting bugs, glitches, or unintended game mechanics for personal gain is strictly prohibited. If you discover a bug, report it via /report. Abuse of exploits will result in account resets or bans."),
    ("3", "No Account Sharing", "Each account must belong to one person. Sharing your account or playing on someone else's account is not allowed. We are not responsible for any losses that occur from account sharing."),
    ("4", "Respect Other Players", "Harassment, threats, hate speech, or targeted abuse toward other players will not be tolerated. This includes slurs, discrimination, and any form of bullying — in DMs, tribes, or public spaces."),
    ("5", "No Spam", "Spamming commands, buttons, or messages excessively disrupts the experience for everyone. Repeated spam after a warning may result in a temporary or permanent ban."),
    ("6", "No Scamming", "Scamming other players out of money, gems, or items through deception is prohibited. All trades and gifts are final — we do not reverse transactions, so be careful who you trust."),
    ("7", "Tribe Conduct", "Tribe leaders and officers are responsible for their tribe's behavior. Do not send invites again and again, kick many members for no reason, or use a tribe name or text to insult people."),
    ("8", "No Real Money Trading", "Selling, buying, or trading in-game currency, items, or accounts for real money is strictly forbidden. Any accounts involved will be permanently banned with no appeal accepted."),
    ("9", "Use Commands Responsibly", "Commands like /suggest and /report exist to improve the game. Abusing them to spam developers or file false reports is not allowed and will result in a cooldown or ban."),
    ("10", "No Impersonation", "Do not impersonate developers, admins, or other players. Claiming to have special permissions or lying about your identity to manipulate others will result in a ban."),
    ("11", "English Only in Reports", "All reports, appeals, and suggestions must be written in English so our team can review them properly. Non-English submissions may be ignored or closed without response."),
    ("12", "Ban Appeals", "You are allowed up to 2 ban appeals. Appeals must be honest and respectful. Spamming appeals, submitting false information, or being rude to staff will result in your appeal being denied permanently."),
    ("13", "Data Accuracy", "Do not attempt to manipulate, corrupt, or inject data into your account or others. Any tampering with game data is treated as cheating and results in an immediate permanent ban."),
    ("14", "Respect the Economy", "Intentionally crashing the economy, distributing duped currency, or coordinating unfair market manipulation is not allowed and may result in economy resets and bans for all involved."),
    ("15", "Prestige Integrity", "Prestige is an endgame milestone. Attempting to prestige using exploited money or levels will result in a prestige rollback and a warning or ban."),
    ("16", "No Threats to the Service", "Any attempts to DDoS, hack, or otherwise disrupt the bot or its infrastructure will be reported to Discord and relevant authorities. This is a zero-tolerance rule."),
    ("17", "Follow Discord ToS", "All players must comply with Discord's Terms of Service at all times. Violations of Discord ToS while using Idle Hunter may result in a report to Discord and a permanent ban from the bot."),
    ("18", "No Admin Abuse", "If any admin abuses his/her position by accepting permanent bans with no accepted appeals will be also demoted and permanently banned with no accepted appeals."),
    ("19", "Developer Decisions are Final", "The development team reserves the right to ban, reset, or modify any account at any time for any reason. Decisions made by the team are final and not subject to community vote."),
    ("20", "Rules May Change", "These rules may be updated at any time. It is your responsibility to stay informed. Continued use of Idle Hunter after a rules update constitutes acceptance of the new rules."),
    ("21", "Have Fun", "Idle Hunter is meant to be enjoyed. If something feels wrong or unfair, use the proper channels to report it. We want this to be a fun, fair experience for everyone. Happy hunting! 🏹"),
]


# ═══════════════════════════════════════════════════════════════
# PLAYER HEALTH & ANIMAL COMBAT  ·  Idle Hunter V2.1
# ═══════════════════════════════════════════════════════════════
# HP is a real persistent player stat (data[uid]["health"]) — the SAME pool
# both normal dangerous-animal fights and mythic boss fights draw from and
# damage. Regeneration is computed lazily (see app.refresh_health), never a
# background loop.

PLAYER_BASE_HP        = 100
HP_REGEN_PER_MIN      = 4
CAMP_HP_REGEN_PER_MIN = 8    # idle camp active, or Rookie Rush window
KO_RECOVERY_HP        = 40   # HP you wake up with after a normal-animal KO
KO_COOLDOWN_SEC       = 300  # after a KO, dangerous animals keep their distance (plain catches) this long
COMBAT_IDLE_TIMEOUT_SEC = 600  # an unanswered fight/encounter ends (no reward, no penalty) after this long
ANIMAL_FLEE_FAIL_CHANCE = 0.30  # chance a plain 'Flee' costs a parting strike
ANIMAL_FLEE_STRIKE_MULT = 0.6   # that strike = this fraction of one normal hit (never lethal)
MYTH_FLEE_STRIKE        = (8, 14)  # HP lost on a messy (not clean) mythic escape, + biome difficulty // 2
BIOME_DANGER_HP_PER_TIER = 0.07   # dangerous animals grow this much tougher per biome tool-tier above 1
BIOME_DANGER_HP_CAP      = 2.5
BIOME_DANGER_DMG_PER_TIER = 0.03
RARE_PREDATOR_ENCOUNTER_CHANCE = 0.015  # rare animals that are genuinely aggressive/predatory
ROOKIE_KO_RECOVERY_HP = 50   # ...the first time, before rookie protection is spent

# Per-encounter behavior. `attack_chance` is the animal's odds of landing a hit
# on its turn; `flee_chance` is the odds it just bolts before any fight starts
# (rolled once, the moment it's picked as the encounter).
ANIMAL_BEHAVIORS = {
    "passive":    {"attack_chance": 0.00, "flee_chance": 0.15},
    "skittish":   {"attack_chance": 0.00, "flee_chance": 0.35},
    "defensive":  {"attack_chance": 0.20, "flee_chance": 0.05},
    "aggressive": {"attack_chance": 0.50, "flee_chance": 0.00},
    "predator":   {"attack_chance": 0.65, "flee_chance": 0.00},
}

# Rarity is the fallback signal for any animal without a hand-authored entry
# below — NOT the only signal (a legendary butterfly shouldn't maul anyone).
RARITY_DEFAULT_BEHAVIOR = {
    "common": "passive", "uncommon": "skittish", "rare": "defensive",
    "epic": "aggressive", "legendary": "predator",
}
RARITY_HP = {"common": 12, "uncommon": 22, "rare": 40, "epic": 60, "legendary": 110}
RARITY_DAMAGE = {
    "common": (0, 0), "uncommon": (1, 3), "rare": (3, 7),
    "epic": (6, 13), "legendary": (10, 20),
}
# Odds a single rolled animal of this rarity becomes THIS hunt's one
# interactive encounter (checked per-animal; only the highest-priority
# eligible one is actually used — see encounter_priority()). Common/uncommon/
# rare never fight back — normal hunting stays fast; only epic and legendary
# are rare bonus moments. Mythic isn't in this table at all — it's a fully
# separate, always-guaranteed encounter (see MYTH_ENCOUNTER_* in app.py).
RARITY_ENCOUNTER_CHANCE = {
    "common": 0.0, "uncommon": 0.0, "rare": 0.0, "epic": 0.03, "legendary": 0.12,
}
RARITY_PRIORITY   = {"common": 0, "uncommon": 5, "rare": 15, "epic": 30, "legendary": 50}
BEHAVIOR_PRIORITY = {"passive": 0, "skittish": 2, "defensive": 5, "aggressive": 15, "predator": 20}
# After an epic/legendary encounter resolves (win/lose/leave), this many
# hunts pass with encounters disabled before the roll resumes — keeps a run
# of bad luck from chaining several fights back to back. Mythic ignores this.
MIN_ENCOUNTER_HUNTS_GAP = 6
# Payout multiplier on an animal-encounter win, applied to the animal's
# normal sell value (replaces the old flat 25% "danger premium" — a real
# fight is now worth fighting for). +HEALTHY_BONUS on top if you finish the
# fight above 75% HP. XP uses its own, much smaller multiplier below — at
# 10x, a single win on a high-XP animal could out-earn a mythic kill.
ANIMAL_ENCOUNTER_REWARD_MULT   = 4.5     # was 10x: a won fight out-paid ~10 plain catches
ANIMAL_ENCOUNTER_XP_MULT       = 2.0
ANIMAL_ENCOUNTER_HEALTHY_BONUS = 0.10
# Power Attack: a harder swing that misses more often. Its real job is breaking a guard
# and interrupting a wind-up (see FIGHT_REPLIES).
POWER_ATTACK_ACCURACY     = 0.60
POWER_ATTACK_DAMAGE_MULT  = 1.4

# ── THE FIGHT LANGUAGE (mythic creatures AND dangerous animals) ──
# The creature picks its next move BEFORE you act and the panel shows it, so every round is a
# readable choice. `power` = how hard the move hits, in multiples of the creature's normal hit.
#   quick -> Defend · heavy -> Dodge · guard -> Power Attack · charge -> Power Attack (or Defend the
#   blast that follows) · open -> Attack
FIGHT_TELLS = {
    "quick":   {"icon": "⚡", "name": "Quick hit",  "power": 0.9, "best": "defend",
                "tells": ["It runs at you, low and fast.", "It moves left, then right, then jumps at you.", "It jumps at you."],
                "hint": "Press **Defend**: you block it and hit back."},
    "heavy":   {"icon": "💥", "name": "Very hard hit", "power": 1.9, "best": "dodge",
                "tells": ["It stands up very tall.", "It takes its time for one hard hit.", "It lifts itself up, high over you."],
                "hint": "Press **Dodge**. Then it can't defend itself, so attack."},
    "guard":   {"icon": "🛡️", "name": "Protecting itself",      "power": 0.6, "best": "power",
                "tells": ["It makes itself small and waits for you.", "It turns its hard back to you.", "It steps back and watches your hands."],
                "hint": "It protects itself, so Attack does little. Press **Power Attack**."},
    "charge":  {"icon": "🌀", "name": "Getting ready for a huge hit", "power": 0.0, "best": "power",
                "tells": ["It stops moving and takes a very deep breath.", "The air around it gets hot."],
                "hint": "Next round it hits very hard. **Power Attack** can stop it."},
    "unleash": {"icon": "🔥", "name": "Huge hit",    "power": 2.7, "best": "defend",
                "tells": ["Here it comes, with all its power!"],
                "hint": "You can't dodge this. Press **Defend**. After this it is tired."},
    "open":    {"icon": "🎯", "name": "It can't defend itself",     "power": 0.0, "best": "attack",
                "tells": ["It almost falls over.", "It is tired and stops for a moment."],
                "hint": "Press **Attack** now: you can't miss, and you hit much harder."},
}
FIGHT_BLUR_HINT = "Not sure? **Defend** helps against both."
# (creature's move, your action) -> what happens. Missing keys mean: no change.
#   acc   = your hit chance, + percentage points      dmg    = your damage multiplier (attack / power only)
#   taken = how much of the creature's move reaches you     counter = free hit back, share of a normal hit
#   opens = "always" / "hit": leaves it wide open next round   rest = nothing to block: catch your breath instead
FIGHT_REPLIES = {
    ("quick", "power"):    {"acc": -25, "taken": 1.2},
    ("quick", "defend"):   {"taken": 0.35, "counter": 0.6},
    ("quick", "dodge"):    {"taken": 0.65},
    ("heavy", "defend"):   {"taken": 0.55},
    ("heavy", "dodge"):    {"taken": 0.0, "opens": "always"},
    ("guard", "attack"):   {"dmg": 0.3},
    ("guard", "power"):    {"acc": 35, "taken": 0.0, "opens": "hit"},
    ("guard", "defend"):   {"taken": 0.0, "rest": True},
    ("guard", "dodge"):    {"taken": 0.0},
    ("guard", "heal"):     {"taken": 0.0},
    ("charge", "power"):   {"acc": 15, "opens": "hit"},
    ("charge", "defend"):  {"rest": True},
    ("unleash", "defend"): {"taken": 0.3, "opens": "always"},
    ("unleash", "dodge"):  {"taken": 0.65, "opens": "always"},
    ("unleash", "attack"): {"opens": "always"},
    ("unleash", "power"):  {"opens": "always"},
    ("unleash", "heal"):   {"opens": "always"},
    ("open", "attack"):    {"acc": 100, "dmg": 1.6},
    ("open", "power"):     {"dmg": 1.6},
    ("open", "defend"):    {"rest": True},
}
# How a creature likes to fight: the odds of each move. A handful of temperaments cover everything.
# `blur` = chance its next move can't be read for sure (the panel names two and it is one of them).
FIGHT_STYLES = {
    "brute":     {"label": "Strong",    "blurb": "slow, but hits very hard",         "moves": {"quick": 2, "heavy": 5, "guard": 1, "charge": 1}, "blur": 0.2},
    "swift":     {"label": "Fast",      "blurb": "hits fast and often",       "moves": {"quick": 6, "heavy": 3, "guard": 1, "charge": 0}, "blur": 0.2},
    "armoured":  {"label": "Hard skin", "blurb": "protects itself a lot",       "moves": {"quick": 2, "heavy": 3, "guard": 4, "charge": 0}, "blur": 0.2},
    "trickster": {"label": "Tricky",    "blurb": "hard to guess",                 "moves": {"quick": 4, "heavy": 4, "guard": 1, "charge": 0}, "blur": 0.45},
    "caster":    {"label": "Magic",     "blurb": "gets ready, then hits with all its power", "moves": {"quick": 3, "heavy": 2, "guard": 1, "charge": 3}, "blur": 0.15},
    "colossus":  {"label": "Colossus",  "blurb": "",  "moves": {"quick": 3, "heavy": 3, "guard": 3}},     # Saturday's shared boss
    # ordinary dangerous animals: simpler, and calmer ones pause more often
    "predator":  {"label": "Predator",  "blurb": "",  "moves": {"quick": 4, "heavy": 3, "guard": 1, "open": 1}},
    "aggressive": {"label": "Aggressive", "blurb": "", "moves": {"quick": 2, "heavy": 4, "guard": 1, "open": 2}},
    "defensive": {"label": "Defensive", "blurb": "",  "moves": {"quick": 2, "heavy": 0, "guard": 4, "open": 3}},
    "timid":     {"label": "Timid",     "blurb": "",  "moves": {"guard": 2, "open": 3}},
}
CREATURE_FIGHT_STYLE = {
    "Bigfoot": "brute", "Bogeyman": "trickster", "Black Dog": "swift", "Grindylow": "swift",
    "Loch Ness Monster": "armoured", "Kelpie": "trickster", "Troll": "brute", "Garm": "swift",
    "Ammut": "armoured", "Roc": "swift", "Sea Serpent of Cape Ann": "armoured", "Kraken": "caster",
    "Vampires": "trickster", "Werewolf": "swift", "Manticore": "caster", "Nue": "trickster",
    "Bunyip": "brute", "Yowie": "brute", "Chimera": "caster", "Cockatrice": "caster",
    "Minotaur": "brute", "Hydra": "armoured", "Cerberus": "swift", "Gorgon": "caster", "Harpies": "swift",
    "Scylla": "brute", "Sirens": "caster", "Yeti": "brute", "Dragon": "caster", "Phoenix": "caster",
    "Griffin": "swift", "Hippogriff": "swift", "Zombie": "armoured", "Chupacabra": "swift",
}
# Below this share of its HP a mythic is cornered: it hits harder, stops hiding, and overreaches.
FIGHT_CORNERED_BELOW  = 0.50
FIGHT_CORNERED_DMG    = 1.25
FIGHT_CORNERED_OPENS  = 0.30     # chance one of its attacks leaves it open while cornered
FIGHT_CORNERED_BLUR   = 0.12     # and it gets a little harder to read
FIGHT_RHYTHM_MULT     = 0.3      # do the same thing twice running and it avoids the moves that suits
FIGHT_HINTS_UNTIL     = 2        # the panel names the best answer to a move until you've got it right this often


def fight_next_tell(style: str, prev: list, actions: list, cornered: bool = False, blur: float = 0.0) -> dict:
    """The creature's next move: {"m": move} or, when it can't be read, {"m": move, "alt": other}.
    `prev` = its recent moves, `actions` = your recent actions (newest last)."""
    spec = FIGHT_STYLES.get(style, FIGHT_STYLES["brute"])
    w = dict(spec["moves"])
    if cornered:
        w["heavy"] = w.get("heavy", 0) + w.pop("guard", 0)
    if len(prev) >= 2 and prev[-1] == prev[-2] and len(w) > 1:
        w.pop(prev[-1], None)                                   # never the same move three times running
    if len(actions) >= 2 and actions[-1] == actions[-2]:
        for m in w:
            if FIGHT_TELLS[m]["best"] == actions[-1]:
                w[m] *= FIGHT_RHYTHM_MULT
    pool = {m: v for m, v in w.items() if v > 0} or {"heavy": 1}
    m = random.choices(list(pool), list(pool.values()))[0]
    out = {"m": m}
    if m in ("quick", "heavy") and "quick" in pool and "heavy" in pool and random.random() < spec.get("blur", 0) + blur:
        out["alt"] = "heavy" if m == "quick" else "quick"
    return out

# Hand-authored overrides for animals that should feel distinctly themselves.
# Anything not listed here derives hp/damage/behavior from its rarity via
# animal_combat_stats() below.
ANIMAL_COMBAT = {
    # Pacific Northwest (village) — where onboarding happens
    "Western Coyote":    {"behavior": "defensive",  "hp": 40, "damage": (4, 9)},
    "Red Fox":           {"behavior": "skittish",   "hp": 25, "damage": (2, 5)},
    "Striped Skunk":     {"behavior": "defensive",  "hp": 20, "damage": (2, 6)},
    "Common Raccoon":    {"behavior": "defensive",  "hp": 22, "damage": (2, 6)},
    # The British Isles / Scandinavia (forest / woods)
    "British Grey Wolf": {"behavior": "predator",   "hp": 70, "damage": (8, 16)},
    "Eurasian Lynx":     {"behavior": "predator",   "hp": 65, "damage": (9, 17)},
    "Eurasian Boar":     {"behavior": "aggressive", "hp": 55, "damage": (6, 13)},
    "Eurasian Badger":   {"behavior": "defensive",  "hp": 30, "damage": (3, 8)},
}


def animal_combat_stats(animal: str, biome: str | None = None) -> dict:
    """Resolved combat profile for one animal — override first, rarity fallback.
    With a `biome`, HP and damage scale up with that region's difficulty so a
    top-tier tool can't one-shot every legendary in the game."""
    ov = ANIMAL_COMBAT.get(animal, {})
    rarity = ANIMAL_DATA.get(animal, {}).get("rarity", "common")
    behavior = ov.get("behavior") or RARITY_DEFAULT_BEHAVIOR.get(rarity, "passive")
    hp  = ov.get("hp")  or RARITY_HP.get(rarity, 12)
    dmg = ov.get("damage") or RARITY_DAMAGE.get(rarity, (0, 0))
    beh = ANIMAL_BEHAVIORS.get(behavior, ANIMAL_BEHAVIORS["passive"])
    if biome:
        tier = max(1, BIOME_TOOL_TIER.get(biome, 1))
        hp = hp * min(BIOME_DANGER_HP_CAP, 1 + BIOME_DANGER_HP_PER_TIER * (tier - 1))
        dmg = tuple(max(0, round(x * (1 + BIOME_DANGER_DMG_PER_TIER * (tier - 1)))) for x in dmg)
    return {
        "behavior": behavior, "hp": int(hp), "damage": tuple(dmg), "rarity": rarity,
        "attack_chance": beh["attack_chance"], "flee_chance": beh["flee_chance"],
    }


def animal_encounter_chance(animal: str) -> float:
    rarity = ANIMAL_DATA.get(animal, {}).get("rarity", "common")
    chance = RARITY_ENCOUNTER_CHANCE.get(rarity, 0.0)
    if chance <= 0 and rarity == "rare" and animal_combat_stats(animal)["behavior"] in ("aggressive", "predator"):
        return RARE_PREDATOR_ENCOUNTER_CHANCE      # e.g. a hand-authored wolf or lynx
    return chance


def encounter_priority(animal: str) -> int:
    """Which rolled animal becomes THE encounter when more than one qualifies."""
    st = animal_combat_stats(animal)
    return RARITY_PRIORITY.get(st["rarity"], 0) + BEHAVIOR_PRIORITY.get(st["behavior"], 0)


# ── Weapon combat damage — derives from tool tier, a few weapons overridden ──
TOOL_COMBAT_OVERRIDES = {
    "Shotgun":       {"damage_mult": 1.35, "accuracy": 0.75},
    "Sniper Rifle":  {"damage_mult": 1.50, "accuracy": 0.95},
    "Hunting Knife": {"damage_mult": 0.85, "accuracy": 0.95},
}
TOOL_COMBAT_BASE_ACCURACY  = 0.85
TOOL_COMBAT_MAX_TIER       = 20   # clamp so an outlier tier (e.g. 100) stays sane


def tool_combat_damage(tool_name: str, roles: bool = True) -> tuple[int, int]:
    tier = min(TOOLS.get(tool_name, {}).get("tier", 1), TOOL_COMBAT_MAX_TIER)
    lo, hi = 5 + tier * 4, 10 + tier * 6
    mult = TOOL_COMBAT_OVERRIDES.get(tool_name, {}).get("damage_mult", 1.0)
    if roles:                                        # quiet / capture tools hit lighter, power tools harder
        mult *= tool_role_info(tool_name)["dmg"]
    return max(1, int(lo * mult)), max(1, int(hi * mult))


def tool_combat_accuracy(tool_name: str) -> float:
    return TOOL_COMBAT_OVERRIDES.get(tool_name, {}).get("accuracy", TOOL_COMBAT_BASE_ACCURACY)


# ── Explore Mode weapon shapes ────────────────────────────────
# Every tool has a SHAPE. The player just presses Fire: the game aims the shape at the chosen target by itself and the
# map lights up the tiles it will hit. Offsets are (dx, dy) from the hunter, y grows downward. The map window is 7x7,
# so nothing reaches further than 3 tiles.
#   single(r)      one animal within r tiles (square range: diagonals count)
#   arc            a quick sweep: the target plus the animals next to the hunter on either side of it (r=1)
#   line(n)        a straight thrust n tiles long in one of the 8 directions; the target must stand on the line
#   cone(n, wide)  a wedge n tiles long toward the target (wide = ±60 degrees instead of ±45)
#   burst(r2)      a circle round the TARGET: every tile with dx²+dy² <= r2 from it
#   self(r2)       a circle round the HUNTER: catches what is near you, no aiming at all
TOOL_SHAPES = {
    "Bare Hands":      ("single", 1),
    "Hunting Knife":   ("arc",),
    "Spear":           ("line", 2),
    "Slingshot":       ("single", 2),
    "Shortbow":        ("single", 2),
    "Longbow":         ("single", 3),
    "Crossbow":        ("single", 3),
    "Musket":          ("single", 3),
    "Hunting Rifle":   ("single", 3),
    "Sniper Rifle":    ("single", 3),
    "Tranq Gun":       ("single", 3),
    "Shotgun":         ("cone", 2, False),
    "Plasma Caster":   ("burst", 3, 1),
    "Gravity Trap":    ("self", 5),
    "Soul Snare":      ("burst", 2, 2),
    "Mythic Net":      ("burst", 2, 4),
    "Void Bow":        ("line", 3),
    "Celestial Lance": ("line", 3),
    "Dragon Cannon":   ("cone", 3, True),
    "Cosmic RPG":      ("burst", 3, 4),
    "Nuke Launcher":   ("burst", 3, 8),
}
TOOL_SHAPE_DEFAULT = ("single", 3)
TOOL_RANGE_MAX = 3
# Shape weapons that would otherwise only ever catch one animal (a 1-catch tool) may take up to this many, so an arc,
# a thrust or a net visibly does something. Every other tool is held to its normal multi-catch allowance.
EXPLORE_SHAPE_MIN_CAP = 2
SHAPE_NAMES = {"single": "Single shot", "arc": "Sweep", "line": "Thrust line", "cone": "Cone",
               "burst": "Burst circle", "self": "Circle round you"}
_DIR8 = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]     # clockwise, y down


def tool_shape(tool_name: str) -> tuple:
    return TOOL_SHAPES.get(tool_name, TOOL_SHAPE_DEFAULT)


def _dir_index(dx: int, dy: int) -> int:
    """Which of the 8 directions points most nearly toward (dx, dy)."""
    import math as _m
    return round(_m.atan2(dy, dx) / (_m.pi / 4)) % 8


def shape_reach(tool_name: str) -> frozenset:
    """Every tile (relative to the hunter) where an animal can stand and be aimed at with this tool."""
    sh = tool_shape(tool_name)
    k = sh[0]
    if k == "single":
        r = sh[1]
        return frozenset((x, y) for x in range(-r, r + 1) for y in range(-r, r + 1) if (x, y) != (0, 0))
    if k == "arc":
        return frozenset((x, y) for x in (-1, 0, 1) for y in (-1, 0, 1) if (x, y) != (0, 0))
    if k == "line":
        return frozenset((ux * i, uy * i) for ux, uy in _DIR8 for i in range(1, sh[1] + 1))
    if k == "cone":
        n = sh[1]
        return frozenset((x, y) for x in range(-n, n + 1) for y in range(-n, n + 1) if (x, y) != (0, 0))
    if k == "burst":
        r = sh[1]
        return frozenset((x, y) for x in range(-r, r + 1) for y in range(-r, r + 1) if (x, y) != (0, 0))
    # self: you do not aim, anything inside the circle is caught
    r2 = sh[1]
    return frozenset((x, y) for x in range(-3, 4) for y in range(-3, 4) if (x, y) != (0, 0) and x * x + y * y <= r2)


def shape_hits(tool_name: str, tx: int, ty: int) -> frozenset:
    """The tiles (relative to the hunter) a shot aimed at the animal on (tx, ty) covers. The target tile is always in it."""
    sh = tool_shape(tool_name)
    k = sh[0]
    if k == "single":
        return frozenset({(tx, ty)})
    ux, uy = _DIR8[_dir_index(tx, ty)]
    if k == "arc":
        i = _dir_index(tx, ty)
        return frozenset(_DIR8[(i + j) % 8] for j in (-1, 0, 1))
    if k == "line":
        return frozenset((ux * i, uy * i) for i in range(1, sh[1] + 1))
    if k == "cone":
        n, wide = sh[1], sh[2]
        out = set()
        for x in range(-n, n + 1):
            for y in range(-n, n + 1):
                if (x, y) == (0, 0):
                    continue
                dot = x * ux + y * uy
                if dot <= 0:
                    continue
                t2, d2 = x * x + y * y, ux * ux + uy * uy
                # cos(angle) >= cos(45) is dot²*2 >= t2*d2 ; cos(60) is dot²*4 >= t2*d2 (all integers: no rounding)
                if dot * dot * (4 if wide else 2) >= t2 * d2:
                    out.add((x, y))
        return frozenset(out)
    if k == "burst":
        r2 = sh[2]
        return frozenset((tx + x, ty + y) for x in range(-3, 4) for y in range(-3, 4) if x * x + y * y <= r2)
    return shape_reach(tool_name)                                  # self: the whole circle at once


def shape_blurb(tool_name: str) -> str:
    """One plain sentence for the Info sheet."""
    k = tool_shape(tool_name)[0]
    return {
        "single": "A single shot at one animal.",
        "arc": "A quick sweep: the target and the animals beside it, right next to you.",
        "line": "A straight thrust along a line - the target has to stand on it, and everything on the line is hit.",
        "cone": "A wedge in front of you: animals grouped behind the target are hit too.",
        "burst": "A burst on the target that also catches animals standing close to it.",
        "self": "A circle round you: it catches the animals near you by itself - no aiming.",
    }[k]


def tool_range(tool_name: str) -> int:
    """How far (in tiles) the tool reaches at most."""
    return max(max(abs(x), abs(y)) for x, y in shape_reach(tool_name))



# ── Healing items ─────────────────────────────────────────────
# Prices are "price_x": multiples of crate_value_scale(level) (the average
# animal value of the opener's best unlocked biome), resolved at shop-render/
# buy time via healing_item_price() in app.py — NOT a flat ◈ amount. A flat
# price used to be steep at level 5 and pocket change at level 1000.
# ── ARMOR ── Four pieces per set. A hunter always wears the best piece of each kind that isn't broken. Every piece takes away
# 0.5% of the damage per tier (a full Godly set: 20%). A piece wears out by one with every hit; the set's repair kit makes it new.
ARMOR_SLOTS  = {"helmet": "Helmet", "chest": "Chestplate", "legs": "Leggings", "boots": "Boots"}
ARMOR_SETS   = {   # key: (name, level to buy it, coins per piece), weakest first
    "wooden":  ("Wooden",  5,   1_000),
    "leather": ("Leather", 15,  10_000),
    "chain":   ("Chain",   30,  50_000),
    "iron":    ("Iron",    60,  120_000),
    "golden":  ("Golden",  120, 300_000),
    "emerald": ("Emerald", 200, 700_000),
    "lava":    ("Lava",    320, 1_600_000),
    "diamond": ("Diamond", 500, 8_000_000),
    "shadow":  ("Shadow",  700, 20_000_000),
    "royal":   ("Godly",   900, 40_000_000),
}
ARMOR_PCT       = 0.5         # % less damage per piece and tier
ARMOR_KEEP      = ("royal",)  # sets that stay after a prestige, the others are lost. Below the set's level animals hit harder, so it helps
                              # only as much as the weakest set: a new start stays a new start
ARMOR_HITS      = 60          # hits until a piece is broken
ARMOR_KIT_SHARE = 0.1         # a repair kit costs this share of one piece
ARMOR_KITS      = {f"{n} Repair Kit": k for k, (n, _lv, _p) in ARMOR_SETS.items()}
EMOJI.update({f"armor_{k}_{sl}": {"helmet": "🪖", "chest": "👕", "legs": "👖", "boots": "🥾"}[sl] for k in ARMOR_SETS for sl in ARMOR_SLOTS})
EMOJI.update({f"fix_{k}": "🔨" for k in ARMOR_SETS})


HEALING_ITEMS = {
    "Bandage":       {"heal": 25,  "price_x": 1.5, "emoji": "🩹"},
    "First Aid Kit": {"heal": 60,  "price_x": 3.5, "emoji": "🧰"},
    "Field Medkit":  {"heal": 100, "price_x": 6.0, "emoji": "⛑️"},
    "Regen Tonic":   {"heal": 45,  "price_x": 2.5, "emoji": "🧪"},
    "Red Potion":    {"heal": 200, "price_x": 10.0, "emoji": "❤️"},
}
HEALING_ITEMS["Field Medkit"]["emoji"] = EMOJI.get("potion_bottle") or HEALING_ITEMS["Field Medkit"]["emoji"]

# ── General consumable items ─────────────────────────────────────────────
# 2026-09-27: one main source + one backup source per item (see the
# consumable-items plan) — gold shop for "saves a bad situation" items (sold
# for gold, a money sink), crates/crafting for power spikes (feel like finds),
# gem shop for pure time-skips (never power — see ITEM_TRADABLE below).
# Shop-bought items are never tradable: a level-scaled gold price + /market
# would let a low-level alt buy cheap and resell to a high-level player.
# ── The D100 ── One roll every 12 hours until one of 10 numbers breaks it: about 20 rolls, 10 days.
# It is LOADED and a losing game, on purpose (owner's wish; tests/test_d100.py checks it). The numbers don't have the same
# chance (d100_weight), and the card says so and shows the real chance of everything: never write "1 in 100" anywhere.
# Its price is half of what the player's next Prestige costs and all money in it is a share of that price, so the odds are
# the same for everybody. It is bought with ◈ only, never with gems (people pay real money for those).
D100_COOLDOWN_H  = 12
D100_PRICE_SHARE = 0.5
D100_BREAK       = (4, 13, 22, 31, 44, 49, 58, 66, 77, 94)
D100_TITLE       = "Natural 100"
D100_WORST       = (0.10, ("luck", -50, 120))        # a 1: this share of the price is gone, and this boost
# ((kind, value), its numbers). The numbers are spread out on purpose. The kinds: "money" = share of the price, "boost" =
# (stat, %, minutes), "crate" = (name, how many), "item" = name, "again" = the next roll is free, "hurt" = HP lost,
# "late" = hours until the next roll instead of D100_COOLDOWN_H.
D100_GOOD = (
    (("money", 0.01), (7, 10, 43, 50, 54, 68, 72)),
    (("money", 0.03), (5, 9, 12, 37, 86, 89)),
    (("money", 0.08), (61, 67, 70, 92)),
    (("money", 0.2), (28,)),
    (("boost", ("luck", 50, 30)), (39, 52, 60, 65, 96)),
    (("boost", ("luck", 100, 15)), (8, 34)),
    (("boost", ("sell", 20, 15)), (2, 19, 29, 48, 73)),
    (("boost", ("xp", 50, 30)), (15, 32, 51, 76, 98)),
    (("boost", ("xp", 100, 15)), (64, 82)),
    (("again", 0), (57, 78, 90)),
    (("crate", ("Rare Crate", 3)), (16, 23, 62, 85)),
    (("crate", ("Epic Crate", 2)), (38, 95)),
    (("crate", ("Legendary Crate", 1)), (21,)),
    (("item", "Fresh Tracks"), (25,)),
    (("item", "Lucky Hammer"), (33,)),
    (("item", "Golden Apple"), (40,)),
    (("item", "Skeleton Key"), (56,)),
    (("item", "Dragon Egg"), (93,)),
)
D100_BAD = (
    (("boost", ("luck", -50, 60)), (14, 24, 36, 55, 79, 81, 84)),
    (("boost", ("sell", -20, 30)), (6, 20, 30, 75, 88)),
    (("boost", ("xp", -50, 60)), (11, 42, 63, 71, 74)),
    (("money", -0.01), (17, 41, 45, 69, 91, 97, 99)),
    (("money", -0.03), (47, 53, 80, 83, 87)),
    (("money", -0.08), (3, 26)),
    (("hurt", 40), (18, 35, 46)),
    (("late", 24), (27, 59)),
)
_D100_BY_NUMBER = {n: (what, group is D100_GOOD) for group in (D100_GOOD, D100_BAD) for what, numbers in group for n in numbers}


def d100_result(n: int) -> tuple[str, object]:
    """What the number does: ("prestige", 1), ("worst", share), ("break", None) or a pair of D100_GOOD / D100_BAD."""
    if n == 100:
        return "prestige", 1
    if n == 1:
        return "worst", -D100_WORST[0]
    if n in D100_BREAK:
        return "break", None
    return _D100_BY_NUMBER[n][0]


def d100_weight(n: int) -> int:
    """How often the number comes up in 1,000 rolls."""
    kind = d100_result(n)[0]
    return {"prestige": 5, "worst": 9, "break": 5}.get(kind) or (9 if _D100_BY_NUMBER[n][1] else 13)


D100_BAG = tuple(n for n in range(1, 101) for _ in range(d100_weight(n)))        # one roll = one number out of this bag


def d100_chance(numbers) -> float:
    return sum(d100_weight(n) for n in numbers) / len(D100_BAG)


def d100_return() -> float:
    """The part of its price that a D100 gives back on average, in money and Prestige (nothing else counted)."""
    roll = 0.0
    for n in range(1, 101):
        kind, val = d100_result(n)
        roll += d100_chance([n]) * (1 / D100_PRICE_SHARE if kind == "prestige" else val if kind in ("money", "worst") else 0)
    return roll / d100_chance(D100_BREAK)              # one D100 lasts 1 / (chance to break) rolls


ITEM_STACK_CAP = 10   # max copies of any one item a player can hold

# Gift Box: pays out coins 70% of the time (a multiple of crate_value_scale) and otherwise a short
# Luck boost. It costs 3x the scale, so the coin side must average well under 3x / 0.7 = 4.3x.
GIFT_BOX_COIN_CHANCE = 0.7
GIFT_BOX_COIN_X      = (1.5, 5.0)       # avg 3.25x -> 2.28x expected per box, ~76% of the 3x price

ITEMS = {
    "Smoke Bomb": {
        "emoji": "💨", "tradable": False,
        "description": "Use it in a fight: you run away and lose no HP.",
    },
    "Ammo Pouch": {
        "emoji": "🎒", "tradable": False,
        "description": "Restocks 20 of the basic, coin-priced ammo for your weapon type (never gem ammo).",
    },
    "Camp Rations": {
        "emoji": "🍖", "tradable": False,
        "description": "Feeds your Hunting Camp — the next 15 animals you collect bring in 25% more money and XP (rations stack up to 45).",
    },
    "Gift Box": {
        "emoji": "🎁", "tradable": False,
        "description": "A treat you bought for yourself. Opens into a small random reward.",
    },
    "Scratch Pad": {
        "emoji": "🎫", "tradable": False,
        "description": "A scratch card — 5 of the 12 panels hide a prize, but you only get 3 scratches. A /vote reward.",
    },
    "D100": {
        "emoji": "🔮", "tradable": False,
        "description": "Roll it once every 12 hours. A 100 gives you a Prestige, 10 numbers break it. It is loaded.",
    },
    "Old Compass": {
        "emoji": "🧭", "tradable": False,
        "description": "Your next trip takes half as long.",
    },
    "Bear Trap": {
        "emoji": "🪤", "tradable": False,
        "description": "The next dangerous animal you fight starts with 30% less health.",
    },
    "Grappling Hook": {
        "emoji": "🪝", "tradable": False,
        "description": "Gives you 15 more steps on your Explore walk.",
    },
    "Seed Bag": {
        "emoji": "🌾", "tradable": True,
        "description": "Your next 10 Quick Hunts find 1 more animal each.",
    },
    "Golden Apple": {
        "emoji": "🍏", "tradable": True,
        "description": "+50% XP for 30 minutes.",
    },
    "Old Lantern": {
        "emoji": "🏮", "tradable": True,
        "description": "+3% chance of a Perfect Catch for 20 minutes.",
    },
    "Beast Skull": {
        "emoji": "🦴", "tradable": True,
        "description": "No dangerous animal attacks you for 30 minutes.",
    },
    "Skeleton Key": {
        "emoji": "🗝️", "tradable": True,
        "description": "Your next crate has 2 more items inside.",
    },
    "Dragon Egg": {
        "emoji": "🥚", "tradable": True,
        "description": "Keep it warm for 24 hours. Then it hatches, and the dragon leaves you crates.",
    },
    "Emerald Ring": {
        "emoji": "💍", "tradable": False,
        "description": "Somebody lost it long ago. Sell it to a collector for money.",
    },
    "Ruby Amulet": {
        "emoji": "📿", "tradable": False,
        "description": "Very old and very pretty. Sell it to a collector for a lot of money.",
    },
    **{n: {"emoji": "🔨", "tradable": False,
           "description": f"Makes every piece of your {ARMOR_SETS[k][0]} Armor like new. Sold in the Armor shop."} for n, k in ARMOR_KITS.items()},
    "Iron Plating": {
        "emoji": "🛡️", "tradable": True,
        "description": "Strap it on before a fight — cuts incoming damage for a while, in any danger encounter.",
    },
    "Hunter's Stim": {
        "emoji": "💉", "tradable": True,
        "description": "A jolt before the fight — boosts your damage dealt in danger encounters for a while.",
    },
    "Signal Flare": {
        "emoji": "🔦", "tradable": True,
        "description": "Burn it to sharpen your senses — a temporary Luck boost.",
    },
    "Bloodhound Scent": {
        "emoji": "🐾", "tradable": True,
        "description": "A potent trail scent — a bigger, longer Luck boost than a Signal Flare.",
    },
    "Fresh Tracks": {
        "emoji": "👣", "tradable": False,
        "description": "Your next hunt finds an animal you do not have yet in this region, as a Perfect Catch.",
    },
    "Scent Lure": {
        "emoji": "🧉", "tradable": True,
        "description": "Draws animals in — a small temporary Luck boost.",
    },
    "Danger Whistle": {
        "emoji": "📯", "tradable": True,
        "description": "Blow it before your next hunt — guarantees you get the ambush in your very next danger encounter.",
    },
    "Rare Bait": {
        "emoji": "🪱", "tradable": True,
        "description": "Choice bait — a solid temporary Luck boost.",
    },
    "Trail Map": {
        "emoji": "🗺️", "tradable": False,
        "description": "Marks a shortcut — instantly finishes any trip you're currently traveling on.",
    },
    "Weather Vane": {
        "emoji": "🌬️", "tradable": True,
        "description": "Reads the wind — a temporary XP boost.",
    },
    "Forge Coal": {
        "emoji": "⚫", "tradable": False,
        "description": "Stokes the forge — instantly finishes the crystal at the front of your craft queue.",
    },
    "Lucky Hammer": {
        "emoji": "🔨", "tradable": True,
        "description": "One good knock — doubles the money/gem reward of the next crate you open.",
    },
    "War Horn": {
        "emoji": "📣", "tradable": False,
        "description": "Rallies your tribe — every member gets a temporary Luck boost.",
    },
    "Haul Wagon": {
        "emoji": "🛒", "tradable": False,
        "description": "Rolls your camp's clock back a few hours — instantly banks the extra haul (capped by storage).",
    },
}

# ── Item effect tuning ───────────────────────────────────────────
AMMO_POUCH_QTY        = 20
BEAR_TRAP_PCT         = 30
GRAPPLING_HOOK_STEPS  = 15
SEED_BAG_HUNTS        = 10
GOLDEN_APPLE_XP       = 50
GOLDEN_APPLE_MINUTES  = 30
OLD_LANTERN_PP        = 3
OLD_LANTERN_MINUTES   = 20
BEAST_SKULL_MINUTES   = 30
DRAGON_EGG_HOURS      = 24
DRAGON_EGG_PRIZES     = (("Epic Crate", 2, 6), ("Legendary Crate", 1, 3), ("Mythic Crate", 1, 1))     # (crate, how many, weight)
DRAGON_EGG_MYTH_CHANCE = 0.10          # per beaten Mythical
# What a collector pays, in units of crate_value_scale (the value of one animal at the player's level)
TREASURES             = {"Emerald Ring": (6, 12), "Ruby Amulet": (12, 25)}
# Found after a won fight with a dangerous animal
DANGER_WIN_FINDS      = {"Beast Skull": 0.05, "Emerald Ring": 0.05, "Ruby Amulet": 0.02}
IRON_PLATING_PCT      = 15
IRON_PLATING_MINUTES  = 30
HUNTERS_STIM_PCT      = 20
HUNTERS_STIM_MINUTES  = 15
SIGNAL_FLARE_LUCK     = 15
SIGNAL_FLARE_MINUTES  = 20
BLOODHOUND_LUCK       = 30
BLOODHOUND_MINUTES    = 30
SCENT_LURE_LUCK       = 10
SCENT_LURE_MINUTES    = 15
RARE_BAIT_LUCK        = 18
RARE_BAIT_MINUTES     = 20
WEATHER_VANE_XP       = 15
WEATHER_VANE_MINUTES  = 30
WAR_HORN_LUCK         = 10
WAR_HORN_HOURS        = 2
HAUL_WAGON_HOURS      = 3

# Drop chances rolled at the moment they're described in the plan.
SIGNAL_FLARE_TRACK_CHANCE   = 0.15   # per successful mythic locate
HUNTERS_STIM_WIN_CHANCE     = 0.10   # per won danger encounter
DANGER_WHISTLE_WIN_CHANCE   = 0.20   # per won danger encounter
# Camp Rations: +25% money & XP on the next CAMP_RATIONS_CATCHES animals you collect (rations
# stack up to CAMP_RATIONS_STACK_CAP catches). The bonus-item chance grows with the size of the
# haul instead of being a flat roll per click, so tiny collects can't farm it.
CAMP_RATIONS_CATCHES        = 15
CAMP_RATIONS_STACK_CAP      = 45
CAMP_RATIONS_BONUS          = 0.25
CAMP_RATIONS_PER_CATCH      = 0.001    # drop chance per animal collected ...
CAMP_RATIONS_COLLECT_CAP    = 0.12     # ... capped per collect
CAMP_REST_IDLE_SEC          = 300      # the camp's faster HP regen only applies after this long without hunting

# ── Scratch Pad — a 3-wide × 4-tall (12-cell) scratch card, 5 cells hide a
# prize, 7 are blank, but a player only gets SCRATCH_PAD_MAX_PICKS scratches —
# still a real risk of finding 0 of the 5. Not sold anywhere; it's a /vote
# reward, so there's no purchase price to balance against a guaranteed payout
# (the 12h vote cooldown is what bounds how often a player can get one). Each
# cell's prize uses the same (weight, type, data) shape as CRATE_REWARDS so the
# resolver can be shared; money is a value_scale multiple, same as crates.
SCRATCH_PAD_COLS        = 3
SCRATCH_PAD_ROWS        = 4
SCRATCH_PAD_GRID_SIZE   = SCRATCH_PAD_COLS * SCRATCH_PAD_ROWS
SCRATCH_PAD_PRIZE_COUNT = 5    # prize cells hidden in the grid
SCRATCH_PAD_MAX_PICKS   = 3    # scratches allowed — can't find all 5
SCRATCH_PAD_REWARDS = [
    (38, "money",      {"min_x": 4,  "max_x": 8}),
    (22, "money",      {"min_x": 10, "max_x": 20}),
    (12, "gems",       {"min": 5, "max": 12}),
    (10, "crate",      {"name": "Rare Crate"}),
    (6,  "crate",      {"name": "Epic Crate"}),
    (6,  "temp_boost", {"stat": "luck", "amount": 25, "minutes": 30}),
    (4,  "money",      {"min_x": 40, "max_x": 60}),      # jackpot
    (2,  "crate",      {"name": "Legendary Crate"}),     # jackpot
]

def roll_scratch_pad_prize(value_scale: int = 1) -> dict:
    """Roll one of the Scratch Pad's 5 hidden prizes. Same reward-dict shape
    as open_crate()'s money/gems/temp_boost branches."""
    weights = [w for w, *_ in SCRATCH_PAD_REWARDS]
    _, rtype, rdata = _random.choices(SCRATCH_PAD_REWARDS, weights=weights, k=1)[0]
    if rtype == "money":
        mult = _random.uniform(rdata["min_x"], rdata["max_x"])
        return {"type": "money", "amount": max(1, int(mult * max(1, value_scale)))}
    if rtype == "gems":
        return {"type": "gems", "amount": _random.randint(rdata["min"], rdata["max"])}
    if rtype == "temp_boost":
        return {"type": "temp_boost", "stat": rdata["stat"],
                "amount": rdata["amount"], "minutes": rdata["minutes"]}
    if rtype == "crate":
        return {"type": "crate", "name": rdata["name"], "qty": 1}
    return {"type": "money", "amount": 1}

# ── /vote — discordbotlist.com and Top.gg upvote rewards ─────────────────────────────
VOTE_URL             = "https://discordbotlist.com/bots/idle-hunter/upvote"
TOPGG_VOTE_URL       = "https://top.gg/bot/{bot_id}/vote"
VOTE_COOLDOWN_HOURS  = 12   # per site; matches the sites' own per-vote cooldown
VOTE_REWARD_CRATE    = "Epic Crate"        # the first claim of each UTC day ...
VOTE_REWARD_CRATE_REPEAT = "Rare Crate"    # ... later claims that same day give this (two votes/day is allowed)
VOTE_CLAIM_WINDOW_HOURS = 24               # a vote older than this never counts, even for a first claim
VOTE_REWARD_GEMS     = 5    # small on purpose — see the gem-faucet budget (100 gems ≈ $1)
VOTE_GEM_CLAIMS_PER_DAY = 2  # with two sites a player can claim 4x a day; only the first 2 pay gems
# ── "Start a drop" for server owners: their own game money, never the bot's ───────────
OWN_DROP_MIN_TOTAL = 1_000      # the most is what the /gift rules let this player give away today
OWN_DROP_MIN_SHARE = 100
OWN_DROP_PEOPLE    = (2, 20)
OWN_DROP_SECS      = 3600       # nobody pressed in this time: the rest goes back
# What voting pays: the only place to change it. "hunts" = the money of that many of the player's own hunts for a new player,
# "hunts_strong" for a strong one, on the curve of /daily in between (one_hunt_money in app.py, raised by daily_streak_bonus). "crate" is for the first claim of a UTC day (both sites count together),
# "crate_repeat" for later ones. "both" comes on top, once per every_hours, when a claim finds the other site's wait still
# running (so both sites were used).
VOTE_REWARDS = {
    "dbl":   {"crate": VOTE_REWARD_CRATE, "crate_repeat": VOTE_REWARD_CRATE_REPEAT, "hunts": 20, "hunts_strong": 4,
              "gems": VOTE_REWARD_GEMS, "items": {"Scratch Pad": 1}},
    "topgg": {"crate": VOTE_REWARD_CRATE, "crate_repeat": VOTE_REWARD_CRATE_REPEAT, "hunts": 20, "hunts_strong": 4,
              "gems": VOTE_REWARD_GEMS, "items": {"Scratch Pad": 1}},
    "both":  {"crate": "Rare Crate", "hunts": 10, "hunts_strong": 2, "every_hours": VOTE_COOLDOWN_HOURS},
}


def vote_hunts(site: str, one_hunt: float) -> float:
    """How many of their own hunts a claim pays a player whose hunt pays this much."""
    r = VOTE_REWARDS[site]
    low = r.get("hunts_strong", r["hunts"])
    return low + (r["hunts"] - low) * newness(one_hunt)


def vote_reward(site: str, claims_today: int = 0) -> dict:
    """{"hunts", "crates", "gems", "items"} of one claim. site: "dbl", "topgg", or "both" for the extra."""
    r = VOTE_REWARDS[site]
    crate = r["crate"] if claims_today <= 0 or site == "both" else r["crate_repeat"]
    return {"hunts": r["hunts"], "crates": {crate: 1},
            "gems": r.get("gems", 0) if claims_today < VOTE_GEM_CLAIMS_PER_DAY else 0, "items": dict(r.get("items", {}))}


# Gold-shop items price_x (see healing_item_price()/item_shop_price() in app.py)
ITEM_GOLD_SHOP = {
    "Smoke Bomb":   {"price_x": 1.5},
    "Ammo Pouch":   {"price_x": 1.0},
    "Camp Rations": {"price_x": 2.0},
    "Gift Box":     {"price_x": 3.0},
    "Old Compass":  {"price_x": 2.0},
    "Bear Trap":    {"price_x": 2.0},
    "Grappling Hook": {"price_x": 2.0},
}
# Gem-shop items — flat gem price. Time-savers only, never power (see plan rule 5).
ITEM_GEM_SHOP = {
    "Haul Wagon": {"price": 40},
    "Trail Map":  {"price": 20},
    "Forge Coal": {"price": 15},
}
# Tribe-shop items — bought with the buyer's own gems, granted as a personal item.
ITEM_TRIBE_SHOP = {
    "War Horn": {"price": 60},
}

# Craft recipes: shards/crystals -> a finished item, instant (like the crate
# shop), not queued like crystal-fusing. kind: "shard" or "crystal".
CRAFT_ITEM_RECIPES = {
    "Iron Plating":     {"kind": "crystal", "rarity": "rare",      "cost": 3},
    "Rare Bait":        {"kind": "crystal", "rarity": "uncommon",  "cost": 3},
    "Forge Coal":       {"kind": "crystal", "rarity": "common",    "cost": 2},
    "Lucky Hammer":     {"kind": "crystal", "rarity": "legendary", "cost": 1},
    "Bloodhound Scent": {"kind": "shard",   "rarity": "epic",      "cost": 5},
}

# name -> EMOJI registry key, for every ITEMS/HEALING_ITEMS entry. Field
# Medkit reuses the pre-existing "potion_bottle" key rather than a new one —
# it already had its own one-off adopt-by-name line below before this table
# existed.
ITEM_EMOJI_KEYS = {
    "Smoke Bomb": "smoke_bomb", "Ammo Pouch": "ammo_pouch", "Camp Rations": "camp_rations",
    "Gift Box": "gift_box", "Iron Plating": "iron_plating", "Hunter's Stim": "hunters_stim",
    "Signal Flare": "signal_flare", "Bloodhound Scent": "bloodhound_scent",
    "Scent Lure": "scent_lure", "Fresh Tracks": "fresh_tracks", "Danger Whistle": "danger_whistle", "Rare Bait": "rare_bait",
    "Trail Map": "trail_map", "Weather Vane": "weather_vane", "Forge Coal": "forge_coal",
    "Lucky Hammer": "lucky_hammer", "War Horn": "war_horn", "Haul Wagon": "haul_wagon",
    **{n: f"fix_{k}" for n, k in ARMOR_KITS.items()},
    "Scratch Pad": "scratch_pad", "D100": "d100", "Red Potion": "red_potion",
    "Old Compass": "old_compass", "Bear Trap": "bear_trap", "Grappling Hook": "grappling_hook", "Seed Bag": "seed_bag", "Golden Apple": "golden_apple", "Old Lantern": "old_lantern", "Beast Skull": "beast_skull", "Skeleton Key": "skeleton_key", "Dragon Egg": "dragon_egg", "Emerald Ring": "emerald_ring", "Ruby Amulet": "ruby_amulet",
    "Bandage": "bandage", "First Aid Kit": "first_aid_kit", "Field Medkit": "potion_bottle",
    "Regen Tonic": "regen_tonic",
}

def resync_item_emojis() -> list[str]:
    """Refresh ITEMS/HEALING_ITEMS' cached "emoji" fields from the EMOJI
    registry. Those dicts are built once at import time — before the bot has
    logged in and fetched its uploaded emoji — so a later adopt_named_emojis()
    call mutating EMOJI in place doesn't reach them on its own. Call this
    right after adopt_named_emojis() in on_ready, every restart. Returns the
    item names whose emoji actually changed."""
    changed = []
    for name, key in ITEM_EMOJI_KEYS.items():
        target = ITEMS.get(name) or HEALING_ITEMS.get(name)
        new_val = EMOJI.get(key)
        if target is not None and new_val and target.get("emoji") != new_val:
            target["emoji"] = new_val
            changed.append(name)
    return changed

# ── First-session onboarding (2026-10-09 redesign) ──
# Welcome → a REAL first hunt (the normal run_hunt path, guaranteed beginner-safe)
# → Sell → buy the first real tool in the Tools tab → pick a specialty. No fake
# loaner weapon: the first upgrade is a real, owned, equipped Slingshot.
ONBOARDING_FIRST_ANIMAL = "Cottontail Rabbit"   # a safe village animal; the guided hunt is a Perfect Catch (x3)
ONBOARDING_TOOL         = "Slingshot"           # the 500-coin first upgrade

# ── The Beginner Track — ONE first-hour checklist (2026-10-09) ──────────────
# This used to be two competing lists (five "Rookie Goals" with a Rookie Chest,
# plus the twelve-step "Hunter's Path") on top of the onboarding. They are now
# one ordered track that the menu shows as a single "next objective" (the full
# list sits behind a button). The internal names (hunters_path, HUNTERS_PATH_*)
# are kept so saved progress and the per-step "already paid" markers still line
# up; the player-facing name is "Beginner Track".
# Onboarding teaches hunt → sell → buy a tool; step 1 below is that purchase
# (already done when the tutorial ends), step 2 is the hunt with the new tool,
# and the track carries on through every system once, in order.
# Every completion is a LIVE check against state the game already tracks (owned
# tools, tools_used, last_daily_date, a lifetime quest-claim marker, guide_seen
# length, idle stack count, etc.) — never a separately stored progress counter,
# so it can't desync from what actually happened.
# "Equip your tool" is deliberately not its own step: buying a tool already
# auto-equips it in this game.
# Payouts (rebalanced together with the old Rookie Chest, not on top of it):
# ~70 gems spread over the steps + a completion bonus of 80 gems, a Rare Crate
# and two titles = 150 gems total (the two old lists paid ~235 between them).
# Everything before "travel" can be done below level 10 (new regions open there), so the track never waits on a level.
# Rewards are remembered by "key" (hunters_path["rewarded"]), so the order can change without losing or repeating one.
HUNTERS_PATH_STEPS = [
    {"key": "buy_tool",         "label": "Buy your first real tool",
     "emoji": "equipment", "panel": "shop_tools",
     "hint": "Buy the **Slingshot** in the shop. You use it right away.",
     "reward": {"gems": 10}},
    {"key": "hunt_with_tool",   "label": "Hunt with your new tool",
     "emoji": "bow", "panel": "hunt",
     "hint": "Press **Hunt** and see what it catches.",
     "reward": {"money": 250, "item": "Smoke Bomb", "heal_item": "Bandage"}},
    {"key": "claim_daily",      "label": "Claim your daily reward",
     "emoji": "gift", "panel": "daily",
     "hint": "Free money or gems, once a day.",
     "reward": {"gems": 5}},
    {"key": "complete_quest",   "label": "Complete a quest",
     "emoji": "quests", "panel": "quests",
     "hint": "A quest is a small job. Finish one, then press **Claim all**.",
     "reward": {"money": 750}},
    {"key": "discover_5",       "label": "Discover 5 species",
     "emoji": "book", "panel": "hunt",
     "hint": "Keep hunting. A species is one kind of animal.",
     "reward": {"crate": "Common Crate"}},
    {"key": "open_crate",       "label": "Open your first crate",
     "emoji": "crate_sample", "panel": "hunt",
     "hint": "Keep hunting. Sometimes you find a crate, a box with prizes.",
     "reward": {"gems": 10}},
    {"key": "start_camp",       "label": "Start a Hunting Camp",
     "emoji": "idle_camp", "panel": "idle",
     "hint": "Hire a hunter. They catch animals while you are away.",
     "reward": {"gems": 10}},
    {"key": "first_rare",       "label": "Catch a Rare or Epic animal",
     "emoji": "sparkles", "panel": "hunt",
     "hint": "Keep hunting. Rare animals pay a lot more.",
     "reward": {"gems": 15}},
    {"key": "check_camp",       "label": "Collect from your camp",
     "emoji": "stats", "panel": "idle",
     "hint": "Come back later and press **Collect** in your camp.",
     "reward": {"money": 1000}},
    {"key": "travel",           "label": "Travel to a new region",
     "emoji": "world_map", "panel": "world",
     "hint": "A region is a place to hunt. Pick a new one. The trip takes a few minutes.",
     "reward": {"money": 1000}},
    {"key": "catch_new_region", "label": "Catch a new animal there",
     "emoji": "animal_fallback", "panel": "hunt",
     "hint": "Hunt in your new region. Other animals live there.",
     "reward": {"crate": "Uncommon Crate"}},
    {"key": "myth_lead",        "label": "Meet a Mythical creature",
     "emoji": "skull", "panel": "hunt",
     "hint": "Keep hunting. Mythicals are monsters from old stories, like Bigfoot. They are strong.",
     "reward": {"gems": 20}},
]
# Completion bonus — what the old Rookie Chest (50 gems + a Rare Crate) and the old
# Path bonus (100 gems) used to pay separately. Paid once, with both titles.
HUNTERS_PATH_REWARD_GEMS = 80
HUNTERS_PATH_REWARD_CRATE = "Rare Crate"
HUNTERS_PATH_REWARD_TITLE = "Path Walker"
BEGINNER_TRACK_EXTRA_TITLE = "Rookie Hunter"
# The optional Coyote challenge (the old forced onboarding fight, now a choice).
BEGINNER_CHALLENGE_ANIMAL = "Western Coyote"
BEGINNER_CHALLENGE_STEP   = 2      # unlocked once the player has hunted with their new tool (step index)
BEGINNER_CHALLENGE_REWARD = {"money": 500, "heal_item": "First Aid Kit", "title": "Rookie Hunter"}
# Mythics stay suppressed only through the earlier stretch of the Path
# (until this step is done), so the final "myth_lead" step is actually
# reachable instead of permanently gated — see hunters_path_myths_allowed()
# in app.py.
HUNTERS_PATH_MYTH_UNLOCK_STEP = "travel"


# ═══════════════════════════════════════════════════════════════
# THE SEASON PASS  ·  /season  (Season 1: the Season of the Newborn)
# ═══════════════════════════════════════════════════════════════
# Season XP comes from SEASON TASKS (3 daily + 3 weekly, picked per player) — they count the same things the quests count.
# Every 250 XP is a level; every level has a FREE reward (the premium track is shown but not on sale yet). Rewards are
# consumables and cosmetics, plus a few gems — nothing that changes what the game pays.
SEASON_PASS = {
    "id": 1, "key": "newborn", "name": "Season of the Newborn", "emoji": "🐣",
    "tagline": "Idle Hunter has only just hatched. Help it find its feet.",
    "start": "2026-11-08", "end": "2027-11-07",        # UTC dates, both inclusive (a year for now: edit these two to reschedule)
    "grace_days": 14,                                   # rewards can still be claimed this long after the season ends
    "levels": 50, "xp_per_level": 250, "per_page": 5,
    "badge": "season_newborn",
    # After the last level every lap_xp Season XP is one lap: a star on the season badge, and a title at a few of them.
    # Never money, crates or gems. All tasks give ~290 XP a day, so a lap is about two and a half weeks.
    "lap_xp": 5_000,
    "lap_titles": {3: "Restless Newborn", 8: "Lap Hunter", 15: "Season Legend"},
}
# need: "ammo" (your tool uses ammo) · "camp" (you have hunters) · "explore" (Explore Mode is on)
# need="grown": not given to a newcomer (below level 10, never prestiged), who can't expect to finish it.
# new_target: what a newcomer is asked for instead, for the same Season XP. days: only given while that many days of the
# week are left (you can't claim 5 dailies from a Friday).
SEASON_DAILY_TASKS = [
    dict(id="d_hunts",   stat="hunts_done",             target=20, xp=60, desc="Go on **20** hunts"),
    dict(id="d_catch",   stat="animals_caught",         target=40, xp=60, desc="Catch **40** animals"),
    dict(id="d_sell",    stat="animals_sold_quest",     target=30, xp=50, desc="Sell **30** animals"),
    dict(id="d_perfect", stat="perfect_catches",        target=2,  xp=70, desc="Get **2** Perfect Catches", need="grown"),
    dict(id="d_crates",  stat="crates_opened_quest",    target=3,  xp=60, desc="Open **3** crates", need="grown"),
    dict(id="d_daily",   stat="dailies_claimed_quest",  target=1,  xp=40, desc="Claim your **/daily** reward"),
    dict(id="d_ammo",    stat="ammo_used_quest",        target=25, xp=40, desc="Use **25** rounds of ammo", need="ammo"),
    dict(id="d_camp",    stat="idle_collections_quest", target=1,  xp=40, desc="Collect animals from your **camp**", need="camp"),
    dict(id="d_rare",    stat="rarity_caught",          target=3,  xp=80, desc="Catch **3** rare (or better) animals", req={"rarity": "rare"}),
    dict(id="d_explore", stat="explore_catches",        target=5,  xp=80, desc="Catch **5** animals on the **Explore map**", need="explore"),
]
SEASON_WEEKLY_TASKS = [
    dict(id="w_hunts",   stat="hunts_done",             target=150, xp=250, desc="Go on **150** hunts", new_target=50),
    dict(id="w_catch",   stat="animals_caught",         target=300, xp=250, desc="Catch **300** animals", new_target=60),
    dict(id="w_sell",    stat="animals_sold_quest",     target=200, xp=200, desc="Sell **200** animals", new_target=50),
    dict(id="w_perfect", stat="perfect_catches",        target=12,  xp=300, desc="Get **12** Perfect Catches", need="grown"),
    dict(id="w_crates",  stat="crates_opened_quest",    target=15,  xp=250, desc="Open **15** crates", need="grown"),
    dict(id="w_daily",   stat="dailies_claimed_quest",  target=5,   xp=200, desc="Claim your **/daily** reward **5** times", days=5),
    dict(id="w_quests",  stat="quests_completed_today", target=8,   xp=250, desc="Claim **8** daily quests", days=3),
    dict(id="w_myth",    stat="rarity_caught",          target=1,   xp=400, desc="Defeat a **Mythical** creature", req={"rarity": "mythic"}, need="grown"),
    dict(id="w_explore", stat="explore_catches",        target=25,  xp=300, desc="Catch **25** animals on the **Explore map**", need="explore"),
]


def _build_season_rewards() -> list:
    """The 50 free rewards. Each level is a list of parts: ("cash", x) x = multiples of the player's own animal worth;
    ("crate", name, n) · ("item", name, n) · ("heal", name, n) · ("gems", n) · ("title", text) · ("keepsake", key) · ("badge", key)."""
    items = ["Scent Lure", "Camp Rations", "Rare Bait", "Weather Vane", "Signal Flare", "Smoke Bomb", "Trail Map", "Ammo Pouch",
             "Haul Wagon", "Hunter's Stim", "Iron Plating", "Bloodhound Scent", "Gift Box", "Forge Coal", "Danger Whistle", "Lucky Hammer"]
    out = {}
    k = 0                                                         # which consumable comes next
    for n in range(1, SEASON_PASS["levels"] + 1):
        r = n % 4
        if r == 1:                                                # money, growing every cycle (x = the player's own animal worth)
            out[n] = [("cash", 15 + n)]
        elif r == 2:
            out[n] = [("item", items[k % len(items)], 2 if items[k % len(items)] in ("Scent Lure", "Camp Rations", "Smoke Bomb", "Ammo Pouch") else 1)]
            k += 1
        elif r == 3:
            tier = ("Common Crate", "Uncommon Crate") if n < 15 else ("Uncommon Crate", "Rare Crate") if n < 30 else ("Rare Crate", "Epic Crate")
            out[n] = [("crate", tier[(n // 4) % 2], 1)] if (n // 4) % 2 == 0 else [("cash", 25 + n)]       # crate / money alternate
        else:
            if n % 8 == 0:
                out[n] = [("item", items[k % len(items)], 1)]
                k += 1
            else:
                out[n] = [("heal", "Bandage", 3) if (n // 4) % 2 else ("heal", "First Aid Kit", 1)]
    out.update({
        5: [("crate", "Rare Crate", 1)],
        10: [("gems", 10), ("title", "Hatchling")],
        15: [("crate", "Rare Crate", 1), ("item", "Rare Bait", 1)],
        20: [("keepsake", "season_shell"), ("cash", 60)],
        25: [("gems", 10), ("title", "Fledgling")],
        30: [("crate", "Epic Crate", 1)],
        35: [("gems", 10), ("cash", 100)],
        40: [("gems", 10), ("title", "Wildling")],
        45: [("crate", "Epic Crate", 1), ("item", "Weather Vane", 1)],
        50: [("badge", "season_newborn"), ("keepsake", "season_crown"), ("title", "Newborn Veteran"), ("gems", 10)],
    })
    return [{"level": n, "parts": out[n]} for n in sorted(out)]


SEASON_REWARDS = _build_season_rewards()


# Team Hunt fields: 24 good map seeds per region, found by tools/make_team_fields.py (tests check every one).
TEAM_FIELD_SEEDS: dict = {
    "village": [45, 145, 576, 630, 695, 722, 993, 1012, 1106, 1132, 1241, 1251, 1306, 1594, 1692, 1713, 1776, 1848, 1892, 1907, 2180, 2294, 2365, 2397],
    "forest": [45, 145, 369, 576, 630, 695, 722, 785, 956, 993, 1012, 1038, 1106, 1132, 1214, 1241, 1251, 1306, 1594, 1692, 1700, 1713, 1776, 1848],
    "woods": [45, 576, 630, 722, 993, 1012, 1106, 1306, 2180, 2365, 2650, 2998, 3191, 3616, 3948, 4096, 4167, 4188, 4202, 4352, 5045, 5169, 5185, 5969],
    "small_desert": [45, 576, 1306, 1978, 2365, 2462, 3402, 3948, 4352, 5045, 5169, 6450, 6852, 6866, 6909, 7729, 9267, 10241, 13405, 14466, 14924, 15087, 15371, 15525],
    "sunken_coast": [45, 576, 1306, 2365, 3948, 4352, 5045, 5169, 6450, 6852, 6866, 14924, 15371, 18342, 19209, 21506, 22063, 22068, 22392, 24063, 24408, 24561, 24581, 25673],
    "tundra": [45, 576, 1306, 2365, 3948, 4352, 5045, 5169, 6450, 6852, 6866, 6909, 9267, 9409, 13405, 14924, 15371, 16679, 17518, 18342, 19209, 21506, 22063, 22068],
    "jungle": [45, 145, 369, 576, 630, 695, 722, 785, 956, 993, 1012, 1038, 1106, 1132, 1214, 1241, 1251, 1306, 1594, 1692, 1700, 1713, 1776, 1848],
    "swamp": [45, 576, 630, 695, 722, 993, 1012, 1106, 1306, 1594, 1713, 2180, 2365, 2650, 2998, 3191, 3616, 3948, 4096, 4167, 4188, 4202, 4352, 5045],
    "volcanic_highlands": [45, 576, 630, 1012, 1306, 2365, 2650, 3948, 4096, 4167, 4202, 4352, 5045, 5169, 5969, 6450, 6852, 6866, 7877, 9385, 11185, 13711, 13833, 14464],
    "cursed_ruins": [45, 280, 576, 630, 722, 976, 993, 1012, 1106, 1306, 1978, 2152, 2365, 2462, 2650, 2998, 3191, 3402, 3616, 3793, 3948, 4096, 4167, 4188],
    "rainbow": [45, 576, 630, 722, 993, 1012, 1106, 1306, 2180, 2365, 2650, 2998, 3191, 3616, 3948, 4096, 4167, 4188, 4202, 4352, 5045, 5169, 5185, 5969],
    "abyssal_depths": [45, 576, 976, 993, 1306, 1978, 2365, 2462, 2650, 3191, 3402, 3616, 3948, 4352, 4485, 5045, 5169, 6450, 6645, 6852, 6866, 6909, 6953, 7729],
    "celestial_peaks": [45, 576, 630, 722, 993, 1012, 1106, 1306, 2180, 2365, 2650, 2998, 3191, 3616, 3948, 4096, 4167, 4202, 4352, 5045, 5169, 5969, 6160, 6450],
}
