import copy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image
import engine as E
import layer_groups as LG


class GroupTransformTests(unittest.TestCase):
    def composition(self):
        members = []
        for x, depth in [(100,'Background'), (200,E.CLOCK_DEPTH_GROUP)]:
            layer = E.make_layer(E.png(Image.new('RGBA',(10,10),'red')), depth)
            layer.update(w=20, h=20, group=depth, folder_id='group',
                         poses={state:[x,400,1,1,0] for state in E.STATES})
            members.append(layer)
        folder = {'name':'Group'}
        LG.initialize(folder,members)
        folder['poses']['Home'] = [160,400,2,1,0]
        folder['keys'] = {'Lock>Home':{'0.5':[155,410,1.5,.75,90]}}
        return dict(name='Group example',bg='#14172c',duration=.8,damping=50,stiffness=300,
                    layer_folders={'group':folder},layers=members)

    def test_composed_key_and_child_depth(self):
        project = self.composition()
        original = copy.deepcopy(project)
        child = project['layers'][0]
        pose = LG.world_pose(project,child,'Lock','Home',.5)
        for actual, expected in zip(pose, [155,335,1.5,.75,90]):
            self.assertAlmostEqual(actual, expected)
        flattened = LG.bake(project)
        self.assertEqual(flattened['layers'][0]['keys']['Lock>Home']['0.5'],pose)
        self.assertEqual([x['group'] for x in flattened['layers']],['Background',E.CLOCK_DEPTH_GROUP])
        self.assertEqual(project,original)

    def test_native_export_keeps_scale_and_depth(self):
        project = LG.bake(self.composition(),endpoints_only=True)
        with TemporaryDirectory() as directory, patch.object(E,'ID_DB',Path(directory)/'ids.sqlite3'):
            path = Path(directory)/'group.tendies'
            E.export_v2(project,path)
            with ZipFile(path) as archive:
                caml = next(n for n in archive.namelist() if '_Floating-' in n and n.endswith('/main.caml'))
                tree = E.ET.fromstring(archive.read(caml))
                layer = next(n for n in tree.iter(E.tag('CALayer')) if n.get('name')==E.CLOCK_DEPTH_GROUP)
                self.assertEqual(tuple(map(float,layer.get('position').split())),(260,400))
                self.assertEqual(tuple(map(float,layer.get('bounds').split())),(0,0,40,40))
