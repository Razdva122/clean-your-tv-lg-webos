"""Private, explicitly selected ID-transition packages. Never rewrite a release feed."""
from pathlib import Path

HERE = Path(__file__).parent
HOME, HELPER, SETUP, INSTALLER = ('click.cytv.' + n for n in ('home','helper','setup','installer'))


def configure_helper(app, lane, replace):
    # Retain the desktop conflict check in both directions. The pairing-only
    # handoff is allowed to coexist until the new credential has been saved.
    peer = b'click.cytv.helper' if lane == 'bridge' else b'io.github.razdva122.cytvhelper'
    app['legacy-guard.js'] += b"\nvar peerId='"+peer+b"';\n" + (HERE / 'peer-guard.js').read_bytes()
    if lane == 'bridge':
        app['native.js'] = replace(app['native.js'], b"} else if (request.method === 'homeStatus')", b"""
    } else if (request.method === 'transitionStop' && directory === renewalChannel && validTransfer()) {
      stopRequested = true;
      cancelIrHome();
      block(false);
      cancelResume();
      transitionReply = respond;
    } else if (request.method === 'homeStatus')""")
        app['native.js'] = replace(app['native.js'], b"var bootOff = null;", b"var bootOff = null, transitionReply = null;")
        app['native.js'] = replace(app['native.js'], b"        log({\n          event: 'boot-start-disabled',",
          b"        state.confirmed = !!(m && m.payload && m.payload.returnValue === true);\n        log({\n          event: 'boot-start-disabled',")
        app['native.js'] = replace(app['native.js'], b'      process.exit(decision.exitCode);', b'''      if (transitionReply) {
        var released = !!(relayClean && bootOff && bootOff.confirmed && !signal && stopRequested && fs.existsSync(data + '/blocked'));
        transitionReply({returnValue:released, released:released});
      }
      process.exit(decision.exitCode);''')
        app['native.js'] += b'\nfunction validTransfer(){return ready && !stopping && !stopRequested && generationCurrent() && !readStop();}\n'
    else:
        app['handoff.js'] = (HERE / 'handoff.js').read_bytes()
        app['helper-entry.js'] = replace(app['helper-entry.js'], b"  require('./legacy-guard').run(function () { require('./open-pair-screen')", b"""
  if(typeof params.cytvImport==='string' && /^[a-f0-9]{32}$/.test(params.cytvImport))
    require('./open-pair-screen')(root,params.nativeHomeLanguage,params.cytvImport);
  else require('./legacy-guard').run(function () { require('./open-pair-screen')""")
        screen = replace(app['open-pair-screen.js'], b'function (root, language)', b'function (root, language, transfer)')
        app['open-pair-screen.js'] = replace(screen,b"return enrollment.perform('pairWithTV', view.active);",b"""
      function enroll(){return enrollment.perform('pairWithTV',view.active);}
      return transfer ? require('./handoff')(bus,root,transfer,view.active,enroll,storage) : enroll();""")
        app['native.js'] = replace(app['native.js'],b'  homeControl.set(true);',b'  homeControl.set(homeControl.enabled());')


def configure_home(app, renewal, lane, replace):
    bridge = lane == 'bridge'
    app['transition.js'] = (b'window.CYTVTransferSource = '+(b'true' if bridge else b'false')+b';\n'
                            + (HERE / 'profile.js').read_bytes())
    app['index.html'] = replace(app['index.html'],b'<script src="profile-bootstrap.js"></script>',
                                b'<script src="transition.js"></script>')
    if bridge:
        import json
        description = json.loads(renewal['services.json'])
        description['services'][0]['commands'] = [
            {'name': 'transition' + name, 'public': True}
            for name in ('Read', 'Verified', 'Prepare', 'Commit')
        ]
        renewal['services.json'] = json.dumps(description).encode()
        renewal['transition.js'] = (HERE / 'broker.js').read_bytes()
        renewal['service.js'] += b"\nrequire('./transition')(service, homeControl, themeReceiver.activityHold(service,'cytvTransfer'));\n"
        renewal['home-control.js'] = replace(renewal['home-control.js'],b"'homeStatus',",b"'transitionStop', 'homeStatus',")


def setup_ui(source):
    anchor=b'      showStep(statuses);'
    if source.count(anchor)!=1:
        raise ValueError('Setup source changed')
    return source.replace(anchor,b"""
      if (!statuses.includes(false) &&
          await window.offerTransfer(presence,request,launch,()=>current===generation,
            {message,catalog,button:pair})) return;
      if(current!==generation)return;
      pair.onclick=()=>{if(!pair.hidden)launch(helper.id,{},t('failed'));};
      showStep(statuses);""")


def root_entry():
    from homebrew.build import installer_ipk
    from scripts.tv_web_build import compile_web
    from homebrew.component_catalog import encode
    version='1.0.2'
    info=dict(id=INSTALLER,title='CYTV Root Setup',version=version,type='web',main='index.html',
              vendor='Clean Your TV',icon='icon.png',requiredACG=['application.launcher'],handlesRelaunch=True)
    source=HERE.parent/'app'
    icon=(HERE.parents[1]/'assets/icons/setup-root.png').read_bytes()
    app=compile_web({'index.html':(source/'index.html').read_bytes(),'tile.js':(HERE/'root.js').read_bytes(),
                     'tile-launch.js':(source/'tile-launch.js').read_bytes(),'tile-config.js':(source/'tile-config.js').read_bytes()})
    app.update({'icon.png':icon,'appinfo.json':encode(info)})
    files={'usr/palm/applications/'+INSTALLER+'/'+name:raw for name,raw in app.items()}
    files['usr/palm/packages/'+INSTALLER+'/packageinfo.json']=encode(dict(id=INSTALLER,app=INSTALLER,version=version,services=[]))
    return (installer_ipk(version,files,app_id=INSTALLER),info,icon,sum(map(len,files.values())),'all',
            'Migration only. Requires the existing CYTV Root Setup on this TV.')


def main():
    import argparse
    from homebrew.two_package import build
    from homebrew.component_catalog import write_catalog
    import runpy
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--base-url',required=True)
    parser.add_argument('--resolution',default='1920x1080',choices=['1920x1080','1280x720'])
    opts=parser.parse_args()
    base=opts.base_url.rstrip('/')
    opts.output.mkdir(parents=True,exist_ok=False)
    write_catalog(opts.output/'bridge',base+'/bridge',build(opts.resolution,transition='bridge'))
    entries=build(opts.resolution,transition='target')
    catalog=runpy.run_path(str(HERE.parents[1]/'single-home/build.py'))
    catalog['write_catalog'](opts.output/'target',base+'/target',entries,setup_version='1.0.3',
                             resolution=opts.resolution,pair_setup=True,transition=True)


    import json
    from homebrew.component_catalog import add_catalog_card,encode
    stage=opts.output/'target'
    index=stage/'apps.json'
    data=json.loads(index.read_bytes())
    card=add_catalog_card(stage,base+'/target',*root_entry(),root_required=True)
    card['requirements']={'webosRelease':'>=5.0'}
    data['packages'].insert(0,card)
    index.write_bytes(encode(data))


if __name__ == '__main__':
    main()
