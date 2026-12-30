"""Ordinary mod plans hold active Era recipients until they graduate."""
import unittest
from unittest.mock import patch
from test_mod_management import mm,field,decode
import activities

class EraModEligibility(unittest.TestCase):
 def test_active_era_units_are_held_without_excluding_legacy_units(self):
  units={'ACTIVE':dict(type=1,categories=['release_era_test']),
         'LEGACY':dict(type=1,categories=['release_era_00_legacy']),
         'OTHER':dict(type=1,categories=['release_era_other'])}
  inv=decode(b''.join(field(1,field(1,base)+field(2,base+':SEVEN_STAR')+field(9,85)) for base in units))
  initial={84:[field(1,'test-era')]}
  with patch.dict(mm.UNITS,units),patch.dict(activities.ERAS,{'test-era':dict(units=['ACTIVE'])}):
   self.assertEqual([r[1] for r in mm._eligible_units(inv,initial)],['LEGACY','OTHER'])
   self.assertEqual([r[1] for r in mm._eligible_units(inv,{})],list(units))

 def test_native_level_and_unknown_unit_checks_still_apply(self):
  inv=decode(field(1,field(1,'low')+field(2,'LOW')+field(9,49))+field(1,field(1,'unknown')+field(2,'UNKNOWN')+field(9,85)))
  with patch.dict(mm.UNITS,{'LOW':dict(type=1)}):self.assertEqual(list(mm._eligible_units(inv,{})),[])
