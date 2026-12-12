#!/usr/bin/env python3
"""Проверка памяти на временных обезличенных данных."""
import importlib.util,json,os,subprocess,sys,tempfile,time,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
spec=importlib.util.spec_from_file_location('state',ROOT/'scripts/state.py')
state=importlib.util.module_from_spec(spec);spec.loader.exec_module(state)

class StateChecks(unittest.TestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory()
        self.path=Path(self.directory.name)/'state.json'
    def tearDown(self):self.directory.cleanup()
    def call(self,action,payload=None,extra=None):
        return subprocess.run([sys.executable,str(ROOT/'scripts/state.py'),action,'--file',str(self.path),*(extra or [])],
            input=json.dumps(payload,ensure_ascii=False) if payload else None,
            text=True,encoding='utf-8',capture_output=True,env={**os.environ,'PYTHONUTF8':'1'},timeout=30)
    def test_empty_read_does_not_create(self):
        result=self.call('projects');self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(result.stdout)['projects'],[])
        self.assertFalse(self.path.exists())
    def test_checkpoint_and_index(self):
        result=self.call('checkpoint',{'project':'Учебный','goal':'Проверить форму','source':'demo-v3','next':['Проверить доступ'],'blocked':['Нет доступа']})
        self.assertEqual(result.returncode,0,result.stderr)
        index=json.loads(self.call('projects').stdout)
        self.assertEqual(index['projects'][0]['source'],'demo-v3')
        self.assertEqual(index['projects'][0]['status'],'blocked')
    def test_resume_requires_exact_project(self):
        self.assertNotEqual(self.call('resume').returncode,0)
        result=json.loads(self.call('resume',extra=['--project','A']).stdout)
        self.assertIsNone(result['checkpoint'])
        self.assertEqual(result['status'],'no_checkpoint')
        self.assertFalse(self.path.exists())
    def test_resume_active_only(self):
        data=state.blank()
        for name in ['A','B']:
            entry,_=state.apply(data,'remember',dict(project=name,kind='fact',text='прежнее',source='v1'))
            state.apply(data,'remember',dict(project=name,kind='correction',text='новое',source='v2',supersedes=entry['id']))
            for active in (True,False):
                state.apply(data,'learn',dict(project=name,topic='Т',rule=str(active),evidence='пример',confirmed_by_user=active))
        state.save(self.path,data)
        result=json.loads(self.call('resume',extra=['--project','A']).stdout)
        self.assertEqual([(e['project'],e['text']) for e in result['records']],[('A','новое')])
        self.assertEqual([(e['project'],e['rule']) for e in result['lessons']],[('A','True')])
    def test_pending_survives_partial_update(self):
        base=dict(project='A',goal='Сайт',source='v1')
        first=dict(base,verified=['проверен v1'],constraints=['0 ₽'],pending=['операция 7'],next=['проверить статус'])
        self.assertEqual(self.call('checkpoint',first).returncode,0)
        patch=dict(base,next=['проверить макет'])
        self.assertEqual(self.call('checkpoint',patch).returncode,0)
        self.assertFalse(json.loads(self.call('checkpoint',patch).stdout)['changed'])
        saved=json.loads(self.call('resume',extra=['--project','A']).stdout)
        self.assertEqual(saved['status'],'verify_pending')
        self.assertEqual(saved['revision'],2)
        self.assertEqual(saved['checkpoint']['verified'],first['verified'])
        self.assertEqual(saved['review_before_retry'],['операция 7'])
        self.assertEqual(saved['checkpoint']['constraints'],['0 ₽'])
        self.assertEqual(self.call('checkpoint',dict(base,pending=[])).returncode,0)
        self.assertEqual(json.loads(self.call('resume',extra=['--project','A']).stdout)['status'],'verify_source')
    def test_source_change_invalidates_old_checks(self):
        data=state.blank()
        base=dict(project='A',goal='G',source='v1')
        state.checkpoint(data,dict(base,verified=['v1'],done=['v1'],next=['v1'],constraints=['локально'],pending=['7']))
        obj,_=state.checkpoint(data,dict(base,source='v2'))
        self.assertEqual(obj['pending'],['7'])
        self.assertEqual(obj['constraints'],['локально'])
        for key in ('done','verified','next'):self.assertNotIn(key,obj)
    def test_failed_patch_cannot_overwrite(self):
        base=dict(project='A',goal='Сайт',source='v1',pending=['действие 7'])
        self.assertEqual(self.call('checkpoint',base).returncode,0)
        for value in ('снять',None,[' '],['api_key=SECRET']):
            self.assertNotEqual(self.call('checkpoint',dict(base,pending=value)).returncode,0)
        self.assertNotEqual(self.call('checkpoint',base,['--project','B']).returncode,0)
        self.assertEqual(state.load(self.path)['revision'],1)
    def test_deduplicate(self):
        payload={'project':'A','kind':'decision','text':'Только черновик','source':'demo'}
        a=json.loads(self.call('remember',payload).stdout);b=json.loads(self.call('remember',payload).stdout)
        self.assertTrue(a['changed']);self.assertFalse(b['changed']);self.assertEqual(a['revision'],b['revision'])
    def test_revision_conflict(self):
        payload={'project':'A','goal':'G','source':'demo','expected_revision':0}
        self.assertEqual(self.call('checkpoint',payload).returncode,0)
        self.assertNotEqual(self.call('checkpoint',payload).returncode,0)
        self.assertEqual(state.load(self.path)['revision'],1)
    def test_correction_scope(self):
        first=json.loads(self.call('remember',{'project':'A','kind':'decision','text':'X','source':'demo'}).stdout)
        result=self.call('remember',{'project':'B','kind':'correction','text':'Y','source':'demo','supersedes':first['record']['id']})
        self.assertNotEqual(result.returncode,0)
        self.assertEqual(state.load(self.path)['records'][0]['status'],'active')
    def test_secret_rejected(self):
        result=self.call('remember',{'project':'A','kind':'fact','text':'password=DEMONSTRATION_ONLY','source':'demo'})
        self.assertNotEqual(result.returncode,0);self.assertFalse(self.path.exists())
    def test_learning_requires_evidence(self):
        payload={'project':'A','topic':'T','rule':'R','evidence':'one'}
        first=json.loads(self.call('learn',payload).stdout)
        self.assertEqual(first['record']['status'],'candidate')
        second=json.loads(self.call('learn',{**payload,'evidence':'two'}).stdout)
        self.assertEqual(second['record']['status'],'active')
    def test_concurrent_writes(self):
        for batch in range(5):
            processes=[]
            try:
                # Сначала запустить всех, затем одновременно разрешить чтение входов.
                for i in range(5):
                    processes.append(subprocess.Popen([sys.executable,str(ROOT/'scripts/state.py'),'remember','--file',str(self.path)],
                        stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf-8',env={**os.environ,'PYTHONUTF8':'1'}))
                for i,p in enumerate(processes):
                    p.stdin.write(json.dumps({'project':'A','kind':'fact','text':str(batch*5+i),'source':'demo'}));p.stdin.close();p.stdin=None
                failures=[]
                for p in processes:
                    _,err=p.communicate(timeout=30)
                    if p.returncode:failures.append(err)
                self.assertEqual(failures,[])
            finally:
                for p in processes:
                    if p.poll() is None:p.kill()
                    p.communicate()
        result=state.load(self.path)
        self.assertEqual(result['revision'],25);self.assertEqual(len(result['records']),25)
    @unittest.skipUnless(os.name=='nt','Проверка блокировки пустого файла Windows')
    def test_windows_waits_for_empty_file_lock(self):
        import msvcrt
        lock_dir=Path(tempfile.gettempdir())/'vovan-os-state-locks'
        lock_dir.mkdir(exist_ok=True)
        lock_name=state.hashlib.sha256(os.path.normcase(str(self.path.resolve())).encode()).hexdigest()+'.lock'
        lock_path=lock_dir/lock_name
        worker='''import sys
sys.path.insert(0,sys.argv[1])
from pathlib import Path
from state import state_lock
print("ready",flush=True)
with state_lock(Path(sys.argv[2])):
    print("acquired",flush=True)
'''
        with lock_path.open('w+b') as owner:
            msvcrt.locking(owner.fileno(),msvcrt.LK_LOCK,1)
            p=None
            try:
                p=subprocess.Popen([sys.executable,'-c',worker,str(ROOT/'scripts'),str(self.path)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf-8')
                self.assertEqual(p.stdout.readline().strip(),'ready')
                time.sleep(0.25)
                self.assertIsNone(p.poll(),'Ожидающий процесс не должен писать в уже заблокированный пустой файл')
            finally:
                owner.seek(0);msvcrt.locking(owner.fileno(),msvcrt.LK_UNLCK,1)
                if p is not None:
                    try:out,err=p.communicate(timeout=30)
                    finally:
                        if p.poll() is None:p.kill();p.communicate()
        self.assertEqual(p.returncode,0,err)
        self.assertEqual(out.strip(),'acquired')
    def test_bad_state_is_not_overwritten(self):
        self.path.write_text('{broken',encoding='utf-8')
        result=self.call('checkpoint',{'project':'A','goal':'G','source':'demo'})
        self.assertNotEqual(result.returncode,0);self.assertEqual(self.path.read_text(encoding='utf-8'),'{broken')
if __name__=='__main__':unittest.main()

