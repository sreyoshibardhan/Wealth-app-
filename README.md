# Pocketful Wealth · client app prototype

A clickable prototype of the Pocketful Wealth client mobile app, built from the Phase 1 screens of the
"Wealth App — Client Mobile Flow" design canvas. These are designed screens with sample data; nothing here
is a live product.

What's in it: 82 screens in 9 sections:

- sign-up and log in, including log in with a Pocketful account;
- linking mutual funds through MFCentral QR;
- Finvu account linking and the credit report;
- the first visit and the plan: four short steps, then a mutual fund plan drafted by AI and approved by the RM (with their EUIN), the client's checks before starting (KYC, nominee, autopay), what Pocketful earns, and one OTP to start; PMS and AIF are pitched for money beyond the goals and booked as a slot with the RM;
- the portfolio tabs;
- goals after the plan: tracking, what-if sliders and adding a goal, plus portfolio health;
- the RM app (internal): approving AI plans and PMS/AIF leads;
- app themes: Classic, Emerald Vault, Ascend and Noir. Pick one from the dropdown at the top of Home or in Profile › App theme, tap Apply, and every screen switches (saved in the browser; css/themes.css and js/theme.js);
- inbox, recommendations, explore and profile;
- buying and selling mutual funds, PMS and AIF.

`index.html` lists every screen. Tap inside a screen to follow the flow the way a client would. In the app
screens the bottom tab bar (Portfolio, Explore, Inbox) always stays on screen, back buttons return to the screen
you came from, and the grid button beside the theme button in the Home header brings you back to the list.

The prototype remembers where the client is in the journey (before a plan, plan ready but not started, plan started) on this device, so shared buttons like Portfolio and the Goals tab open the screen that fits that moment. "Start from the welcome screen" on the index begins again.

## Deploy on Vercel

It's a plain static site with no build step.

1. In Vercel, choose **Add New… → Project** and import this repository.
2. For **Framework Preset**, pick **Other**. Leave the build command empty and the output directory as the
   repository root.
3. Click **Deploy**.

Once the project is connected, every push to `main` redeploys the site on its own.

To preview it locally instead, run `python3 -m http.server` in this folder and open http://localhost:8000.

## Updating from the design canvas

The canvas isn't connected to this repository, so design changes don't arrive here by themselves.

To update the site:

1. Export the canvas project folder. That's the folder with `canvas.json` and the `*.dc.html` screens.
2. Run:

   ```
   python3 tools/build_prototype.py <exported project folder> . --thumbs
   ```

   `--thumbs` refreshes the index thumbnails. It needs `pip install playwright` and `playwright install chromium`.
3. Commit and push.

## Layout

| Path | What it is |
|---|---|
| `index.html` | Screen index, grouped by canvas section |
| `*.dc.html` | One page per screen. The file names match the canvas, so links between screens work as designed |
| `js/screen-runtime.js` | Small renderer for the screen templates, with taps, inputs and state |
| `css/prototype.css` | The frame around each screen, and the index |
| `css/fonts.css`, `fonts/` | Figtree, self-hosted (SIL Open Font License, see `fonts/OFL.txt`) |
| `assets/` | Pocketful logo and index thumbnails |
| `tools/build_prototype.py` | Rebuilds the site from a canvas export. It isn't deployed (see `.vercelignore`) |
