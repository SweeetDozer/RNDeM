"""AA permanent tests. Stores/fixtures isolated under /tmp; no production writes."""
from pathlib import Path
import sys,tempfile,unittest,subprocess,json,gc,weakref,os
from dataclasses import replace
from contextlib import ExitStack
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scenarios import regulatory_experience_persistence as p

t=p.t;m=t.m;c=m.c;g=t.g

def genuine(root,preserve=False):
    owners=[];original=c.begin
    def enroll(*a,**k):
        value=original(*a,**k);owners.append(m.RegulatoryAdmissionHandoff(value[3]));return value
    with patch.object(c,'begin',new=enroll):trajectory=c.trajectory(root,preserve=preserve)
    owner=owners[0];handed=owner.handoff(trajectory[-1].candidate_id)
    assert handed.status=='DIAGNOSTIC_REVIEW_READY',handed.reason
    reviewer=t.RegulatoryEvidenceReviewer(owner);review=reviewer.review(handed.review_input.identity)
    assert review.decision=='RETAINABLE_OBSERVATION',review.reasons
    return trajectory,owner,reviewer,review

def fresh(path):
    result=subprocess.run([sys.executable,'-B','-m','scenarios.regulatory_experience_persistence',str(path)],cwd=Path(p.__file__).resolve().parents[1],env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'},capture_output=True,text=True)
    return result.returncode,json.loads(result.stdout)

class PersistenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='rnd034aa-tests-',dir='/tmp');self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name);self.n=0
    def case(self,preserve=False):
        self.n+=1;return genuine(self.root/str(self.n),preserve)
    def owner(self,x):return p.RegulatoryPersistenceOwner((x[2],),str(self.root/'store.json'))
    def permit(self,x,owner):
        permit=owner.authorize(x[2].identity,x[3].identity);self.assertIs(type(permit),p.ExperimentalWriteAuthorization,permit);return permit
    def write(self,x,owner):
        result=owner.commit(self.permit(x,owner),owner.destination);self.assertEqual(result.status,'PERSISTENCE_CONFIRMED',result);self.assertTrue(result.confirmed);return result
    def test_P1_fresh_process_after_runtime_release(self):self.end_to_end(False)
    def test_P2_neutral_fresh_process_after_runtime_release(self):self.end_to_end(True)
    def end_to_end(self,preserve):
        x=self.case(preserve);owner=self.owner(x);review=x[3];expected=p.raw(t.payload(review));receipt=tuple((name,getattr(x[0][4],name)) for name in c.source._RF)
        refs=[weakref.ref(obj) for obj in (x[0][1],x[0][2],x[0][3],x[1],x[2])]
        result=self.write(x,owner);path=owner.destination;storeid=owner.store
        del x,owner,review;gc.collect();self.assertTrue(all(ref() is None for ref in refs))
        code,data=fresh(path);self.assertEqual(code,0);self.assertEqual(data['status'],'RETRIEVED');record=data['store']['records'][0]
        self.assertEqual(data['store']['store'],storeid);self.assertEqual(record['identity'],result.record_id)
        values=p.freeze(record['review']);self.assertEqual(p.raw(values),expected)
        e=dict(dict(zip(g.CANDIDATE_FIELDS,values[2][1]))['source_payload']);self.assertEqual(tuple(e.items()),receipt)
        self.assertEqual((dict(e['action_pre'])['fatigue'],dict(e['post'])['fatigue']),(.64,.64 if preserve else .56))
        self.assertEqual((values[11],values[12],values[13]),('NONE','NOT_EVALUATED',False))
    def test_no_authorization_no_store(self):
        x=self.case();owner=self.owner(x);result=owner.commit(None,owner.destination);self.assertFalse(result.confirmed);self.assertFalse(Path(owner.destination).exists())
    def test_fabricated_positive_is_not_authorization(self):
        x=self.case();owner=self.owner(x);result=owner.commit(replace(x[3]),owner.destination);self.assertFalse(result.confirmed);self.assertFalse(Path(owner.destination).exists())
    def test_fabricated_locator_no_authorization(self):
        x=self.case();owner=self.owner(x);result=owner.authorize(x[2].identity,'fabricated-positive');self.assertIs(type(result),p.PersistenceResult);self.assertFalse(Path(owner.destination).exists())
    def test_negative_review_no_authorization(self):
        x=self.case();duplicate=x[2].review(x[3].source[0]);self.assertEqual(duplicate.decision,'POLICY_INELIGIBLE');owner=self.owner(x)
        self.assertIs(type(owner.authorize(x[2].identity,duplicate.identity)),p.PersistenceResult);self.assertFalse(Path(owner.destination).exists())
    def test_invalid_source_after_authorization(self):
        x=self.case();owner=self.owner(x);permit=self.permit(x,owner);x[0][2].failed=True
        self.assertFalse(owner.commit(permit,owner.destination).confirmed);self.assertFalse(Path(owner.destination).exists())
    def test_wrong_destination_no_write(self):
        x=self.case();owner=self.owner(x);permit=self.permit(x,owner);other=self.root/'other.json';self.assertFalse(owner.commit(permit,str(other)).confirmed);self.assertFalse(other.exists());self.assertFalse(Path(owner.destination).exists())
    def test_token_copy_not_member(self):
        x=self.case();owner=self.owner(x);permit=self.permit(x,owner);self.assertFalse(owner.commit(replace(permit),owner.destination).confirmed);self.assertFalse(Path(owner.destination).exists())
    def test_token_tamper_no_write(self):
        x=self.case();owner=self.owner(x);permit=self.permit(x,owner);object.__setattr__(permit,'writes',2);self.assertFalse(owner.commit(permit,owner.destination).confirmed);self.assertFalse(Path(owner.destination).exists())
    def test_mutated_token_protocol_hooks_not_called(self):
        x=self.case();owner=self.owner(x);permit=self.permit(x,owner);hooks=[]
        class Poison:
            def hook(self,*args):hooks.append('unexpected');raise RuntimeError()
            __eq__=__hash__=__iter__=__len__=__str__=hook
        object.__setattr__(permit,'occurrence',Poison());self.assertFalse(owner.commit(permit,owner.destination).confirmed);self.assertEqual(hooks,[]);self.assertFalse(Path(owner.destination).exists())
    def test_used_authorization_cannot_write_twice(self):
        x=self.case();owner=self.owner(x);permit=self.permit(x,owner);self.assertTrue(owner.commit(permit,owner.destination).confirmed);saved=Path(owner.destination).read_bytes();self.assertFalse(owner.commit(permit,owner.destination).confirmed);self.assertEqual(Path(owner.destination).read_bytes(),saved)
    def test_duplicate_occurrence_no_duplicate_experience(self):
        x=self.case();owner=self.owner(x);self.write(x,owner);saved=Path(owner.destination).read_bytes();again=owner.commit(self.permit(x,owner),owner.destination);self.assertEqual(again.status,'DUPLICATE_OCCURRENCE');self.assertFalse(again.confirmed);self.assertEqual(Path(owner.destination).read_bytes(),saved)
    def test_equal_measurements_distinct_occurrences(self):
        a=self.case();b=self.case();owner=p.RegulatoryPersistenceOwner((a[2],b[2]),str(self.root/'store.json'));self.write(a,owner);self.write(b,owner);records=p.read_store(owner.destination)['records'];self.assertEqual(len(records),2);self.assertNotEqual(records[0]['identity'],records[1]['identity']);self.assertNotEqual(records[0]['authorization'][5],records[1]['authorization'][5]);self.assertEqual(a[0][4].post,b[0][4].post)
    def test_corrupt_record_rejected_by_fresh_process(self):
        x=self.case();owner=self.owner(x);self.write(x,owner);path=Path(owner.destination);store=json.loads(path.read_text());store['records'][0]['review'][4]='FORGED';path.write_text(json.dumps(store));code,data=fresh(path);self.assertEqual((code,data['status']),(1,'REJECTED'))
    def test_truncated_store_rejected(self):
        path=self.root/'broken.json';path.write_text('{');self.assertEqual(fresh(path)[0],1)
    def test_failed_write_no_confirmation_no_retry(self):
        x=self.case();owner=self.owner(x);permit=self.permit(x,owner)
        with patch.object(p.os,'replace',side_effect=OSError('injected pre-replace')):result=owner.commit(permit,owner.destination)
        self.assertFalse(result.confirmed);self.assertIn(result.status,('REJECTED','UNCERTAIN'));self.assertFalse(Path(owner.destination).exists());self.assertFalse(owner.commit(permit,owner.destination).confirmed)
    def test_uncertain_write_may_exist_never_confirmed_no_retry(self):
        x=self.case();owner=self.owner(x);permit=self.permit(x,owner);original=p.read_store
        def fault(path):
            if Path(path).exists():raise OSError('post-replace readback unavailable')
            return original(path)
        with patch.object(p,'read_store',new=fault):result=owner.commit(permit,owner.destination)
        self.assertEqual(result.status,'UNCERTAIN');self.assertFalse(result.confirmed);saved=Path(owner.destination).read_bytes();self.assertEqual(fresh(owner.destination)[0],0);self.assertFalse(owner.commit(permit,owner.destination).confirmed);self.assertEqual(Path(owner.destination).read_bytes(),saved)
    def test_no_production_authority_calls_or_memory_change(self):
        from clc.consolidation.memory_write_review_module import MemoryWriteReviewModule
        from clc.consolidation.memory_draft_writer import MemoryDraftWriter
        from clc.consolidation.draft_commit_gate import DraftCommitGate
        from clc.consolidation.expsm_commit_writer import ExpSMCommitWriter
        x=self.case();owner=self.owner(x);memory=x[0][0]['memory'];events=tuple(memory.events);tone=replace(memory.tone_state)
        with ExitStack() as stack:
            traps=[stack.enter_context(patch.object(cls,'run',side_effect=AssertionError('production entry'))) for cls in (MemoryWriteReviewModule,MemoryDraftWriter,DraftCommitGate,ExpSMCommitWriter,c.source.InternalActionExecutor)]
            traps+=[stack.enter_context(patch.object(c.source.DecisionSelector,'select',side_effect=AssertionError('selection'))),stack.enter_context(patch.object(x[0][0]['ids'],'next',side_effect=AssertionError('native ID')))]
            self.write(x,owner);self.assertTrue(all(trap.call_count==0 for trap in traps))
        self.assertEqual(tuple(memory.events),events);self.assertEqual(memory.tone_state,tone)
    def test_destination_outside_tmp_refused(self):
        x=self.case()
        with self.assertRaises(p.Invalid):p.RegulatoryPersistenceOwner((x[2],),'/var/lib/rnd034-production-forbidden/AA.json')
    def test_reader_size_bound(self):
        path=self.root/'large.json';path.write_bytes(b' '*(p.MAX_FILE+1));self.assertEqual(fresh(path)[0],1)
    def test_reader_duplicate_json_key_rejected(self):
        path=self.root/'duplicate.json';path.write_text('{"version":1,"version":1}');self.assertEqual(fresh(path)[0],1)
    def test_source_invalidated_during_file_preparation(self):
        x=self.case();owner=self.owner(x);permit=self.permit(x,owner);original=p.os.fsync;hits=[]
        def fault(fd):
            hits.append(1);x[0][2].failed=True;return original(fd)
        with patch.object(p.os,'fsync',new=fault):result=owner.commit(permit,owner.destination)
        self.assertEqual(hits,[1]);self.assertFalse(result.confirmed);self.assertFalse(Path(owner.destination).exists())
    def test_reentry_during_preparation_is_terminal(self):
        x=self.case();owner=self.owner(x);permit=self.permit(x,owner);original=p.os.fsync;inner=[]
        def fault(fd):
            inner.append(owner.commit(permit,owner.destination));return original(fd)
        with patch.object(p.os,'fsync',new=fault):result=owner.commit(permit,owner.destination)
        self.assertEqual(len(inner),1);self.assertFalse(inner[0].confirmed);self.assertFalse(result.confirmed);self.assertFalse(Path(owner.destination).exists())
    def test_review_tampered_after_authorization(self):
        x=self.case();owner=self.owner(x);permit=self.permit(x,owner);object.__setattr__(x[3],'authority','FORGED')
        self.assertFalse(owner.commit(permit,owner.destination).confirmed);self.assertFalse(Path(owner.destination).exists())
    def test_expired_owner_refused_after_authorization(self):
        x=self.case();owner=self.owner(x);permit=self.permit(x,owner);x[2]._born-=61;self.assertFalse(owner.commit(permit,owner.destination).confirmed);self.assertFalse(Path(owner.destination).exists())

