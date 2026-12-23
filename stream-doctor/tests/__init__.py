import os
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.dont_write_bytecode = True
folder = tempfile.TemporaryDirectory(prefix="stream-doctor-test-")  # removed when the tests end
os.environ["STREAM_DOCTOR_DATA"] = folder.name
