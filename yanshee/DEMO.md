# Live demo with the Yanshee - step by step

Everything runs from one page: the **demo control panel**.

## The day before
- Charge the robot fully.
- Run one complete rehearsal with these steps.
- Print `docs\consent_form.html` if volunteers take part.

## 30 minutes before
1. Robot on the platform, switched on, **awake**, on the charger if possible.
2. Laptop on the **same Wi-Fi as the robot** (the lab router, NOT the phone hotspot).
3. The phone that shows the dashboard: same Wi-Fi, **mobile data off**.
4. Close other heavy programs on the laptop.

## Start the panel
Double-click **`demo.bat`** in `C:\Users\Ar\Downloads\procta_yanshee\procta_yanshee`.
The panel opens at **http://localhost:8080**. Keep the black window open; closing it ends the demo.

## On the panel, top to bottom (the Steps list ticks off as you go)
1. **Find robot** - it finds the robot by itself (it also tries this at start-up).
2. **Check robot** - the head turns left / centre / right; "Robot checked" turns green, battery shown.
3. **Start dashboard** - a QR code appears on the right: scan it with the phone and keep that page open.
4. Choose **minutes** (5 is good for a demo; 0 = until you press Stop) and **head mode** (**static** is the
   safest), then **Start session**. The robot's video window opens; the live picture also shows on the panel.
   - The students sit and face their paper for the first **10 s** (calibration).
5. Show the behaviours:
   - **Phone** in the hand, looking at it, for ~5 s -> a phone alert.
   - **Head** turned to the neighbour and held ~6 s, or 3 quick looks within 30 s -> a head-turn alert.
   - A **short glance** (under 1 s) -> no alert: this is the point of PROCTA vs a basic detector.
   Each alert appears on the panel (Alerts) and on the phone (3 pictures + reason). Tap **OK** or **Ignore**.
6. **Stop session** (or wait for the time to run out). The panel shows the check result (OK / WARN / REDO).
7. **Make report** -> **Open report**: B0 vs PROCTA comparison, alert timeline and evidence frames.

## If something goes wrong (the panel shows a red banner)

| What you see | Do this |
|---|---|
| "robot does not answer" | Wake the robot (button / touch the head), check the Wi-Fi, press **Find robot** |
| "No camera frames from the robot" | Wake the robot; the session continues by itself when frames come back |
| Session looks wrong / you want to start over | **Restart session** (the old one is saved) |
| Phone shows an old session / wrong QR | Stop the session, **New dashboard session (new QR)**, scan again |
| Phone can't open the dashboard | Phone on the same Wi-Fi as the laptop, mobile data off; allow Python in the Windows firewall |
| Nothing reacts on the panel | Is the black demo.bat window still open? Double-click demo.bat again |
| Hands / phones not visible | Students 1.5-3 m from the robot; robot higher; good light |

## What gets saved
Each session: `sessions\<name>_<time>\` (video, alerts, observations, health, report). Phone decisions:
`dashboard_sessions\`. Nothing is lost by Stop or Restart.