# AC: retained-state continuity, not a checksum stored in the same rollback domain.
def _ac_fault(self,mode):
    a=self.case();b=self.case();w=p.RegulatoryPersistenceOwner((a[2],b[2]),str(self.root/('AC-'+str(self.n)+'.json')))
    first=self.write(a,w);path=Path(w.destination);initial=path.read_bytes()
    if mode in ('rollback','lost_record'):
        second=self.write(b,w);self.assertNotEqual(first.record_id,second.record_id)
    witness=w._confirmed_digest
    if mode=='deleted':path.unlink()
    elif mode=='rollback':path.write_bytes(initial)
    else:
        store=json.loads(path.read_bytes())
        if mode=='empty':store['records']=[]
        elif mode=='lost_record':store['records']=store['records'][1:]
        elif mode=='modified':
            store['records'][0]['identity']='unexpected-record-id'
            r=store['records'][0];r['digest']=p.digest(p.raw((r['identity'],p.freeze(r['review']),p.freeze(r['authorization']))))
        path.write_bytes(p.raw(store));p.read_store(path)  # still schema/content valid
    damaged=path.read_bytes() if path.exists() else None
    permit=self.permit(b,w)
    with patch.object(p.os,'replace',wraps=p.os.replace) as replacements:
        result=w.commit(permit,w.destination)
    self.assertEqual(result.status,'REJECTED');self.assertFalse(result.confirmed)
    self.assertEqual(result.reason,'STORE_CONTINUITY_LOST');self.assertEqual(replacements.call_count,0)
    self.assertEqual(w._confirmed_digest,witness)
    self.assertEqual(path.read_bytes() if path.exists() else None,damaged)
    # Even restoration cannot revive the failed writer or renew a consumed permit.
    path.write_bytes(initial);again=w.commit(permit,w.destination)
    self.assertEqual(again.reason,result.reason);self.assertFalse(again.confirmed)
    self.assertEqual(path.read_bytes(),initial);self.assertEqual(w._confirmed_digest,witness)

