import os, tempfile
os.environ["STUDYBUDDY_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")
