# Your own banners

1. Save the picture here as `<name>.png` (small letters, digits and `_`). Best size: 800 x 200, at most 1 MB. Only pictures you made or may use.
2. Add one line to `LOOKS` in `looks.py`, next to the other banners:

       "my_banner": dict(kind="banner", name="My Banner", price=5_000_000, file="my_banner.png"),

3. Commit both files. The Raspberry Pi gets them with its next update (it pulls the whole repository and restarts because `looks.py` changed).

The key (`my_banner`) is saved with every player who buys it: do not change it later. To stop selling a banner, replace
`price=...` with `earn="off"` instead of deleting the line, so the buyers keep it.