for _name,_mode in (('deleted_confirmed_store','deleted'),('rollback_valid_snapshot','rollback'),
                    ('valid_empty_replacement','empty'),('loss_of_confirmed_record','lost_record'),
                    ('unexpected_valid_modification','modified')):
    def _make(mode):
        def test(self):_ac_fault(self,mode)
        return test
    setattr(PersistenceTests,'test_AC_'+_name,_make(_mode))

def _ac_original(self):
    # Same AB fault order: confirmed A, optionally B, then loss/rollback, then B.
    _ac_fault(self,'deleted');_ac_fault(self,'rollback')
    # Each AB scenario uses a separate owner/destination, as original AB does.
PersistenceTests.test_AC_original_AB_reproducer=_ac_original

def _ac_initial(self):
    x=self.case();w=self.owner(x);self.assertIsNone(w._confirmed_digest)
    self.assertFalse(Path(w.destination).exists());self.write(x,w)
    self.assertEqual(w._confirmed_digest,p.digest(Path(w.destination).read_bytes()))
PersistenceTests.test_AC_initial_absent_store=_ac_initial

def _ac_genesis(self):
    x=self.case();w=self.owner(x);path=Path(w.destination)
    path.write_bytes(p.raw(dict(schema=p.SCHEMA,version=p.VERSION,store=w.store,destination=w.destination,records=[])))
    self.assertEqual(p.read_store(path)['records'],[]);self.assertIsNone(w._confirmed_digest)
    result=self.write(x,w);self.assertEqual([r['identity'] for r in p.read_store(path)['records']],[result.record_id])
    self.assertEqual(w._confirmed_digest,p.digest(path.read_bytes()))
