import os
import tempfile
import unittest
from pathlib import Path

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        os.environ["DATABASE_PATH"]=str(Path(self.tmp.name)/"test.db")
        from app.config import settings
        settings.database_path=os.environ["DATABASE_PATH"]
        from app.database import init_db
        init_db()

    def tearDown(self):
        self.tmp.cleanup()

    def test_session_round_trip(self):
        from app.database import save_session,get_session,list_sessions
        payload={"request":{"idea":"A test startup idea"},"approval":{"approved":False}}
        save_session("test-id","A test startup idea","running",payload)
        row=get_session("test-id")
        self.assertEqual(row["status"],"running")
        self.assertIn("test-id",[x["session_id"] for x in list_sessions()])

    def test_event_log(self):
        from app.database import log_event,get_events
        log_event("test-id","Validation Agent","completed","done")
        events=get_events("test-id")
        self.assertEqual(events[0]["status"],"completed")

if __name__=="__main__":
    unittest.main()
