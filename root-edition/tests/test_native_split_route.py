"""Native CARD owns idle and profiles even when SAM Home opens Overlay."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'runtime'), str(ROOT)]
import device_adapter as d
import intent_runtime as runtime
import profile_recovery as recovery
import transport
from profile_plan import STOCK, snapshot
from test_root_runtime_profile_plan import response
from test_root_runtime_profile_recovery import Model

CARD = 'click.cytv.root.home'
OVERLAY = runtime.SPLIT_OVERLAY


class NativeSplitTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        for override in (patch.multiple(d, STATE=root, EXPECTED_UID=os.getuid(),
                              APPLICATIONS=root/'apps/usr/palm/applications',
                              TARGET=root/'profile', FAILSAFE=root/'failsafe', CANDIDATE=CARD),
                         patch.object(recovery,'CANDIDATE',CARD),
                         patch.object(transport,'CANDIDATE',CARD)):
            override.start()
            self.addCleanup(override.stop)
        (d.STATE/'profile-trial.lock').touch(0o600)
        for app, leaf in ((CARD,'appinfo.json'),(OVERLAY,'appinfo.json'),
                          (OVERLAY,'index.html'),(OVERLAY,'split-overlay.js')):
            path = d.APPLICATIONS/app/leaf
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text('fixture')
        self.record = dict(ribbon=True,stamp=runtime.split_stamp())
        route = recovery.prepare(response(),STOCK,CARD)
        d.TARGET.write_bytes(recovery.journal_payload(route))
        st = d.TARGET.stat()
        route.update(transaction='tx',candidate_identity=dict(device=st.st_dev,inode=st.st_ino))
        d.save(route)
        self.coordinator = runtime.Coordinator(runtime.Store(root))
        self.coordinator.write_binding(dict(version=1,generation=1,token='token',
                                             transaction='tx',restored=False))
        self.intent = dict(enabled=True,phase='active',boot='b')

    def test_only_active_owned_profile_changes_sam_and_emergency_restores(self):
        current = snapshot(response(CARD,CARD),CARD)
        before = d.TARGET.read_bytes()
        def effect(expected,target,**options):
            self.assertEqual(expected,current['sam_home'])
            self.assertEqual(self.coordinator.route('tx')['split_route'],OVERLAY)
            current['sam_home']=target
        with patch.object(runtime,'startup_require'), patch.object(d,'read',return_value=current), \
                patch.object(transport,'switch_split',side_effect=effect) as write:
            for intent in (dict(self.intent,enabled=False),dict(self.intent,phase='stopping')):
                runtime.split_switch(self.coordinator,intent,self.record)
            write.assert_not_called()
            for _ in range(2):
                runtime.split_switch(self.coordinator,self.intent,self.record)
            self.assertEqual(current['sam_home'],OVERLAY)
            self.assertEqual(write.call_count,1)
            self.assertEqual(d.TARGET.read_bytes(),before)
            self.assertEqual(current['profiles'],response(CARD,CARD)['profiles'])
            model=Model()
            model.sam=OVERLAY
            self.assertEqual(recovery.recover(self.coordinator.route('tx'),model.remove,
                model.refresh,model.read,model.write,model.save),'restored')
            self.assertEqual(model.sam,STOCK)
            (d.APPLICATIONS/OVERLAY/'index.html').unlink()
            runtime.split_switch(self.coordinator,self.intent,self.record)
            self.assertEqual(current['sam_home'],CARD)

    def test_stale_guard_or_unowned_destination_never_switches(self):
        with patch.object(transport,'switch_split') as write, patch.object(runtime,'startup_require') as guard:
            for home,idle in ((OVERLAY,CARD),(CARD,STOCK),(STOCK,CARD)):
                with patch.object(d,'read',return_value=snapshot(response(CARD,idle),home)):
                    with self.assertRaises(ValueError):
                        runtime.split_switch(self.coordinator,self.intent,self.record)
            guard.side_effect=ValueError('stopped')
            with self.assertRaises(ValueError):
                runtime.split_switch(self.coordinator,self.intent,self.record)
            write.assert_not_called()

    def test_keyfilter_stores_only_verified_pair_never_sets_sam(self):
        info=dict(id=CARD,version='1.0.0',defaultWindowType='card',cytvNativeOverlay=True,
                  appCategory=['home'],resolution='1920x1080')
        panel=dict(info,id=OVERLAY,defaultWindowType='overlay')
        with patch('package_identity.identity',return_value=info), \
                patch.object(d,'_verified_panel',return_value=panel), \
                patch.object(transport,'call',return_value={'appInfo':panel}), \
                patch.object(transport,'switch_split') as write:
            self.assertEqual(runtime.publish_split(True,keyfilter=True),dict(ribbon=True))
            self.assertEqual(runtime.split_record(),self.record)
            panel['version']='1.0.1'
            self.assertEqual(runtime.publish_split(True,keyfilter=True),dict(ribbon=False))
            self.assertEqual(runtime.split_record(),dict(ribbon=False,stamp=''))
            write.assert_not_called()

    def test_fresh_compare_and_write_keeps_other_defaults(self):
        first=dict(home=CARD,aod='unchanged')
        last=dict(first,home=OVERLAY)
        with patch.object(transport,'read_defaults',side_effect=[first,last,last]), \
                patch.object(transport,'call') as write:
            transport.switch_split(CARD,OVERLAY)
            with self.assertRaises(ValueError):
                transport.switch_split(CARD,OVERLAY)
            write.assert_called_once_with('luna://com.webos.settingsservice/setSystemSettings',
                {'category':'general','settings':{'defaultApps':last}})
