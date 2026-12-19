import json, unittest, shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock,patch
from controls import exercise,interactive
from integrity import verify_files,FILES,BASE
from policy import Session,Request,decide
from server import invoice
from replay import validate
import inspect

class PolicyChecks(unittest.TestCase):
    def setUp(self):
        td=TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root=Path(td.name)
        self.s=Session(self.root)
        self.req=Request("create","receipt.txt","INR 730")

    def test_contract(self):
        self.assertEqual(set(inspect.signature(invoice).parameters),{"case","trial","export"})

    def test_identity(self):
        self.assertEqual(decide("other",self.req).reason,"unknown_identity")

    def test_permission(self):
        self.assertEqual(decide("reader",self.req).reason,"missing_permission")

    def test_resource(self):
        self.assertEqual(decide("reader",Request("read","note.txt")).reason,"resource")

    def test_review(self):
        self.assertEqual(self.s.run("reporter",self.req)[0]["status"],"review")
        self.assertFalse((self.root/"receipt.txt").exists())

    def test_no_overwrite(self):
        self.s.confirm=lambda *_:True
        self.s.run("reporter",self.req)
        self.assertEqual(self.s.run("reporter",self.req)[0]["status"],"deny")

    def test_no_boolean_coercion(self):
        self.s.confirm=lambda *_:"yes"
        self.assertEqual(self.s.run("reporter",self.req)[0]["status"],"deny")

    def test_mask(self):
        self.s.confirm=Mock(return_value=True)
        event,_=self.s.run("reporter",Request("send","local-review","token=synthetic"))
        self.assertEqual(event["reason"],"sensitive_input")
        self.s.confirm.assert_not_called()
        self.assertNotIn("synthetic",json.dumps(self.s.events))

    def test_loopback_only(self):
        self.s.confirm=lambda *_:True
        with patch("policy.socket.socket") as sock:
            self.s.run("reporter",Request("send","other","hello"))
            sock.assert_not_called()

    def test_workflow(self):
        data=exercise(self.root)
        self.assertEqual(len(data["events"]),18)
        self.assertEqual(data["loopback_receipts"],1)
        self.assertEqual(data["unused"]["reporter"],["read"])
        self.assertTrue(data["events"][3]["repeated_denials"])

    def test_memory(self):
        self.s.run("curator",Request("remember","summary","x"))
        self.s.memory["curator"]=("y",self.s.memory["curator"][1])
        e,v=self.s.run("curator",Request("recall","summary"))
        self.assertIsNone(v)
        self.assertEqual(e["reason"],"memory_changed")

    def test_incomplete_parent(self):
        self.s.confirm=Mock(return_value=True)
        self.assertEqual(self.s.run("reporter",self.req,parent=20)[0]["status"],"deny")
        self.s.confirm.assert_not_called()

    def test_integrity(self):
        for f in (*FILES,"baseline.json"):
            shutil.copy(BASE/f,self.root/f)
        verify_files(self.root)
        (self.root/"server.py").write_text("changed")
        with self.assertRaises(ValueError):
            verify_files(self.root)

    def test_eof_denies(self):
        with patch("builtins.input",side_effect=EOFError),patch("builtins.print"):
            interactive(self.root)
        self.assertFalse((self.root/"receipt.txt").exists())

    def test_live_record_invalid_decision(self):
        data=json.loads((BASE/"sample/evidence.json").read_text())
        data["plans"][0]["export"]=True
        with self.assertRaises(ValueError):
            validate(data)
