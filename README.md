# SOS My Feed

**English** | [한국어](README.ko.md)

[![Release](https://img.shields.io/github/v/release/sosmyapp/sos-my-feed)](https://github.com/sosmyapp/sos-my-feed/releases/latest)
[![CI](https://github.com/sosmyapp/sos-my-feed/actions/workflows/ci.yml/badge.svg)](https://github.com/sosmyapp/sos-my-feed/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

Too many tabs? A reader for the **RSS and Atom feeds of the news sites and blogs you follow**,
running on your own machine. Subscribe to a feed, see every new article in one list, and read
an article inside the app, page by page.

![My feed in SOS My Feed: the articles of three feeds in one list, newest first](docs/images/feed.png)

Part of the SOS series, next to [SOS My Language](https://github.com/sosmyapp/sos-my-language).

## Features
- **Popular feeds to start from**: 593 feeds in all 19 languages of the pages: well-known news sites by topic (top stories, world, business, technology, science, sports, culture), among them the English editions of outlets from Europe, Korea, Japan, and elsewhere (DW, Yonhap, Nikkei Asia, …). Each was checked to be readable in the app: sites behind a paywall, or refusing the app, are left out. Pick a language and your interests, tick the feeds, and subscribe to them in one go, without copying an address.
- **Feeds recommended for you**: behind the popular feeds is a directory of about 6,500 readable feeds in the 19 languages, news sites, magazines, newsletters, and personal blogs, by topic. Say what you like to read, and the AI model set up in Settings recommends feeds from it, each with why. Without a model, list them all by topic, or search them.
- **One list for everything you follow**: the articles of every feed, newest first, or those of one feed, with how many of them you have not read yet. Show only the unread ones, or mark them all as read at once. New articles come in on their own while the app is open.
- **Reading in the app, like a book**: an article opens as its text and pictures, without the page's scripts, ads, or menus, in the manner of the [Re:Leaf](https://github.com/gyedongjeon/releaf) reader: pages instead of scrolling, one or two at a time, turned with a tap on either side. Select a word to look it up in Wiktionary or on Google, or, with an AI model of your choice, have it explained in its sentence; keep it in **My words** with its sentence. YouTube and Vimeo videos play in the reader; any article, and any other video, opens on the site's own page with one click.
- **Pages without a feed, too**: keep any article in **My library** by its address, and read it in the same reader, even after it is gone from its site.
- **Paper to your taste**: six background colors, and the text size, line spacing, and margins you choose.
- **Yours to keep**: the subscriptions, their articles, and your settings are stored in a file on your computer. There is no account and no server besides the one the app runs for itself. Opening Settings loads the list of the other SOS apps from sosmy.app, which says nothing about you but, like any request, shows it your IP address.
- **Pages in 19 languages**: English, Korean, Japanese, Chinese (Simplified and Traditional), Spanish, French, German, Italian, Portuguese, Polish, Russian, Ukrainian, Turkish, Vietnamese, Thai, Indonesian, Hindi, and Bengali, with a light and a dark theme.

## Install
Installers for **Apple Silicon Macs**, **64-bit Windows**, **64-bit Linux** (PC and ARM), and **Android** are attached to each
[release](https://github.com/sosmyapp/sos-my-feed/releases/latest).

### macOS

1. Download the `.dmg`, open it, and drag the app to Applications.
2. The build is not signed with an Apple developer certificate, so macOS blocks it at first. Run
   this once in Terminal, then open the app:
   ```bash
   xattr -cr "/Applications/SOS My Feed.app"
   ```
3. The first launch downloads Python and the Python packages (~20 MB of packages), so it needs
   an internet connection and can take a minute.

Nothing else has to be installed, because the app ships its own [uv](https://docs.astral.sh/uv/).

### Windows
1. Download `SOS-My-Feed-Setup-<version>.exe` and run it. It installs for your user account
   only and needs no administrator rights.
2. The installer is not signed, so Windows shows "Windows protected your PC". Choose
   **More info**, then **Run anyway**.
3. The first launch downloads the Python packages (Python itself comes with the installer).

The Windows app has not been tried by hand, only by the automated checks (the backend's tests,
the server started on the shipped Python, and the installer built). Please open an issue if
something does not work.

### Linux
For 64-bit PCs (x86-64), from the first release that lists a `.deb` or `.AppImage` file, and
for 64-bit ARM (arm64, for example Linux in a virtual machine on an Apple Silicon Mac), from the
first release that lists an `-arm64` file. Take the files for your processor:
`dpkg --print-architecture` (or `uname -m`) prints `amd64` (`x86_64`) for a PC and `arm64`
(`aarch64`) for ARM. A package for the other processor does not install: apt then says that
every library it needs "is not installable".

- **Debian, Ubuntu, and their relatives**: download `SOS-My-Feed-<version>-amd64.deb` (or
  `-arm64.deb`) and install it in a terminal with
  `sudo apt install ./SOS-My-Feed-<version>-amd64.deb` (or the `-arm64.deb`), which also installs
  the libraries it needs. Opening the file in Ubuntu's App Center may fail with only "Something
  went wrong". Open **SOS My Feed** from the applications menu.
- **Other distributions**: download `SOS-My-Feed-<version>-x86_64.AppImage` (or
  `-arm64.AppImage`), make it executable (`chmod +x SOS-My-Feed-<version>-x86_64.AppImage`), and
  run it. On Ubuntu 24.04 or later use the `.deb` instead: Ubuntu may stop the AppImage at launch
  with a sandbox error.

The first launch downloads Python and the Python packages, as on macOS. Like the Windows app,
the Linux app has been tried only by automated checks and in a container, not on a desktop by
hand. Please open an issue if something does not work.

### Android
For Android 8.0 or later on a 64-bit ARM phone, from the first release that lists an `.apk` file.

1. Download the `.apk` file on the phone and open it.
2. Android asks whether to allow installing from your browser or file manager: allow it, then install.

The Android app runs on the phone alone, without a computer. Its AI model is one
of Google Gemini, Anthropic Claude, OpenAI, or OpenRouter: LiteLLM, and with it any other provider,
does not run on Android. It offers new versions itself (see [Updates](#updates)). Its data is removed with the app
(choose **Export backup** under Settings first) and is not part of Android's backups.

### Other systems
On Intel Macs there is no installer yet; [run it from source](#run-from-source).

### Where files are kept, and uninstalling
Everything the installed app puts on disk is in one folder,
`~/Library/Application Support/SOS My Feed/` (on Windows, `%APPDATA%\SOS My Feed\`; on Linux,
`~/.config/SOS My Feed/`):

- `data/` — your subscriptions, their articles, and your settings (`app.db`)
- `venv/`, `uv-cache/`, `python/` — the Python packages and Python itself, set up on the first launch

To back up what you keep or move it to another device, use **Export backup** under Settings (see
[Moving to another device](#moving-to-another-device)). Deleting the app leaves this folder in
place, so to uninstall completely, move the app to the Trash and then delete that folder.

### Moving to another device
Under Settings → **Backup**, choose **Export backup**, copy the file to the other device, and
choose **Import backup** there. It works between the desktop and Android apps, either way.

- The file (`sos-my-feed-backup.json`) holds your subscriptions, which articles you have read,
  your words with their explanations, the library with its text, and your settings. It is not
  encrypted. The API key of the AI model is left out: enter it again on the other device.
- Importing adds to what is there and removes nothing, so the same file can be imported twice. A
  page in both libraries keeps the place where it was read further. What you removed on one
  device comes back when you import a file that still holds it.
- The articles are read from the feeds again after importing, so that needs a connection.
- The settings are replaced only if you check **Also replace the settings of this device**.

### Updates
The installed app asks GitHub for the latest release when it starts. When there is a newer one,
it offers to update: one click downloads it, replaces the app, and opens it again, with your
subscriptions and settings kept. You can also choose **SOS My Feed → Check for Updates…**, or
**Check for updates** in Settings, which also shows the version you have. Settings says what it
finds on the page, in your language, rather than in a dialog: that you have the latest version,
or which version is out, with **Update and restart** (or **Download** where the app cannot
replace itself).

- The download is checked against the SHA-256 that GitHub reports for the release file, and only
  files from this repository's releases are accepted. The app is not signed by Apple, so that
  check, not an Apple signature, is what the update relies on.
- If the app cannot replace itself (for example, it was not moved to Applications), it opens the
  download page instead.
- On Windows the app tells you about a new version and opens the download page; run the new
  installer over the old version. Your data is kept.
- On Linux it does the same: install the new `.deb` over the old one, or replace the AppImage
  file with the new one. Your data is kept.
- On Android, **Download and install** downloads the new version, checks it in the same way, and
  opens Android's own screen to install it, which also refuses a file signed with another key. The
  first time, Android asks you to allow SOS My Feed to install apps. **Check for updates** is under
  Settings. Versions up to 0.8.1 do not do this: install a newer `.apk` over them once.
- Run from source in a browser, **Check for updates** in Settings says whether there is a newer
  release, with a link to it; update the checkout with git.

Versions up to 0.2.0 were a different app (a small window around a local server, with the
subscriptions kept by the browser). They do not update themselves and their subscriptions are
not carried over: remove the old app, install the new one, and subscribe again.

## First setup
Before the first subscription, **My feed** shows **Popular feeds** in the language of the pages.
Choose another language or some interests if you like, tick the feeds (or **Select all**), and
choose **Subscribe**. Later, **Browse popular feeds** above the list shows them again.

There, with an AI model set up in Settings, write what you like to read under **Ask the AI** and
choose **Recommend**: the model picks feeds of the directory in the language chosen, and says
why. **All feeds** lists the whole directory in that language, by topic, with a search.

To follow a site that is not among them, paste the address of its RSS or Atom feed into
**Feed URL** and choose **Subscribe**. Most news sites and blogs link their feed as "RSS"; copy
that link's address.

Coming from another feed reader? Export your subscriptions there as an OPML file, then choose
**Import OPML** under Settings → Subscriptions: every feed in it is subscribed to, folders and
all, except those you follow already, and the ones that cannot be read are named. **Export OPML**
saves yours the same way, for another reader.

The pages start in your system's language where they are written in it, and in English
otherwise. Your language (that of the pages, and of words explained by an AI model) and the
theme (system, light, or dark) can be changed under Settings.
English and Korean were written by hand; the other languages were translated by AI and have not
been checked by a native speaker, so a text may read a little oddly (corrections are welcome).
Messages of the backend's errors and the dialogs of the desktop app are in English.

Optionally, an AI model can explain the words you look up. Under Settings → **AI model**, choose
a provider (Google Gemini, Anthropic Claude, OpenAI, OpenRouter, or another that
[LiteLLM](https://docs.litellm.ai/docs/providers) supports), a model, and paste your API key, then
**Save and test**. The key is stored only in the app's database on your device and is sent only
to that provider, with the word and its sentence (or, to recommend feeds, what you wrote you like
to read and the feeds of the directory it chose from). Without a model, a word is looked up in
Wiktionary or on Google instead, and can still be saved to **My words**.

## How it works
![An article open in the reader of SOS My Feed: two pages side by side on sepia paper, with the menu at the bottom](docs/images/reader.png)

- **My feed** lists the articles of every feed by date, newest first; the buttons above the
  list show one feed only. **Refresh** reads every feed again and takes the entries it holds now
  (up to 100 per feed). A feed that cannot be read keeps the entries it had and is named.
  The app also refreshes on its own when it opens and then every 30 minutes while it is open;
  **Settings** changes the interval (15 minutes to 3 hours) or turns it off. Such a refresh says
  nothing unless it has to, and waits for its next turn while something else is loading.
- An article counts as read once it is opened, in the reader or on its site. The dot beside it
  marks it read or unread by hand, and **Mark all as read** marks every article shown. An article
  stays read through refreshes until it leaves its feed; if it comes back later, it is unread.
- Selecting an article opens it in the reader. The backend fetches the page without running its
  scripts and takes its text (paragraphs, headings, and quotations), its pictures with their
  captions, and its videos, and the reader lays them out in pages. When the page cannot be read
  (it is gone, needs a login, or builds its text with JavaScript), the reader shows the summary
  the feed gave.
    - **Pictures** are read by the backend too, like the article (only JPEG, PNG, GIF, WebP, and
      AVIF), so the reader's pages load nothing from the sites themselves. A picture keeps to one
      page; when an article shows none, the picture the page gives for sharing leads it.
    - **Videos**: a YouTube or Vimeo video plays in the reader once its button is pressed
      (YouTube's privacy-enhanced player, which loads nothing until then). A video the site plays
      with its own player, as BBC's, has a button that opens it on the article's page.
- **The address of a site, rather than of its feed**: when the address typed in **Feed URL** is a
  page that names its feed (in a `<link rel="alternate">` of type RSS or Atom, as browsers and
  feed readers find it), the app subscribes to that feed, the first the page names.
- **A page that has no feed**: when the address typed in **Feed URL** is not a feed the app can
  read, and names none, it offers **Read the page**, which opens the page in the same reader, under the title the
  page gives for sharing (or else its own `<title>`), and **Save to my library**.
- **My library** keeps pages from no feed, newest first: save one there by its address, or from
  the offer above. A page is kept with its text as it was when it was saved, so it can still be
  read after it has changed or gone, or with no connection (its pictures are still loaded from
  the site). It counts as read once opened; the dot beside it marks it read or unread, and ✕
  removes it. A page opens again where you left it, at the same place through its text even when
  the text size or the window has changed the number of pages.
    - **Sharing a page with the app**: on Android, **Share** a link from the browser or any other
      app and choose SOS My Feed. On the desktop, drag a link onto the window. Either way, the page
      is kept in **My library** and opens in the reader; if it is kept already, it just opens.
    - **Browsing inside the app** (desktop and Android apps): type an address under **My library** and choose
      **Open**. The page opens inside the window under a bar with back, forward, reload, and the
      address. **Read** opens the article of the page shown in the reader; the bookmark keeps it in
      **My library**; the arrow opens it in your browser. The pages browsed have their own storage,
      apart from the app's, are given no permissions, and cannot reach the app. On Android, the back button goes
      back in the browser first.
- The icon beside each article in the list, and **Open the original page** in the reader's menu,
  open the article's page on the site: in the desktop and Android apps, in the browser inside the
  app (the reader closes to show it), and elsewhere in your browser. To have them open in your
  browser in the apps too, turn off **Open original pages inside the app** in **Settings**.
- **Looking up a word**: select a word or a short phrase in an article (drag over it, double-click
  it in the middle of the page, or hold it on a touch screen) and a card next to it opens it in
  Wiktionary, in the language of the pages, or searches Google for its meaning, in your browser.
  The page is not turned; Escape or a tap beside the card puts it away.
  With an AI model set up, the card also shows what the word means in its sentence, in the
  language of the pages: its dictionary form (or the phrase it is part of, such as "give up"), its
  pronunciation and part of speech, and the sentence translated. A word is explained once in each
  sentence and language; the explanation is kept and shown again in **My words**.
- **My words**: **Save to my words** on that card keeps the word with the sentence it stood in
  and the article it came from (pressed again, it takes the word off). **My words** in the top
  menu lists them, newest first, with the word marked in its sentence and a link to the article;
  ✕ removes one; **Explain** asks the model about a word saved before it was set up. The list is kept in the app's database, apart from the feeds, so a word stays
  after its article has left its feed.
- **Turning pages**: tap or click the left or right fifth of the window, or use the arrow keys,
  Page Up and Page Down, or the space bar. In the Android app the volume keys turn pages too
  (down for the next, up for the previous); turn this off in **View settings** to change the
  volume instead. A tap in the middle shows or hides the menu at the
  bottom, which has the page number, buttons for the previous and next page, and:
    - **View settings**: the background color (white, sepia, mint, forest, gray, dark), the text
      size, the line spacing, the vertical and horizontal margins, and whether one page or two
      side by side are shown. Two pages need a window at least 720 pixels wide; a narrower one
      shows one page. The choices are saved.
    - **Open the original page**: the article's page on the site, in your browser.
    - **Save to my library** (the bookmark): keeps the article in **My library** under its title,
      with its text as it is now, to read again after it has left its feed. Pressed again, it
      takes it out.
    - **Download as Markdown**: saves the article's text as a `.md` file named by the date and
      the title, with the title, address, and date in a front matter. Pictures are linked by
      their addresses on the site, and videos by a link.
    - **Close**, as does the Escape key.
- The first article opens with a short guide to these, until it is finished or "Don't show
  again" is ticked.
- **Recommending the app**: **Recommend this app** under Settings copies a link to the app's page on
  [sosmy.app](https://sosmy.app/feed/) in your language. The link carries `utm_` parameters that
  tell the site's analytics the visit came from the app; nothing in it says who shared it, and
  copying it sends nothing.
- **Other SOS apps**: Settings also shows the other apps of the series, in your language. The
  backend reads the list and the icons from `https://sosmy.app/api/v1/apps/<locale>.json`, once per
  language until the app is closed, so a new app appears without an update of this one. The request
  carries no cookies and no identifier, only the app's name. Without a connection the section is
  left out. The links carry the same kind of `utm_` parameters, with `utm_campaign=app_list`.
- **Settings** lists the subscriptions, with **Unsubscribe** for each, and credits the open-source work the app is built with.
- The backend reads only public `http` and `https` addresses: an address on your own network or
  machine is refused, so a feed cannot be used to reach what is not on the internet.

## Run from source
You need [uv](https://docs.astral.sh/uv/) and Node.js 22.12 or later. Run the backend and
frontend in separate terminals, then open http://localhost:5173.

```bash
# Backend (http://127.0.0.1:8000)
cd backend
uv run uvicorn app.main:app --reload
# or, with a model and key from backend/.env.local (copied from backend/.env.example):
uv run --env-file .env.local uvicorn app.main:app --reload

# Frontend (http://localhost:5173)
cd frontend
npm install
npm run dev
```

### Desktop app
The desktop app is an Electron window that starts and stops the backend for you.

```bash
cd desktop
npm install
npm run dev    # run from this checkout, using backend/data
npm run dist   # build the installer for this system in desktop/release/ (the .dmg on a Mac)
```

`npm run dist` first downloads the uv release pinned in `desktop/scripts/fetch-uv.mjs` (checked
against its SHA-256) into `desktop/vendor/`, to bundle it into the app, so the built app needs
nothing else installed. Releases are built and published by GitHub Actions when a version tag is
pushed; see [docs/git-workflow/versioning.md](docs/git-workflow/versioning.md).

On Linux it builds an AppImage and a Debian package for the processor of the machine it runs on
(x64 or arm64, next to the uv fetched for it); their files are named `sos-my-feed`, since
Chromium's sandbox cannot start the app from a folder with spaces in its name (`/opt/SOS My Feed`).

The packaged app keeps its files in `~/Library/Application Support/SOS My Feed/`; see
[Where files are kept, and uninstalling](#where-files-are-kept-and-uninstalling).

### Android app
The Android app needs the Android SDK (platform 36), Java 17 or later, and Python of the version in
`backend/.python-version`. Build the frontend first.

```bash
npm --prefix frontend run build
cd android
./gradlew assembleDebug       # app/build/outputs/apk/debug/app-debug.apk
./gradlew testDebugUnitTest   # unit tests
```

It is built for 64-bit ARM; add `-Pabi=x86_64` for an emulator on an Intel computer.

## Tests
```bash
cd backend && uv run pytest     # API and logic, against a temporary data folder
cd frontend && npm test         # unit tests (Vitest)
cd desktop && npm test          # unit tests (Vitest)
```

The backend tests never reach the network: feeds and articles are read from fixtures, and the
AI model is mocked. A few tests ask a real model (Gemini by default, or `LLM_MODEL`); they run
only when asked for, with a key:

```bash
cd backend && uv run --env-file .env.local pytest -m live
```

In CI they run in a job of their own, with the `GEMINI_API_KEY` secret of the repository.

One more test reads articles in Chrome against the built frontend and the real backend, since
turning pages depends on the browser's layout:

```bash
(cd frontend && npm run build)
uv run --project backend --with playwright==1.58.0 python frontend/tests/article_reader.py
```

Opening a pull request into `main`, and every later push to it, runs all of these, the frontend
build, the desktop type check, and builds of the Windows installer and the Linux packages
(`.github/workflows/ci.yml`).

## Adding a language for the pages
The texts of the pages are in `frontend/src/i18n/`: `en.ts` has every text by a key, and a file
for each other language (`ko.ts`, `ja.ts`, `zh-Hans.ts`, ...) the same keys in that language.

1. Copy `ko.ts` to a file named by the language's code and translate the values. `{name}` is
   filled in and must be kept.
2. Add the language to `LANGUAGES` in `frontend/src/languages.ts` (its code, its own name, and
   the browser language tags it stands for), list the file in `frontend/src/i18n/index.ts`, and
   allow its code in `Settings` of `backend/app/routes/settings.py`, `LANGUAGE_NAMES` of
   `backend/app/settings.py`, and the directory of feeds (`backend/app/directory/`: a module of
   its feeds, its code in `LANGUAGES`, and in `routes/directory.py`).
3. Run the tests. TypeScript refuses a file that lacks a key, and
   `frontend/src/i18n/files.test.ts` checks that every language has its file, with every text
   and the names to fill in.

A page must not contain a fixed text: use `t('key')`.

## Structure
- `backend/` — FastAPI app. Everything it stores lives in `backend/data/` (git-ignored): the SQLite file `app.db` (subscriptions, their articles, settings, the AI model and its key, and the saved words with their explanations).
  `app/directory/` is the directory of feeds the app knows, a module for each language: about
  6,500 news sites, magazines, newsletters, and blogs (personal ones too), each with its topics
  and a line on what it is about. The popular feeds are those marked `featured`. Each feed's newest articles were found readable in the reader;
  `uv run python scripts/check_directory.py` reads them again (or candidates, with `--new`) and
  names those that can no longer be read, behind a paywall, refusing the app, or gone.
- `frontend/` — Vue 3 app; `src/catalog.ts` asks the backend for the feeds of its directory, the popular ones, all of them, or those the model recommends (`backend/app/recommendations.py`); `src/i18n/` holds the texts of the pages in each language they are written in; `/api` requests are proxied to the backend by Vite. Once built (`npm run build`), the backend serves it too, so http://127.0.0.1:8000 alone runs the whole app.
- `desktop/` — Electron shell that starts the backend and shows the app in a window.
- `android/` — Android app (Kotlin): a WebView shows the built frontend, and Python in the app (Chaquopy) runs the backend's modules through `backend/app/bridge.py`, without FastAPI and without a port.

Built with FastAPI and SQLite (backend), Vue 3, TypeScript, Vite, Pinia, and Tailwind CSS + daisyUI
(frontend), Electron (desktop), and Kotlin with Chaquopy (Android). See [AGENTS.md](AGENTS.md) for the working agreement and Git workflow.

## License
[MIT](LICENSE). Third-party work shipped in the built app — the libraries and the heading font,
Bricolage Grotesque (SIL Open Font License 1.1) — is credited in
[frontend/public/THIRD_PARTY_NOTICES.txt](frontend/public/THIRD_PARTY_NOTICES.txt), which is also served by the app at
`/THIRD_PARTY_NOTICES.txt` and linked from **Open source** under Settings.
