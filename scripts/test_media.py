"""Проверять технический контроль на коротких локальных записях."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from check_media import inspect

@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'Нужны ffmpeg и ffprobe')
class MediaChecks(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'тест видео.mp4'

    def sample(self,audio=None):
        cmd=['ffmpeg','-v','error','-f','lavfi','-i','color=blue:s=96x64:r=10:d=1']
        if audio:cmd+=['-f','lavfi','-i',audio]
        subprocess.run([*cmd,'-c:v','mpeg4','-c:a','aac','-t','1',str(self.path)],check=True,timeout=20)

    def test_decoded_signal(self):
        self.sample('sine=frequency=440:duration=1')
        result=subprocess.run([sys.executable,str(Path(__file__).with_name('check_media.py')),str(self.path),
            '--require-audio','--seconds','1'],check=True,capture_output=True,timeout=30)
        report=json.loads(result.stdout)
        self.assertEqual(report['frames'],10)
        self.assertGreater(report['peak_db'],-30)
        self.assertEqual(report['encoded_size'],[96,64])
        self.assertEqual(report['status'],'пройдено')

    def test_silence(self):
        self.sample('anullsrc=r=44100:cl=mono')
        result=inspect(self.path,audio=True)
        self.assertTrue(result['audio_stream'])
        self.assertIn('тишину',result['errors'][0])

    def test_missing_audio_and_duration(self):
        self.sample()
        self.assertEqual(len(inspect(self.path,True,3)['errors']),2)
        self.assertEqual(inspect(self.path,False,1)['status'],'пройдено')

    def test_damaged_and_invalid(self):
        self.path.write_bytes(b'bad')
        with self.assertRaises(ValueError):inspect(self.path)
        with self.assertRaises(ValueError):inspect(self.path,seconds=float('nan'))

if __name__=='__main__':unittest.main()
