# CTF Dashboard

A practice Capture the Flag platform that runs entirely in the browser: one HTML file, no build step, no server.

Built by Samira Akram, based on the challenge suite she developed as a CTFd content intern.

## Features

- **30 challenges in 6 categories:** Warm ups, Cryptography, Web, Reverse engineering, Networking and Forensics. Points depend on difficulty: easy 10, medium 20, hard 30.
- **Interactive labs:** a client-side login, cookie tampering, robots.txt discovery, SQL injection, JWT `alg: none` forgery, an ltrace'd password checker and a netcat session.
- **Flags:** submitted as `CTF{...}`, not case-sensitive. Each challenge allows 3 attempts, then locks until the admin unlocks it.
- **Accounts:** players register with a full name, username, password (8+ characters) and a security question, and can reset a forgotten password with that question.
  - Passwords and security answers are stored only as salted PBKDF2-SHA256 hashes (210,000 iterations), never as plain text.
  - Five wrong passwords or answers lock that account for 5 minutes.
  - There's a leaderboard of everyone registered in that browser, showing usernames only.
- **Admin:**
  - The admin account is created once per browser from **First time here? Set up the admin account** on the login screen. Its password needs 10+ characters, and there's no default admin password.
  - The admin sees each player's progress, can unlock challenges or reset a player's progress, and sees the hardest challenges and an attempt log.
  - The admin can copy all results as CSV for Excel or Google Sheets. The CSV never includes passwords or security answers.
- **Themes:** light and dark, following the system setting.

## Put it live with GitHub Pages

1. Unzip `ctf-dashboard.zip` into your `Projects` repository and push it.

   **Windows (Command Prompt):**

   ```bat
   cd C:\Users\<you>\Desktop\Projects
   tar -xf "%USERPROFILE%\Downloads\ctf-dashboard.zip"
   dir /a ctf-dashboard
   git add ctf-dashboard
   git commit -m "Add CTF dashboard"
   git push
   ```

   **macOS / Linux:**

   ```bash
   cd ~/Projects
   unzip ~/Downloads/ctf-dashboard.zip
   git add ctf-dashboard
   git commit -m "Add CTF dashboard"
   git push
   ```

   Check that the hidden `.nojekyll` file came along: `dir /a ctf-dashboard` on Windows, or `ls -a ctf-dashboard` elsewhere.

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

Web Crypto, which checks flags and passwords, only works on `https://` or `localhost`. Opening the file directly may not work in every browser, so serve it instead:

```bash
cd ctf-dashboard
python -m http.server 8000      # on macOS/Linux you may need: python3 -m http.server 8000
# then open http://localhost:8000
```

## First use in class

On each lab computer, open the dashboard and choose **First time here? Set up the admin account** **before students arrive**. Until an admin exists in that browser, whoever opens that link first becomes the admin. Once one exists, the link disappears.

## Limitations

- **Accounts are kept per browser.** Everything is saved in the browser's `localStorage`. Each computer and browser has its own accounts, scores and admin, and nothing is sent anywhere. A student who registers in the lab can't log in from home.
- **The answers are in the page.** Flags are stored as SHA-256 hashes, but a determined student can still read the challenge logic in the page source. Use it for practice, not graded competitions.
- **Security is browser-side only.** The hashing protects passwords if someone reads the stored data, but anyone with DevTools on that computer can edit or wipe it. Clearing the site's data removes every account, the admin included. Shared accounts across devices and tamper-proof scoring need a server, such as a Django backend.
- **It needs an internet connection for fonts.** The page loads two Google Fonts, Outfit and JetBrains Mono. Without a connection it falls back to system fonts and still works.

## Files

| File | Purpose |
| --- | --- |
| `index.html` | The whole app: markup, styles, challenge data and script |
| `.nojekyll` | Makes GitHub Pages serve the folder as-is |
| `README.md` | This file |
