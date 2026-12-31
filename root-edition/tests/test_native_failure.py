"""Actual isolated native child, with only TV boundaries adapted."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from install_device import LocalDevice
from install_driver import failure_summary
from installation import Ownership
from updater.store import Store


class NativeFailureTests(unittest.TestCase):
    def test_cleanup_child_suppresses_bytecode_without_inherited_environment(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root/'cleanup_root_archive.py').write_text('import json, sys, fixture_module\nprint(json.dumps(sys.dont_write_bytecode))\n')
            (root/'fixture_module.py').write_text('pass\n')
            with patch('install_device.__file__', str(root/'install_device.py')), patch.dict(os.environ):
                for key in list(os.environ):
                    if key.startswith('PYTHON'): del os.environ[key]
                self.assertTrue(LocalDevice.cleanup('root_archive'))
            self.assertFalse(list(root.rglob('*.pyc')))

    def test_actual_child_preserves_admission_cause_without_commands_or_prose(self):
        import deploy
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder).resolve();bundle=base/'root';bundle.mkdir()
            names=set(deploy.SUPPORT_FILES)|{'runtime/c1_gate.py','runtime/c1_keyfilter.py'}
            for name in names:
                target=bundle/name;target.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(ROOT/('runtime/compositor_home.py' if name == 'runtime/c1_keyfilter.py' else name),target)
            (bundle/'release.json').write_text(json.dumps({'routing':'compositor-keyfilter-v1'}))
            # Exercise real deploy.experimental_admission and its packaged import
            # closure. Only the device snapshot and hardware probe are adapters.
            with (bundle/'deploy.py').open('a') as out:
                out.write("\nimport installation\ninstallation.device_snapshot=lambda **kw: dict(supported=True,packages_match=False,receipts_match=False,pending=False,retained=False,complete=False,migration_supported=False)\n")
                out.write("from runtime import c1_keyfilter\ndef denied():\n    raise PermissionError(13,'PRIVATE password/address/path')\nc1_keyfilter.probe=denied\n")
            device=LocalDevice();device.ownership=Ownership(Store(base/'state',uid=os.getuid()))
            with device.ownership.operation('product','product-'+'a'*32+'.json') as lease:
                device.operation=lease
                with self.assertRaises(subprocess.CalledProcessError) as caught:
                    device.native_deploy(base)
            detail=failure_summary(caught.exception).get('root_driver')
            self.assertIsNotNone(detail,'The isolated child cause was lost')
            self.assertEqual(detail['exception_type'],'PermissionError')
            self.assertEqual(detail['errno'],13)
            self.assertTrue(any(f['file']=='deploy.py' for f in detail['frames']))
            self.assertNotIn('PRIVATE',json.dumps(detail))
            self.assertNotIn(str(base),json.dumps(detail))
            self.assertNotIn('attempt',detail)
            self.assertLess(len(json.dumps(detail)),4096)
            self.assertFalse((base/'state'/('request-'+'a'*32)).exists())

            from install_driver import Coordinator
            owner=Ownership(Store(base/'coordinator',uid=os.getuid()))
            device.preflight=lambda *args,**kwargs:None
            device.log=lambda error:None
            driver=Coordinator(device,owner,read=lambda _:None)
            result=driver.native_install('c'*32,base)
            self.assertEqual(result['state'],'recovery_required')
            self.assertEqual(result['stage'],'root-deploy')
            self.assertEqual(result['failure']['root_driver']['exception_type'],'PermissionError')
            saved=owner.store.read('request-'+'c'*32)
            device.native_deploy=lambda *_:self.fail('retained install replayed')
            self.assertEqual(driver.native_install('c'*32,base),result)
            self.assertEqual(owner.store.read('request-'+'c'*32),saved)

    def test_beta_finalize_records_only_current_create_reply_in_original_request(self):
        import deploy
        from install_driver import Coordinator

        # Run both private subprocesses. The fixture supplies LS2 replies on a
        # real pipe and leaves the registration/readback and failure path intact.
        denied = dict(returnValue=False, errorCode=13,
                      errorText="Activity creator doesn't have rights to call its callback")
        for reply, expected in (
                (json.dumps(denied), 'access-denied'),
                (json.dumps(dict(denied, errorCode=13.0)), 'negative-reply'),
                (json.dumps(dict(denied, errorText='PRIVATE')), 'negative-reply'),
                (json.dumps(dict(denied, activityId=17)), 'negative-reply'),
                ('{"returnValue":false,"errorText":"PRIVATE"}', 'negative-reply'),
                ('', 'no-reply'),
                ('{"returnValue":true,"activityId":17}', 'accepted'),
                ('{"returnValue":true,"activityId":true}', None),
                ('{"returnValue":true,"activityId":17,"errorText":"PRIVATE"}', None),
                ('{"returnValue":true}', None),
                ('PRIVATE', None)):
            with self.subTest(expected=expected), tempfile.TemporaryDirectory() as folder:
                base=Path(folder).resolve()
                bundle=base/'root'
                bundle.mkdir()
                for name in deploy.SUPPORT_FILES:
                    target=bundle/name
                    target.parent.mkdir(parents=True,exist_ok=True)
                    shutil.copyfile(ROOT/name,target)
                (bundle/'release.json').write_text(json.dumps({'routing':'compositor-keyfilter-v1'}))
                (bundle/'service').mkdir()
                shutil.copyfile(ROOT/'service/activity.json',bundle/'service/activity.json')
                (bundle/'recovery-provision.pending.json').write_text('{}')
                (bundle/'recovery-failure.json').write_text('{"activity_create":"accepted","attempt":"PRIVATE"}')
                with (bundle/'deploy.py').open('a') as out:
                    out.write("""
