import os
from pathlib import Path
import subprocess
import tempfile
import unittest


@unittest.skipUnless(os.name=='nt','Windows launcher')
class LauncherErrorTests(unittest.TestCase):
    def test_recovery_notice_survives_log_failure(self):
        helper=Path(__file__).resolve().parents[1]/'scripts/launcher-error.ps1'
        with tempfile.TemporaryDirectory() as temp:
            for blocked in (False,True):
                target=Path(temp)/('blocked' if blocked else 'normal')
                if blocked:target.write_text('fixture')
                script="""$ErrorActionPreference='Stop'
function New-Object { param($ComObject)
 $obj=[pscustomobject]@{}
 $obj | Add-Member ScriptMethod Popup { param($message,$timeout,$title,$icon) $script:notice=$message; return 0 }
 return $obj
}
. '%s'
Show-GuardianLauncherError -ProjectRoot '%s' -Message 'fixture error'
if($script:notice -notlike '*Install.cmd*'){throw 'Missing recovery guidance'}
if(%s -and $script:notice -notlike '*could not be saved*'){throw 'Missing logging failure guidance'}
"""%(str(helper).replace("'","''"),str(target).replace("'","''"),'$true' if blocked else '$false')
                result=subprocess.run(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-Command',script],capture_output=True,timeout=20)
                self.assertEqual(result.returncode,0,result.stderr)
                if not blocked:self.assertTrue((target/'.local/launcher-error.log').is_file())
