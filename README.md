# game-kit

The shell shared by the family's browser games ([snake](https://github.com/zxibizz/snake-game),
[roll](https://github.com/zxibizz/roll-game), [fruit](https://github.com/zxibizz/fruit-game),
[lavka](https://github.com/zxibizz/lavka-game), [pipes](https://github.com/zxibizz/pipes-game)): no ads, offline,
13 languages, installable on a phone. A game is plain files in `public/` with no build step; everything that is
not the game itself comes from here.

## What is in it

| Where | What |
|---|---|
| `kit/` | the browser modules, copied into a game as `public/kit/` |
| `kit/shell.js` | the window on phones and tablets (the installed iPhone window, safe areas, no page zoom or scroll), the canvas (density cap, 2.5 Mpx ceiling), the frame loop, stepping the resolution down on slow devices |
| `kit/update.js`, `kit/sw-core.js` | the offline cache: a new version downloads in the background and waits for the update button |
| `kit/i18n.js`, `kit/lang/` | 13 languages: device language by default, the language sheet, `?lang=`; the shell's own words |
| `kit/audio.js` | Web Audio that works on iPhones and does not crackle; notes, noise bursts, knocks, music, vibration |
| `kit/ui.js`, `kit/ui.css`, `kit/icons.js` | sheets over the game (settings, language), buttons, cards, icons |
| `kit/store.js`, `kit/perf.js` | saving on the device; the `?perf` strip of frame times |
| `shared/` | files copied into a game at the same paths: the server (`server/kit-server.js`), the shared tests (`test/kit.test.js`), `tools/release.mjs`, `tools/kit-sync.mjs`, `Dockerfile`, CI |
| `template/` | a new game: page, screens, words, worker, server; a placeholder game (tap the ball) wired to all of the above |
| `tools/new-game.mjs` | makes a new game from the template |
| `deploy/` | the files a game needs in the lab's cluster ([my-homelab](https://github.com/zxibizz/my-homelab) `k8s/`) |
| `e2e/` | browser checks of a game's shell (Python Playwright) |

The rules behind the shell — each one cost a round of screenshots from a phone in an earlier game — are written in
the comments at the top of each module. Read them before changing one.

## A new game

```sh
node tools/new-game.mjs ../pipes-game --app pipes --title Pipes --desc "Connect the pipes: no ads, works offline"
cd ../pipes-game && git init && node --test test/*.test.js && npm start
```

Then: translate `public/lang/*.js` and `public/manifest.*.webmanifest` (they start in English), draw the icons
(`public/icons/`, maskable: keep the picture inside the middle 80 %), replace the placeholder in `public/client.js`.

## How a game uses the kit

The game keeps a copy of the kit (`public/kit/` and the files of `shared/`) and `kit.lock.json` with its version and
hashes. The copy is not edited in the game — `test/kit.test.js` fails if it is. A change to the shell is made here,
released as a tag, and synced into each game when that game wants it:

```sh
node tools/kit-sync.mjs ../game-kit --ref v0.2.0   # in the game
node --test test/*.test.js && node tools/release.mjs <next version>
```

A game's own words go into `public/lang/<code>.js` (every language, exactly the keys of `en.js`); the shell's words
are `kit.*` and `lang.*` and live here. Versions: `node tools/release.mjs X.Y.Z` writes `public/version.js`,
`public/sw.js` and `package.json` and the offline file list; `--assets` only the list.

## Checks

```sh
node --test test/*.test.js                       # the kit: a game from the template passes its tests, the tools work
pwpy e2e/shell.py <game dir>                     # a game's shell in Chromium: offline, update, iPhone window, 13 languages
```

`e2e/shell.py` writes screenshots to `~/tmp/e2e/<game>/`. Headless Chromium says nothing about a phone's frame times
or its frosted status bar: those are checked on the phone (`?perf`).

## Releasing the kit

Bump `VERSION`, note the change below, tag `vX.Y.Z`. Games move to it one by one with `tools/kit-sync.mjs`.

## Changes

- `0.3.0` — for Hop: `setTracks(list)` in `kit/audio.js` — music of its own for each place of a game (a world): the
  track playing goes on until one of the new list is ready and fades into it.
- `0.2.0` — for Roll: `live`, `fxBus`, `noiseBuffer`, `level` in `kit/audio.js` (a game's own hum and wind);
  `closeTopSheet` and Escape that only closes a sheet (`kit/ui.js`); `lang=` on the language buttons; `updateWanted`
  and `checkNow` in `kit/update.js`; extra fields per frame in `kit/perf.js`; `[data-tap]` keeps quick taps from the
  double-tap guard; `langSheet({ words: false })`; the vibration switch is decided at every opening.
- `0.1.0` — the first version: taken out of Roll 0.27.0 (window, canvas, sound, updates, languages), the snake
  0.32.2 (words with arguments) and Fruit Defense 0.34.1 (the iOS 26 window below the status bar).
