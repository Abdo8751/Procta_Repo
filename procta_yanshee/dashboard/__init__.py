"""PROCTA phone dashboard (from the original PROCTA): the invigilator follows one exam session on their phone
(scan a QR code), sees each B2/B3 alert with 3 evidence frames and taps OK or Ignore (false alarm).

  python -m procta_yanshee.dashboard --session "Room B204"   server + QR code (__main__.py)
  procta_yanshee.dashboard.yanshee.YansheeDashboard          used by launch.py to send the alerts
  python decision_summary.py                                 % OK / % Ignore, false alarms per hour
"""
