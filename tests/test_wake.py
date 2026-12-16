import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import copy,json,tempfile,unittest,zipfile
from pathlib import Path
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt
import engine as E
import studio,wake,wake_ui
from export_ui import ExportDialog
from tests.test_motion import scene


class WakeTests(unittest.TestCase):
    def test_positions(self):
        l=scene()['layers'][0]
        for kind,xy in [('left',(-100,410)),('right',(490,410)),('bottom',(170,-120)),
                        ('top',(170,964)),('bounce',(170,-120))]:
            l['wake']={'kind':kind}
            self.assertEqual(tuple(wake.start(l,(390,844))[:2]),xy)
        l['poses']['Lock'][4]=90
        self.assertAlmostEqual(wake.start(l,(390,844))[1],-100)
        self.assertGreater(wake.progress(l,.28),1)
        for kind in ('fade','zoom'):
            l['wake']=dict(kind=kind,delay=.3,duration=.5)
            l['poses']['Sleep']=wake.start(l,(390,844))
            self.assertEqual(wake.pose(l,.29)[3],0)
            self.assertEqual(wake.pose(l,.8),l['poses']['Lock'])
            self.assertEqual(wake.pose(l,0)[2],.55 if kind=='zoom' else 1)

    def test_advanced(self):
        p=scene()
        p['layers']+=scene()['layers']
        a,b=p['layers']
        a['wake']=dict(kind='bottom')
        b['wake']=dict(kind='fade',delay=.2)
        b['ease']='bezier'
        orig=copy.deepcopy(p)
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)/'wake.tendies'
            E.export_v2(p,out,True)
            with zipfile.ZipFile(out) as z:
                self.assertIsNone(z.testzip())
                root=E.ET.fromstring(z.read(next(n for n in z.namelist() if 'Background-' in n and n.endswith('main.caml'))))
                for target in ('Lock','Locked'):
                    tr=next(t for t in root.iter(E.tag('LKStateTransition')) if t.get('fromState')=='Sleep' and t.get('toState')==target)
                    tracks={(e.get('targetId'),e.get('key')):e.find(E.tag('animation')) for e in tr.iter(E.tag('LKStateTransitionElement'))}
                    self.assertEqual(tracks[a['id'],'position.y'].get('type'),'CASpringAnimation')
                    fade=tracks[b['id'],'opacity']
                    self.assertEqual(fade.get('type'),'CAKeyframeAnimation')
                    values=[float(v.get('value')) for v in fade.find(E.tag('values'))]
                    self.assertEqual(values[:2],[0,0])
                    self.assertEqual(values[-1],1)
                    self.assertAlmostEqual(float(fade.find(E.tag('keyTimes'))[1].get('value')),.2)
            result=E.import_layers(out)
            self.assertEqual(result[0]['poses']['Sleep'][1],-120)
            self.assertEqual(result[0]['poses']['Home'][0],270)
            self.assertEqual(result[1]['poses']['Sleep'][3],0)
            E.export_v2(p,out,False)
            self.assertEqual(E.import_layers(out)[0]['poses']['Sleep'][1],410)
        self.assertEqual(p,orig)

    def test_dialog(self):
        app=QApplication.instance() or QApplication([])
        w=studio.Studio()
        w.restore(scene())
        w.append(scene()['layers'][0])
        before=copy.deepcopy(w.p)
        d=wake_ui.WakeDialog(w)
        d.kind.setCurrentIndex(4)
        d.reject()
        self.assertEqual(w.p,before)
        d=wake_ui.WakeDialog(w)
        d.show()
        d.rows.item(0).setCheckState(Qt.CheckState.Checked)
        d.rows.item(1).setCheckState(Qt.CheckState.Checked)
        d.reverse.setChecked(True)
        d.stagger.setValue(.27)
        d.go(100)
        app.processEvents()
        self.assertEqual(d.scene['layers'][0]['wake']['delay'],.27)
        self.assertEqual(d.scene['layers'][1]['wake']['delay'],0)
        d.accept()
        d.commit()
        dlg=ExportDialog(w,json.loads(json.dumps(w.p)))
        self.assertEqual(dlg.options()[0],'advanced')
        dlg.reject()
        w.undo()
        self.assertEqual(w.p,before)
        w.deleteLater()
        app.processEvents()

    def test_custom_path(self):
        p=scene()
        l=p['layers'][0]
        l['wake']=dict(kind='custom',dx=-40,dy=-90,angle=30,scale=.7,opacity=.2,
                       duration=1,curve='smooth',bend_x=60,bend_y=-10)
        before=copy.deepcopy(p)
        layer=wake.prepare(copy.deepcopy(p))['layers'][0]
        self.assertEqual(wake.pose(layer,0),[130,320,.7,.2,30])
        self.assertEqual(wake.pose(layer,.5)[:2],[210,355])
        self.assertEqual(wake.pose(layer,1),l['poses']['Lock'])
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)/'wake.tendies'
            E.export_v2(p,out,True)
            with zipfile.ZipFile(out) as z:
                root=E.ET.fromstring(z.read(next(n for n in z.namelist() if 'Background-' in n and n.endswith('main.caml'))))
                for target in ('Lock','Locked'):
                    tr=next(t for t in root.iter(E.tag('LKStateTransition')) if t.get('fromState')=='Sleep' and t.get('toState')==target)
                    tracks={e.get('key'):e.find(E.tag('animation')) for e in tr.iter(E.tag('LKStateTransitionElement'))}
                    for key,v in [('position.x',210),('position.y',355),('transform.rotation.z',.261799388),('opacity',.6)]:
                        anim=tracks[key]
                        times=[float(k.get('value')) for k in anim.find(E.tag('keyTimes'))]
                        self.assertEqual(times,sorted(set(times)))
                        self.assertAlmostEqual(float(anim.find(E.tag('values'))[30].get('value')),v)
        self.assertEqual(before,p)

    def test_drag_and_reopen(self):
        from PyQt6.QtTest import QTest
        from PyQt6.QtCore import QPoint
        app=QApplication.instance() or QApplication([])
        w=studio.Studio()
        w.restore(scene())
        d=wake_ui.WakeDialog(w)
        d.show()
        d.go(0)
        app.processEvents()
        pt=d.preview.rect().center()
        QTest.mousePress(d.preview,Qt.MouseButton.LeftButton,pos=pt)
        QTest.mouseRelease(d.preview,Qt.MouseButton.LeftButton,pos=pt+QPoint(-30,-60))
        self.assertLess(d.fields['dx'].value(),0)
        d.fields['bend_x'].setValue(45)
        d.fields['scale'].setValue(70)
        d.curve.setCurrentIndex(d.curve.findData('out'))
        d.duration.setValue(1.5)
        d.accept()
        d.commit()
        cfg=w.p['layers'][0]['wake']
        self.assertEqual(cfg['curve'],'out')
        self.assertEqual(cfg['scale'],.7)
        d=wake_ui.WakeDialog(w)
        self.assertEqual(d.fields['bend_x'].value(),45)
        self.assertEqual(d.kind.currentData(),'custom')
        d.reject()
        w.deleteLater()
        app.processEvents()

    def test_independent_layers(self):
        from PyQt6.QtTest import QTest
        from PyQt6.QtCore import QPoint
        app=QApplication.instance() or QApplication([])
        w=studio.Studio()
        w.restore(scene())
        w.append(scene()['layers'][0])
        a,b=w.p['layers']
        a['wake']=dict(kind='custom',dx=80,dy=50,delay=.3)
        b['wake']=dict(kind='top',duration=1.5)
        before=copy.deepcopy(w.p)
        d=wake_ui.WakeDialog(w)
        d.show()
        app.processEvents()
        self.assertEqual(len(d.checked()),2)
        d.rows.setCurrentRow(0)
        d.fields['dy'].setValue(120)
        d.delay.setValue(.65)
        self.assertEqual(d.settings[b['id']],b['wake'])
        saved=copy.deepcopy(d.settings[a['id']])
        pt=d.rows.visualItemRect(d.rows.item(1)).center()
        QTest.mouseClick(d.rows.viewport(),Qt.MouseButton.LeftButton,pos=pt)
        self.assertEqual(d.active_id(),b['id'])
        pt=d.preview.rect().center()
        QTest.mousePress(d.preview,Qt.MouseButton.LeftButton,pos=pt)
        QTest.mouseRelease(d.preview,Qt.MouseButton.LeftButton,pos=pt+QPoint(30,20))
        self.assertEqual(d.settings[a['id']],saved)
        self.assertGreater(d.settings[b['id']]['dx'],0)
        d.rows.setCurrentRow(0)
        self.assertEqual(d.fields['dy'].value(),120)
        self.assertEqual(d.delay.value(),.65)
        d.rows.item(1).setCheckState(Qt.CheckState.Unchecked)
        self.assertIsNone(d.scene['layers'][1].get('wake'))
        d.rows.item(1).setCheckState(Qt.CheckState.Checked)
        self.assertGreater(d.settings[b['id']]['dx'],0)
        self.assertEqual(w.p,before)
        d.accept()
        d.commit()
        self.assertEqual(w.p['layers'][0]['wake'],saved)
        self.assertEqual(w.p['layers'][1]['wake']['duration'],1.5)
        w.undo()
        self.assertEqual(w.p,before)
        w.deleteLater()
        app.processEvents()

    def test_video_loop_wake_rotation(self):
        app=QApplication.instance() or QApplication([])
        p=scene()
        l=p['layers'][0]
        l.update(frames=[l['image']]*3,video_fps=12,wake=dict(kind='custom',dx=-120,angle=30))
        l['poses']['Home'][4]=75
        dlg=ExportDialog(None,p)
        self.assertEqual(dlg.options()[0],'loop')
        dlg.reject()
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)/'wake-loop.tendies'
            for reverse in (False,True):
                E.export_video(p,out,autoreverse=reverse)
                with zipfile.ZipFile(out) as z:
                    root=E.ET.fromstring(z.read(next(n for n in z.namelist() if 'Background-' in n and n.endswith('main.caml'))))
                    video=next(x for x in root.iter(E.tag('animation')) if x.get('keyPath')=='contents')
                    self.assertEqual(video.get('repeatCount'),'inf')
                    self.assertEqual(len(video.find(E.tag('values'))),4 if reverse else 3)
                    container=root.find(E.tag('CALayer'))
                    group=container.find(E.tag('sublayers'))[0]
                    self.assertEqual(group.find(E.tag('sublayers'))[0].get('id'),'card0')
                    self.assertEqual(len(container.find(E.tag('stateTransitions'))),6)
                    self.assertFalse(any(container.iter(E.tag('LKStateTransitionElement'))))
                    angles={st.get('name'):float(next(e for e in st.iter(E.tag('LKStateSetValue'))
                        if e.get('keyPath')=='transform.rotation.z' and e.get('targetId')=='card0').find(E.tag('value')).get('value'))
                        for st in container.find(E.tag('states'))}
                    self.assertEqual(set(angles),{'Locked','Unlock','Sleep'})
                    for st,value in [('Locked',0),('Unlock',75),('Sleep',30)]:
                        self.assertAlmostEqual(angles[st],E.math.radians(value))
                imported=E.import_layers(out)[0]
                self.assertAlmostEqual(imported['poses']['Home'][4],75)
                self.assertAlmostEqual(imported['poses']['Sleep'][4],30)
            E.export_video(p,out,nested_rotation=False)
            with zipfile.ZipFile(out) as z:
                root=E.ET.fromstring(z.read(next(n for n in z.namelist() if 'Background-' in n and n.endswith('main.caml'))))
                self.assertTrue(any(e.get('key')=='transform.rotation.z' for e in root.iter(E.tag('LKStateTransitionElement'))))

    def test_remove_effect_key(self):
        from unittest.mock import patch
        import professional_ui as ui
        app=QApplication.instance() or QApplication([])
        w=studio.Studio()
        p=scene()
        p['layers'][0]['effect_keys']={'blur':{'1.0':3.0}}
        w.restore(p)
        w.layers.set_layer(0)
        w.t=0
        with patch.object(ui.QInputDialog,'getItem',side_effect=lambda *args:(args[3][0],True)):
            ui.delete_effect_key(w)
        self.assertNotIn('effect_keys',w.p['layers'][0])
        w.undo()
        self.assertEqual(w.p['layers'][0]['effect_keys'],{'blur':{'1.0':3.0}})
        w.deleteLater()
        app.processEvents()
