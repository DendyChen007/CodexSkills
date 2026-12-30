import importlib.util, json, unittest, threading, time, sys, shutil, uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('studio', ROOT/'studio.py');studio=importlib.util.module_from_spec(spec);spec.loader.exec_module(studio)

def task(i,deps=(),mode='agent',approval=False,output='result.txt'):
 return dict(id=i,role='design-director',mode=mode,depends_on=list(deps),inputs=[],outputs=[output],instruction='test only',approval_required=approval)
class TestStudio(unittest.TestCase):
 def make(self, tasks):
  base=ROOT/'test-work';base.mkdir(exist_ok=True);r=base/uuid.uuid4().hex;r.mkdir();self.addCleanup(shutil.rmtree,r);plan=r/'plan.json';plan.write_text(json.dumps({'schema_version':1,'title':'test','tasks':tasks}));brief=r/'brief.md';brief.write_text('demo');project=r/'project';studio.initialize(project,plan,brief);return project
 def state(self,p,i):return studio.read_json(p/'state.json')['tasks'][i]['status']
 def backend(self,exe,work,prompt,log,timeout):
  log.write_text('fake backend used in tests only'); (work/'outputs'/'result.txt').write_text('test result');return 0
 def test_gate_parallel_and_manual(self):
  p=self.make([task('concept',approval=True),task('draw',['concept']),task('visual',['concept']),task('verify',['draw'],mode='manual'),task('final',['verify','visual'])])
  studio.run(p,2,60,self.backend,'mock');self.assertEqual(self.state(p,'concept'),'awaiting_approval');self.assertEqual(self.state(p,'draw'),'pending');studio.approve(p,'concept')
  barrier=threading.Barrier(2); seen=[];lock=threading.Lock()
  def parallel(exe,work,prompt,log,timeout):
   if work.name.startswith(('draw-','visual-')):
    with lock:seen.append(work.name)
    barrier.wait(timeout=5)
   return self.backend(exe,work,prompt,log,timeout)
  studio.run(p,2,60,parallel,'mock');self.assertEqual(len(seen),2);self.assertEqual(self.state(p,'verify'),'awaiting_manual');self.assertEqual(self.state(p,'final'),'pending')
  with self.assertRaises(ValueError):studio.approve(p,'verify')
  (p/'deliverables'/'verify'/'result.txt').write_text('manual test artifact');studio.approve(p,'verify');studio.run(p,2,60,self.backend,'mock');self.assertEqual(self.state(p,'final'),'done')
  self.assertTrue((p/'deliverables'/'final'/'result.txt').exists());studio.report(p,p/'report.md');self.assertIn('done',(p/'report.md').read_text())
 def test_invalid_graph_and_path(self):
  for tasks in ([task('one',['two']),task('two',['one'])],[task('one',output='../bad')],[task('one',output='C:/bad')],[task('one',output='CON.txt')]):
   with self.assertRaises(ValueError):studio.validate({'schema_version':1,'title':'bad','tasks':tasks})
 def test_missing_output_failure_retry(self):
  p=self.make([task('first'),task('second',['first'])]);studio.run(p,1,60,lambda *_:0,'mock');self.assertEqual(self.state(p,'first'),'failed');self.assertEqual(self.state(p,'second'),'pending');studio.retry(p,'first');studio.run(p,1,60,self.backend,'mock');self.assertEqual(self.state(p,'second'),'done')
 def test_malformed_office(self):
  p=self.make([task('ppt',output='test.pptx')]);
  def bad(exe,work,prompt,log,timeout): (work/'outputs'/'test.pptx').write_text('not a pptx');return 0
  studio.run(p,1,60,bad,'mock');self.assertEqual(self.state(p,'ppt'),'failed')
 def test_tampered_plan(self):
  p=self.make([task('one')]);plan=studio.read_json(p/'jobs.json');plan['title']='changed';studio.write_json(p/'jobs.json',plan)
  with self.assertRaises(ValueError):studio.load(p)
if __name__=='__main__':unittest.main()
