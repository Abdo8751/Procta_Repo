Tests that run without a robot or YOLO:
  python -m pytest tests
fakes/ holds a fake YanAPI (with the real URL bug), a fake ultralytics and a fake MJPEG camera, used to
test the whole launcher on a PC. In PowerShell:
  terminal 1:  python tests/fakes/mjpeg_server.py 8000
  terminal 2:  $env:PYTHONPATH=".;tests\fakes;tests\fakes\vendor"
               python launch.py --ip 127.0.0.1 --check
               python launch.py --ip 127.0.0.1 --name faketest --scan static --minutes 2
               python tests/gt_from_markers.py sessions\faketest_<time>
               python replay.py sessions\faketest_<time> --configs B0 B1 B2 B3
               python evaluate.py sessions\faketest_*
               Remove-Item Env:PYTHONPATH      # IMPORTANT: otherwise the fake ultralytics hides the real one
(In cmd.exe use  set PYTHONPATH=.;tests\fakes;tests\fakes\vendor  and  set PYTHONPATH=  instead.)