STATE = Path(__file__).parent
LEGACY_NODE_BETA = True
experimental_admission = lambda *a, **kw: {}
def install(*a, **kw):
    return command([sys.executable, str(STATE/'provision.py'), 'finalize'])
""")
                fixture = """
import activity, sys
STATE = activity.STATE = Path(__file__).parent
LEGACY_NODE_BETA = True
os.geteuid = lambda: 0
secure = Path.read_bytes
manifest = lambda: {}
prepare_stock_home = lambda: None
_luna_reply = lambda *a, **kw: {'root':True}
(STATE/'ls2-provision-snapshot.json').write_bytes(encoded(dict(capabilities=PALM_RECOVERY_CAPABILITIES)))
launch = subprocess.Popen
def reply_to(args, **kw):
    method = args[-2].split('/')[-1]
    assert method in ('create', 'list')
    with (STATE/'calls').open('a') as f:
        print(method, file=f)
    text = CREATE_REPLY if method=='create' else '{"returnValue":true,"activities":[]}'
    return launch([sys.executable, '-c', 'import sys;sys.stdout.write(sys.argv[1])', text], **kw)
activity.subprocess.Popen = reply_to
"""
                source=bundle/'provision.py'
                marker="if __name__ == '__main__':"
                source.write_text(source.read_text().replace(marker,fixture.replace('CREATE_REPLY',repr(reply))+marker))
                device=LocalDevice()
                device.preflight=lambda *a,**kw:None
                device.log=lambda error:None
                def fresh():
                    return Coordinator(device,Ownership(Store(base/'state',uid=os.getuid())),read=lambda _:None)
                operation='e'*32
                # Discard the reply. Reopen the durable request as a new client.
                fresh().native_install(operation,base)
                saved=fresh().status(operation)
                self.assertEqual((saved['stage'],saved['state']),('root-deploy','recovery_required'))
                detail=saved['failure']['root_driver']
                self.assertEqual(detail.get('activity_create'),expected)
                for private in ('PRIVATE','activityId','attempt',str(base),denied['errorText']):
                    self.assertNotIn(private,json.dumps(detail))
                self.assertEqual(fresh().native_install(operation,base),saved)
                calls=(bundle/'calls').read_text().splitlines()
                # Missing or non-integer IDs stop registration before readback.
                readback = '"returnValue":true' in reply and '"activityId":17' in reply
                self.assertEqual(calls,['list','create']+(['list'] if readback else []))
                self.assertTrue((bundle/'activity-registration.json').is_file())
                self.assertFalse((bundle/'recovery-provision.json').exists())

    def test_unbound_or_oversized_child_output_never_becomes_diagnostic_evidence(self):
        from types import SimpleNamespace
        device=LocalDevice();device.ownership=SimpleNamespace(fd=0);device.operation={'id':'a'*32}
        for raw in (b'PRIVATE',b'x'*4097,json.dumps({'returnValue':False,'root_install_failure':{
                'schema':1,'attempt':'b'*32,'exception_type':'CalledProcessError','exit_status':1,
                'frames':[],'activity_create':'accepted'}}).encode(),json.dumps({'returnValue':False,'root_install_failure':{
                'schema':1,'attempt':'b'*32,'exception_type':'PermissionError','errno':13,'frames':[]}}).encode()):
            error=subprocess.CalledProcessError(1,['PRIVATE'],output=raw,stderr=b'PRIVATE')
            with self.subTest(size=len(raw)),patch('install_device.subprocess.run',side_effect=error):
                with self.assertRaises(subprocess.CalledProcessError) as caught:device.native_deploy(Path('/fixture'))
                self.assertNotIn('root_driver',failure_summary(caught.exception))

    def test_worker_revalidates_child_metadata_before_retaining(self):
        error=subprocess.CalledProcessError(1,['PRIVATE'])
        error.root_driver={'exception_type':'PermissionError','errno':13,'frames':[
            {'file':'deploy.py','line':351},{'file':'/PRIVATE','line':1}], 'message':'PRIVATE'}
        expected={'exception_type':'PermissionError','errno':13,'frames':[{'file':'deploy.py','line':351}]}
        self.assertEqual(failure_summary(error).get('root_driver'),expected)
        error.root_driver={'exception_type':'PRIVATE','frames':[]}
        self.assertNotIn('root_driver',failure_summary(error))
