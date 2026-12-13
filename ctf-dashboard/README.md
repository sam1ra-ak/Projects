# CTF Dashboard

A practice Capture the Flag platform that runs entirely in the browser: one HTML file, no build step, no server.

Built by Samira Akram, based on the challenge suite she developed as a CTFd content intern.

## Features

- **30 challenges in 6 categories:** Warm ups, Cryptography, Web, Reverse engineering, Networking and Forensics. Points depend on difficulty: easy 10, medium 20, hard 30.
- **Interactive labs:** a client-side login, cookie tampering, robots.txt discovery, SQL injection, JWT `alg: none` forgery, an ltrace'd password checker and a netcat session.
- **Flags:** submitted as `CTF{...}`, not case-sensitive. Each challenge allows 3 attempts, then locks until an instructor unlocks it.
- **Players:** sign in with a name only, so several students can share one lab computer. There's a leaderboard of everyone who has played in that browser.
- **Instructor view:**
  - Protected by a passcode, stored as a salted PBKDF2-SHA256 hash.
  - Five wrong tries lock sign-in for 5 minutes.
  - Shows each player's progress, with buttons to unlock challenges or reset a player.
  - Lists the hardest challenges and an attempt log.
  - Can copy all results as CSV for Excel or Google Sheets.
- **Themes:** light and dark, following the system setting.

## Put it live with GitHub Pages

1. Copy this `ctf-dashboard` folder into your `Projects` repository and push it:

   ```bash
   cd Projects
   cp -r /path/to/ctf-dashboard .
   git add ctf-dashboard
   git commit -m "Add CTF dashboard"
   git push
   ```

2. On GitHub, open the repository and go to **Settings → Pages**.
3. Under **Build and deployment**, choose **Deploy from a branch**. Pick your main branch (usually `main`) and the `/ (root)` folder, then press **Save**.
4. After a minute or two the dashboard is live at:

   ```
   https://<your-username>.github.io/Projects/ctf-dashboard/
   ```

   GitHub shows the site's base address at the top of the Pages settings once it's published. Add `ctf-dashboard/` to the end of it.

If your repository is private, GitHub Pages needs a paid plan (Pro, Team or Enterprise). On a free account, make the repository public first.

The empty `.nojekyll` file tells GitHub Pages to serve the files as they are, without running Jekyll.

## Try it locally

Web Crypto, which checks flags and the instructor passcode, only works on `https://` or `localhost`. Opening the file directly may not work in every browser, so serve it instead:

```bash
cd ctf-dashboard
python3 -m http.server 8000
# open http://localhost:8000
```

## First use in class

Open **Instructor sign-in** on the start screen and set the instructor passcode on each lab computer **before students arrive**. Until a passcode is set, whoever opens that panel first gets to choose it.

## Limitations

- **Progress is kept per browser.** Everything is saved in the browser's `localStorage`. Each computer and browser has its own players, scores and passcode, and nothing is sent anywhere.
- **The answers are in the page.** Flags are stored as SHA-256 hashes, but a determined student can still read the challenge logic in the page source. Use it for practice, not graded competitions.
- **The instructor lock is browser-side only.** Someone who clears the site's data removes the passcode, but that also erases all players' progress. Real accounts and tamper-proof scoring need a server, such as a Django backend with hashed passwords.
- **It needs an internet connection for fonts.** The page loads two Google Fonts, Outfit and JetBrains Mono. Without a connection it falls back to system fonts and still works.

## Files

| File | Purpose |
| --- | --- |
| `index.html` | The whole app: markup, styles, challenge data and script |
| `.nojekyll` | Makes GitHub Pages serve the folder as-is |
| `README.md` | This file |