PersistenceTests.test_AC_legitimate_initial_empty_genesis=_ac_genesis

def _ac_consecutive(self):
    a=self.case();b=self.case();w=p.RegulatoryPersistenceOwner((a[2],b[2]),str(self.root/'store.json'))
    first=self.write(a,w);old=w._confirmed_digest;second=self.write(b,w);new=w._confirmed_digest
    self.assertNotEqual(old,new);self.assertEqual(new,p.digest(Path(w.destination).read_bytes()))
    self.assertEqual([r['identity'] for r in p.read_store(w.destination)['records']],[first.record_id,second.record_id])
    self.assertEqual(fresh(w.destination)[0],0)
PersistenceTests.test_AC_normal_consecutive_writes=_ac_consecutive

def _ac_uncertain(self,previous):
    a=self.case();b=self.case() if previous else a
    w=p.RegulatoryPersistenceOwner(tuple(x[2] for x in ((a,b) if previous else (a,))),str(self.root/'store.json'))
    if previous:self.write(a,w)
    witness=w._confirmed_digest;permit=self.permit(b,w);original=p.read_store;calls=[]
    def read(path):
        calls.append(1)
        if len(calls)==(2 if previous else 1):raise OSError('AC post-replace uncertain readback')
        return original(path)
    with patch.object(p,'read_store',new=read):result=w.commit(permit,w.destination)
    self.assertEqual(result.status,'UNCERTAIN');self.assertFalse(result.confirmed)
    self.assertEqual(w._confirmed_digest,witness);saved=Path(w.destination).read_bytes()
    self.assertEqual(fresh(w.destination)[0],0)
    self.assertFalse(w.commit(permit,w.destination).confirmed);self.assertEqual(Path(w.destination).read_bytes(),saved)
    self.assertEqual(w._confirmed_digest,witness)

