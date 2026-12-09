import unittest
from phone_model import PROFILES,PhoneState,home_fraction,default_profile,profiles_for_device,cutout_geometry
class PhoneTests(unittest.TestCase):
 def test_cutouts(self):
  for name,cut in [('iPhone 12','wide'),('iPhone 13 Pro','small'),('iPhone 14 Pro','island'),('iPhone SE (2nd generation)','none')]:
   self.assertEqual(PROFILES[name].cutout,cut)
 def test_aod(self):
  self.assertFalse(PROFILES['iPhone 13 Pro'].aod);self.assertEqual(PROFILES['iPhone 13 Pro'].fps,120);self.assertTrue(PROFILES['iPhone 15 Pro'].aod)
  s=PhoneState(True);self.assertEqual(s.power(),'AOD');self.assertEqual(s.tap(),'Lock')
 def test_unlock_notification(self):
  s=PhoneState();t=s.gesture(.5,.95,0,-.8);self.assertEqual(t,'Home');s.commit(t,.9);self.assertEqual(s.state,'Home');t=s.gesture(.15,.04,0,.7);self.assertEqual(t,'Notifications');s.commit(t,.9);self.assertEqual(home_fraction(s.state),0);s.commit(s.gesture(.5,.95,0,-.7),.9);self.assertEqual(s.state,'Home')
 def test_control_cancel(self):
  s=PhoneState();s.state='Home';t=s.gesture(.9,.02,0,.5);self.assertEqual(t,'Control');s.commit(t,.1);self.assertEqual(s.state,'Home');s.commit(t,.9);self.assertEqual(s.state,'Control');s.commit(s.gesture(.5,.95,0,-.7),.9);self.assertEqual(s.state,'Home')

 def test_model_selection(self):
  import devices as D
  p={'device':D.DEFAULT,'preview_model':'iPhone 13 Pro'}
  self.assertEqual(default_profile(p).cutout,'small')
  p['device']='iPhone 14 Pro / 15 / 15 Pro / 16'
  self.assertEqual(default_profile(p).cutout,'island')
  self.assertTrue(all(v.size==D.PRESETS[p['device']] for v in profiles_for_device(p['device'])))
 def test_cutout_geometry(self):
  wide=cutout_geometry(PROFILES['iPhone 12'],390)
  small=cutout_geometry(PROFILES['iPhone 13 Pro'],390)
  island=cutout_geometry(PROFILES['iPhone 14 Pro'],393)
  self.assertGreater(wide[2],small[2]);self.assertEqual(wide[0]+wide[2]/2,195)
  self.assertGreater(island[1],0)
  self.assertIsNone(cutout_geometry(PROFILES['iPhone SE (2nd generation)'],375))
