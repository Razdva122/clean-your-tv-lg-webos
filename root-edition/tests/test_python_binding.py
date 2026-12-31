"""Private interpreter binding, immutable evidence, and legacy recovery."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))

class BindingTests(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location('binding_test', ROOT/'python_binding.py')
        self.b = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.b)
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.state = self.root/'state'; self.state.mkdir(mode=0o700)

    def write(self, path, raw, mode=0o600):
        path.write_bytes(raw); path.chmod(mode)

    def managed(self):
        slot = self.root/'python'/self.b.ARCHIVE_SHA256
        executable = slot/'bin/python3.13'; executable.parent.mkdir(parents=True)
        executable.write_bytes(b'python binary'); executable.chmod(0o755)
        library = slot/'lib/stdlib.py'; library.parent.mkdir(); library.write_bytes(b'stdlib')
        files = {'bin/python3.13': hashlib.sha256(b'python binary').hexdigest(), 'lib/stdlib.py': hashlib.sha256(b'stdlib').hexdigest()}
        (slot/'.cytv-runtime.json').write_text(json.dumps({'schema':1, 'archive_sha256': self.b.ARCHIVE_SHA256, 'files': files}))
        self.addCleanup(patch.stopall)
        patch.object(self.b, 'MANAGED_ROOT', self.root/'python').start()
        original = self.b._directory
        patch.object(self.b, '_directory', side_effect=lambda path: original(path) if path.is_relative_to(self.root) else None).start()
        patch.object(self.b, 'EXPECTED_UID', os.getuid()).start()
        patch.object(self.b.sys, 'executable', str(executable)).start()
        return executable

    def test_host_and_environment_cannot_select_arbitrary_python(self):
        with patch.dict(os.environ, {'CYTV_PYTHON':'/tmp/evil'}), patch.object(self.b.sys, 'executable','/tmp/python3'):
            self.assertEqual(self.b.current_executable(), '/usr/bin/python3')
        with self.assertRaises(ValueError): self.b.launcher_bytes('/tmp/evil')

    def test_inventory_reads_allocate_for_the_open_file_and_detect_length_changes(self):
        executable = self.managed()
        original = os.fdopen
        sizes = []
        def watch(fd, mode):
            stream = original(fd, mode)
            read = stream.read
            def bounded(size):
                sizes.append(size)
                return read(size)
            stream.read = bounded
            return stream
        with patch.object(os, 'fdopen', side_effect=watch):
            self.assertEqual(self.b._read(executable, 256*1024*1024), b'python binary')
        self.assertEqual(sizes, [len(b'python binary')+1])
        for delta in (-1, 1):
            info = list(executable.stat())
            info[6] += delta
            with patch.object(os, 'fstat', return_value=os.stat_result(info)), self.assertRaises(ValueError):
                self.b._read(executable)

    def test_legacy_state_remains_system_python_without_writes(self):
        self.assertEqual(self.b.verify_binding(self.state), '/usr/bin/python3')
        self.assertEqual(self.b.install_launcher(self.state, self.write), '/usr/bin/python3')
        self.assertEqual(list(self.state.iterdir()), [])

    def test_managed_binding_persists_literal_exec_and_rechecks_full_runtime(self):
        executable = self.managed()
        self.assertEqual(self.b.install_launcher(self.state, self.write), str(executable))
        launcher = self.state/'python-launcher'
        self.assertEqual(launcher.read_bytes(), ('#!/bin/sh\nunset PYTHONHOME PYTHONPATH\nexport PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1\nexec '+str(executable)+' "$@"\n').encode())
        self.assertEqual(launcher.stat().st_mode & 0o777, 0o700)
        self.assertEqual(self.b.verify_binding(self.state), str(executable))
        self.assertEqual(self.b.command(self.state), str(launcher))
        (executable.parents[1]/'lib/stdlib.py').write_bytes(b'corrupt')
        with self.assertRaises(ValueError): self.b.verify_binding(self.state)

    @unittest.skipUnless(os.name == 'posix', 'shell launcher required')
    def test_launcher_prevents_bytecode_and_direct_import_invalidates_inventory(self):
        import shlex
        import subprocess
        host = sys.executable
        executable = self.managed()
        slot = executable.parents[1]
        executable.write_text('#!/bin/sh\nexec '+shlex.quote(host)+' "$@"\n')
        module = slot/'lib/stdlib.py'
        module.write_text('value = 1\n')
        inventory = slot/'.cytv-runtime.json'
        data = json.loads(inventory.read_bytes())
        for path in (executable, module):
            data['files'][str(path.relative_to(slot))] = hashlib.sha256(path.read_bytes()).hexdigest()
        inventory.write_text(json.dumps(data))
        self.b.install_launcher(self.state, self.write)
        args = ['-S', '-c', 'import stdlib; assert stdlib.value == 1']
        env = {k:v for k,v in os.environ.items() if not k.startswith('PYTHON')}
        subprocess.run([self.b.command(self.state), *args], cwd=module.parent, env=env, check=True)
        self.b.verify_binding(self.state)
        subprocess.run([str(executable), *args], cwd=module.parent, env=env, check=True)
        cache = list((module.parent/'__pycache__').glob('stdlib.*.pyc'))
        self.assertEqual(len(cache), 1)
        with self.assertRaisesRegex(ValueError, 'Unexpected Python runtime inventory'):
            self.b.verify_binding(self.state)
        self.assertTrue(cache[0].is_file())

    def test_first_deploy_repairs_only_generated_slot_cache_before_binding(self):
        executable = self.managed()
        slot = executable.parents[1]
        cache = slot/'lib/__pycache__'
        cache.mkdir()
        entries = [cache/('stdlib.cpython-313'+opt+'.pyc') for opt in ('', '.opt-1', '.opt-2')]
        for path in entries:
            path.write_bytes(b'generated')
        for name in ('unknown.cpython-313.pyc', 'stdlib.cpython-312.pyc', 'stdlib.pyc',
                     'stdlib.cpython-313.opt-3.pyc', '../stdlib.cpython-313.pyc'):
            with self.subTest(name=name):
                extra = cache/name
                extra.write_bytes(b'unknown')
                with self.assertRaises(ValueError):
                    self.b.install_launcher(self.state, self.write, repair_cache=True)
                self.assertTrue(extra.exists())
                extra.unlink()
        self.assertTrue(all(path.exists() for path in entries))
        self.assertEqual(list(self.state.iterdir()), [])
        self.b.install_launcher(self.state, self.write, repair_cache=True)
        self.assertFalse(any(path.exists() for path in entries))
        self.assertEqual(self.b.verify_binding(self.state), str(executable))
        entries[0].write_bytes(b'late')
        with self.assertRaises(ValueError):
            self.b.install_launcher(self.state, self.write, repair_cache=True)
        self.assertTrue(entries[0].exists())

    def test_reappearing_cache_blocks_binding_without_a_repair_loop(self):
        slot = self.managed().parents[1]
        cache = slot/'lib/__pycache__/stdlib.cpython-313.pyc'
        cache.parent.mkdir()
        cache.write_bytes(b'generated')
        remove = self.b._remove_generated_cache
        def repopulate(*args):
            remove(*args)
            cache.write_bytes(b'new')
        with patch.object(self.b, '_remove_generated_cache', side_effect=repopulate) as repair:
            with self.assertRaisesRegex(ValueError, 'Unexpected Python runtime inventory'):
                self.b.install_launcher(self.state, self.write, repair_cache=True)
            repair.assert_called_once()
        self.assertEqual(list(self.state.iterdir()), [])
        self.assertEqual(cache.read_bytes(), b'new')

    @unittest.skipUnless(os.name == 'posix', 'TV file permissions')
    def test_deploy_cache_repair_refuses_links_unsafe_modes_and_changed_sources(self):
        slot = self.managed().parents[1]
        cache = slot/'lib/__pycache__/stdlib.cpython-313.pyc'
        cache.parent.mkdir()
        other = self.root/'other'
        other.write_bytes(b'other')
        for fault in ('symlink', 'hardlink', 'writable', 'changed'):
            with self.subTest(fault=fault):
                if fault == 'symlink': cache.symlink_to(other)
                elif fault == 'hardlink': os.link(other, cache)
                else: cache.write_bytes(b'cache')
                if fault == 'writable': cache.chmod(0o666)
                if fault == 'changed': (slot/'lib/stdlib.py').write_bytes(b'changed')
                with self.assertRaises(ValueError):
                    self.b.install_launcher(self.state, self.write, repair_cache=True)
                self.assertTrue(cache.exists())
                self.assertEqual(list(self.state.iterdir()), [])
                cache.unlink()

    def test_foreign_launcher_is_never_adopted(self):
        self.managed(); (self.state/'python-launcher').write_bytes(b'foreign')
        with self.assertRaises(ValueError): self.b.install_launcher(self.state,self.write)
        self.assertEqual((self.state/'python-launcher').read_bytes(), b'foreign')

    def test_binding_rejects_symlink_and_writable_runtime(self):
        executable = self.managed(); executable.chmod(0o777)
        with self.assertRaises(ValueError): self.b.install_launcher(self.state,self.write)
        executable.chmod(0o755); executable.unlink(); executable.symlink_to('/usr/bin/python3')
        with self.assertRaises(ValueError): self.b.install_launcher(self.state,self.write)

    def test_recovery_proof_requires_persisted_binding_evidence(self):
        self.managed(); self.b.install_launcher(self.state,self.write)
        sys.path.insert(0,str(ROOT/'runtime'))
        import device_adapter as d
        spec=importlib.util.spec_from_file_location('binding_recovery',ROOT/'runtime/provision.py')
        recovery=importlib.util.module_from_spec(spec);spec.loader.exec_module(recovery)
        runtime=self.state/'runtime';runtime.mkdir()
        module=runtime/'provision.py';module.write_bytes(b'fixture')
        callback=self.state/'boot.sh';callback.write_text(str(runtime/'cli.py')+' boot')
        helper=self.state/'python_binding.py';helper.write_bytes(b'fixture helper')
        paths=(module,callback,helper,self.state/'python-launcher',self.state/'python-runtime.json')
        proof={'version':1,'mode':'recovery-only','boot_callback':str(callback),
               'files':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}
        self.write(self.state/'recovery-provision.json',json.dumps(proof).encode())
        with patch.object(d,'STATE',self.state),patch.object(d,'EXPECTED_UID',os.getuid()),patch.object(d,'trusted_dir'),patch.object(d,'python_binding',self.b),patch.object(recovery,'__file__',str(module)):
            self.assertTrue(recovery.verify()['integrity_verified'])
            proof['files'].pop(str(self.state/'python-runtime.json'))
            self.write(self.state/'recovery-provision.json',json.dumps(proof).encode())
            with self.assertRaisesRegex(ValueError,'Incomplete'):recovery.verify()

    def test_existing_binding_is_retained_when_new_process_uses_system_python(self):
        executable = self.managed(); self.b.install_launcher(self.state,self.write)
        with patch.object(self.b.sys, 'executable', '/usr/bin/python3'):
            self.assertEqual(self.b.install_launcher(self.state,self.write), str(executable))
        (self.state/'python-launcher').write_bytes(b'changed')
        with self.assertRaises(ValueError): self.b.install_launcher(self.state,self.write)


class RuntimeBindingTests(unittest.TestCase):
    def test_guardian_identity_uses_selected_interpreter(self):
        import sys
        sys.path.insert(0, str(ROOT/'runtime'))
        import device_adapter as d
        with tempfile.TemporaryDirectory() as tmp:
            proc = Path(tmp)/'123'; proc.mkdir()
            guardian = str(ROOT/'runtime/guardian_device.py')
            selected = '/var/lib/clean-your-tv-python/4a71641c8d5536175e404a961624e8656eba30e97b5026f6bd7dc31e4bbeaaea/bin/python3.13'
            (proc/'cmdline').write_bytes((selected+'\0'+guardian+'\0test\0').encode())
            (proc/'stat').write_text('123 (python3) S '+'0 '*18+'42 0')
            journal={'transaction':'test','state':'pending','deadline':101}
            ready={'transaction':'test','pid':123,'deadline':101,'start_ticks':'42'}
            with patch.object(d,'PROC',Path(tmp)), patch.object(d,'EXPECTED_UID',os.getuid()), patch.object(d,'safe_json',return_value=ready), patch.object(d.time,'monotonic',return_value=100), patch.object(d,'current_executable',return_value=selected):
                self.assertTrue(d.active_guardian(journal))
                (proc/'cmdline').write_bytes(('/usr/bin/python3\0'+guardian+'\0test\0').encode())
                self.assertFalse(d.active_guardian(journal))

    def test_managed_startup_receipt_survives_legacy_remove(self):
        spec=importlib.util.spec_from_file_location('binding_hook',ROOT/'startup_hook.py')
        hook=importlib.util.module_from_spec(spec);spec.loader.exec_module(hook)
        with tempfile.TemporaryDirectory() as tmp:
            state=Path(tmp); target=state/'boot-hook'
            def write(path,raw,mode=0o600):
                path.write_bytes(raw.encode() if isinstance(raw,str) else raw);path.chmod(mode)
            # Schema 1 retains the exact historical interpreter-bound bytes for removal.
            target.write_bytes(hook.managed_content().replace(str(hook.STATE).encode(),str(state).encode()));target.chmod(0o700)
            receipt={'version':1,'path':str(target),'content':target.read_text()}
            (state/'startup-hook.json').write_text(json.dumps(receipt))
            with patch.object(hook,'STATE',state),patch.object(hook,'HOOK',target),patch.object(hook,'trusted_directory'),patch.object(hook,'EXPECTED_UID',os.getuid()):
                hook.remove(Path.read_bytes)
                self.assertFalse(target.exists())
                self.assertTrue((state/'startup-hook.json').exists())

class BootBindingTests(unittest.TestCase):
    def test_node_service_validates_launcher_receipt_and_pinned_executable(self):
        import subprocess
        result=subprocess.run(['node',str(ROOT/'service/test-python-binding.js')],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)

    def test_boot_and_marker_reject_launcher_before_touch_marker(self):
        import shutil
        import subprocess
        for entrypoint in ('boot','mark'):
            for fault in ('altered','missing-receipt','mismatched-receipt','symlink','writable'):
                with self.subTest(entrypoint=entrypoint,fault=fault),tempfile.TemporaryDirectory() as tmp:
                    state=Path(tmp).resolve(); marker=state/'executed'
                    script=(ROOT/'service/boot-recover.sh').read_text().replace('/var/lib/clean-your-tv-root',str(state)).replace('/usr/bin/node',shutil.which('node'))
                    boot=state/'boot';boot.write_text(script)
                    helper=ROOT/'python_boot.js'
                    if helper.exists(): (state/'python_boot.js').write_bytes(helper.read_bytes())
                    launcher=state/'python-launcher'
                    launcher.write_text('#!/bin/sh\ntouch '+str(marker)+'\n');launcher.chmod(0o700)
                    receipt=state/'python-runtime.json';receipt.write_text('{}')
                    if fault=='missing-receipt':receipt.unlink()
                    if fault=='symlink':
                        actual=state/'foreign';launcher.rename(actual);launcher.symlink_to(actual)
                    if fault=='writable':launcher.chmod(0o777)
                    result=subprocess.run(['/bin/sh',str(boot),entrypoint],capture_output=True,text=True)
                    self.assertNotEqual(result.returncode,0,result.stderr)
                    self.assertFalse(marker.exists(),'launcher ran before binding verification')
                    self.assertIn('python-binding',result.stderr)


class HostSelectionTests(unittest.TestCase):
    def test_manual_controller_only_accepts_pinned_interpreters(self):
        spec=importlib.util.spec_from_file_location('binding_setup',ROOT/'setup.py')
        setup=importlib.util.module_from_spec(spec);spec.loader.exec_module(setup)
        calls=[]
        def run(argv,**kwargs): calls.append(argv)
        selected='/var/lib/clean-your-tv-python/4a71641c8d5536175e404a961624e8656eba30e97b5026f6bd7dc31e4bbeaaea/bin/python3.13'
        setup.execute('status','living-room',run=run,python=selected)
        self.assertEqual(calls[-1][-1],'unset PYTHONHOME PYTHONPATH; export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1; exec '+selected+' /var/lib/clean-your-tv-root/deploy.py status')
        with self.assertRaises(ValueError): setup.execute('status','living-room',run=run,python='/tmp/evil')
        self.assertEqual(len(calls),1)


if __name__ == '__main__': unittest.main()