def _ac_uncertain_initial(self):_ac_uncertain(self,False)
def _ac_uncertain_previous(self):_ac_uncertain(self,True)
PersistenceTests.test_AC_uncertain_initial_keeps_witness=_ac_uncertain_initial
PersistenceTests.test_AC_uncertain_append_keeps_witness=_ac_uncertain_previous

def _ac_after_callback(self):
    a=self.case();b=self.case();w=p.RegulatoryPersistenceOwner((a[2],b[2]),str(self.root/'store.json'))
    self.write(a,w);path=Path(w.destination);witness=w._confirmed_digest;permit=self.permit(b,w);original=p.os.fsync;fired=[]
    def fsync(fd):
        if not fired:fired.append(1);path.unlink()
        return original(fd)
    with patch.object(p.os,'fsync',new=fsync):result=w.commit(permit,w.destination)
    self.assertEqual(result.reason,'STORE_CONTINUITY_LOST');self.assertFalse(result.confirmed)
    self.assertEqual(w._confirmed_digest,witness);self.assertFalse(path.exists());self.assertEqual(fired,[1])
PersistenceTests.test_AC_loss_during_preparation=_ac_after_callback

def _ac_restart(self):
    a=self.case();b=self.case();w=p.RegulatoryPersistenceOwner((a[2],b[2]),str(self.root/'store.json'))
    first=self.write(a,w);path=Path(w.destination);snapshot=path.read_bytes();self.write(b,w)
    del w;gc.collect();path.write_bytes(snapshot)
    # All writer witnesses gone: the reader authenticates historical content,
    # cannot claim latestness; existing-destination writer restart stays refused.
    code,data=fresh(path);self.assertEqual(code,0)
    self.assertEqual([r['identity'] for r in data['store']['records']],[first.record_id])
    with self.assertRaises(p.Invalid):p.RegulatoryPersistenceOwner((a[2],b[2]),str(path))
PersistenceTests.test_AC_restart_limitation_explicit=_ac_restart

if __name__=='__main__':unittest.main()
